# SpendScope API (T-404). One image runs the API and, with another command, the scheduled
# jobs (migrations, nightly purge). Build from backend/, for example in Azure without Docker:
#   az acr build --registry <registry> --image spendscope-api:<version> .
# All configuration comes from environment variables at run time; nothing secret is baked in.
FROM python:3.12-slim

# PYTHONPATH lets the purge job run as `python app/jobs/purge.py`: the Azure CLI cannot pass
# a job an argument that starts with a dash, such as `-m`.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/srv/spendscope

WORKDIR /srv/spendscope

# Tesseract reads receipt images on this server (D-09); English only for now. On PATH, so
# the default TESSERACT_CMD=tesseract finds it.
RUN apt-get update \
    && apt-get install --yes --no-install-recommends tesseract-ocr tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*

# Dependencies first, so code changes reuse this layer.
COPY requirements.txt .
RUN pip install --requirement requirements.txt

COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app

# Never run as root.
RUN useradd --create-home --uid 10001 spendscope
USER spendscope

EXPOSE 8000

# One worker: the rate limits are kept in memory per process (docs/SECURITY.md §8).
# Behind a proxy, set TRUSTED_PROXY_HOPS=1 so the limits see the real client address.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-server-header"]
