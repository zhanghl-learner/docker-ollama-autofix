FROM python:3.11-slim

LABEL org.opencontainers.image.title="AutoFix Python Builder"
LABEL org.opencontainers.image.description="Offline-ready Python test environment for AutoFix"

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
    && apt-get update \
    && apt-get install --no-install-recommends --yes git \
    && rm -rf /var/lib/apt/lists/*

RUN python -m pip install \
    cryptography==46.0.3 \
    httpx==0.28.1 \
    pytest==9.0.2 \
    PyYAML==6.0.2 \
    rich==13.7.1 \
    typer==0.24.1

WORKDIR /workspace

