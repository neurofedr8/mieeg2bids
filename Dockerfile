# syntax=docker/dockerfile:1

ARG PYTHON_VERSION=3.13

# ---- Build stage: resolve dependencies and install the package into a venv ----
FROM python:${PYTHON_VERSION}-alpine AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /build
COPY pyproject.toml ./
COPY src ./src
RUN pip install .

# ---- Runtime stage: only the interpreter and the prebuilt venv ----
FROM python:${PYTHON_VERSION}-alpine AS runtime

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    MNE_DONTWRITE_HOME=true \
    MPLCONFIGDIR=/tmp/matplotlib

RUN addgroup -S mieeg && adduser -S -G mieeg -h /home/mieeg mieeg

COPY --from=builder /opt/venv /opt/venv

# Source data is mounted read-only at /data/source, output goes to /data/bids
WORKDIR /data
USER mieeg

ENTRYPOINT ["mieeg2bids"]
CMD ["--help"]
