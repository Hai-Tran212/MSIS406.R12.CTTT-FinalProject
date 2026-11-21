"""Protect interpretation: ordering, invalid observations and timer scopes."""

import copy

import pytest

from run_e2_preparation import summarize


ORDER = list("ABBABAAB")


def observations():
    result = []
    for arm in ORDER:
        stage = 20.0 if arm == "A" else 10.0
        wall = stage + 10.0
        result.append(
            {
                "phase": "measured",
                "arm": arm,
                "exit_code": 0,
                "outputs_equivalent": True,
                "receipt_duration_s": stage - 1,
                "stage_call_s": stage,
                "command_wall_s": wall,
                "outside_stage_share": (wall - stage) / wall,
            }
        )
    return result


def test_distinct_speedups_and_warmup_exclusion():
    records = observations()
    warmup = dict(records[0], phase="warmup", stage_call_s=999)
    actual = summarize([warmup] + records, ORDER)
    assert actual["speedup_stage_call"] == 2.0
    assert actual["speedup_command_wall"] == 1.5
    assert actual["arms"]["B"]["n"] == 4
    assert actual["arms"]["B"]["outside_stage_share"]["median"] == 0.5


@pytest.mark.parametrize(
    "field,value",
    [
        ("exit_code", 1),
        ("outputs_equivalent", False),
        ("stage_call_s", -1),
        ("stage_call_s", 1000),
        ("receipt_duration_s", float("nan")),
    ],
)
def test_invalid_observation_prevents_publication(field, value):
    records = copy.deepcopy(observations())
    records[0][field] = value
    with pytest.raises(ValueError):
        summarize(records, ORDER)


def test_incomplete_or_reordered_campaign_is_rejected():
    with pytest.raises(ValueError):
        summarize(observations()[:-1], ORDER)
    with pytest.raises(ValueError):
        summarize(list(reversed(observations())), ORDER)
