"""Exercise immutability/races without credentials or cloud resources."""

from types import SimpleNamespace
from unittest.mock import Mock

from google.api_core.exceptions import PreconditionFailed
import pytest

from ingestion.profile_input import sha256_file
from ingestion.upload_to_gcs import upload_immutable


@pytest.mark.parametrize(
    "existing,race", [(False, False), (True, False), (False, True)]
)
def test_upload_retry_and_concurrent_matching_creation(tmp_path, existing, race):
    path = tmp_path / "source.csv"
    path.write_text("source\n", encoding="utf-8")
    checksum = sha256_file(path)
    blob = Mock(metadata={"sha256": checksum}, size=path.stat().st_size, generation=7)
    blob.exists.return_value = existing
    if race:
        blob.upload_from_filename.side_effect = PreconditionFailed(
            "concurrent creation"
        )
    client = Mock()
    client.bucket.return_value.blob.return_value = blob
    result = upload_immutable("bucket", "bronze/source.csv", path, client=client)
    assert result["sha256"] == checksum
    assert result["generation"] == "7"
    assert result["upload_status"] == (
        "skipped_same_checksum" if existing or race else "uploaded"
    )
    if existing:
        blob.upload_from_filename.assert_not_called()
    else:
        blob.upload_from_filename.assert_called_once_with(
            str(path), if_generation_match=0
        )


@pytest.mark.parametrize("race", [False, True])
def test_different_content_never_overwrites_original(tmp_path, race):
    path = tmp_path / "source.csv"
    path.write_text("new content", encoding="utf-8")
    remote = SimpleNamespace(metadata={"sha256": "a" * 64}, generation=12, size=11)
    blob = Mock(
        metadata=remote.metadata.copy(), generation=remote.generation, size=remote.size
    )
    blob.exists.return_value = not race
    blob.reload.side_effect = lambda **_: setattr(
        blob, "metadata", remote.metadata.copy()
    )
    blob.upload_from_filename.side_effect = PreconditionFailed("race")
    client = Mock()
    client.bucket.return_value.blob.return_value = blob
    with pytest.raises(FileExistsError, match="immutable collision"):
        upload_immutable("bucket", "bronze/file.csv", path, client=client)
    assert remote.generation == 12
    assert remote.metadata == {"sha256": "a" * 64}
    blob.delete.assert_not_called()


def test_missing_or_empty_file_does_not_contact_gcs(tmp_path):
    client = Mock()
    for path in [tmp_path / "missing.csv", tmp_path / "empty.csv"]:
        if path.name == "empty.csv":
            path.touch()
        with pytest.raises(ValueError, match="nonempty"):
            upload_immutable("bucket", "bronze/file.csv", path, client=client)
    client.bucket.assert_not_called()
