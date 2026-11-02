FROM eclipse-temurin:11.0.29_7-jre-jammy@sha256:88f8545b78c72f0233157a6a36d63dfb8a448891cff38f661ee0fe38ccb53d4b AS java
FROM python:3.11.14-slim-bookworm@sha256:65a93d69fa75478d554f4ad27c85c1e69fa184956261b4301ebaf6dbb0a3543d

ARG APP_UID=1000
ARG APP_GID=1000
COPY --from=java /opt/java/openjdk /opt/java/openjdk
ENV JAVA_HOME=/opt/java/openjdk \
    PATH="/opt/java/openjdk/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYSPARK_PYTHON=/usr/local/bin/python \
    PYSPARK_DRIVER_PYTHON=/usr/local/bin/python \
    PYTHONPATH=/workspace/src \
    SPARK_LOCAL_IP=127.0.0.1 \
    TZ=UTC
RUN apt-get update \
    && apt-get install --no-install-recommends -y libstdc++6 libz1 ca-certificates procps passwd \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid "${APP_GID}" bigdata \
    && useradd --uid "${APP_UID}" --gid "${APP_GID}" --create-home --shell /bin/bash bigdata
WORKDIR /workspace
COPY requirements.txt /opt/requirements.txt
COPY requirements/common.txt /opt/requirements/common.txt
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install --require-hashes -r /opt/requirements.txt \
    && python -m pip check
# Explicit runtime inputs: .gitignore applies to Git, not Docker builds.
COPY configs/ /workspace/configs/
COPY src/ /workspace/src/
COPY scripts/spark_smoke.py /workspace/scripts/spark_smoke.py
COPY tests/environment/ /workspace/tests/environment/
COPY pyproject.toml .flake8 /workspace/
RUN mkdir -p /workspace/data/raw /workspace/data/samples /workspace/artifacts
ENV HOME=/home/bigdata
USER bigdata
CMD ["bash"]
