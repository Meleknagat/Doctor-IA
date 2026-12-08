# MEDVERSE API — FastAPI on Python 3.13
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt requirements-postgres.txt requirements-voice.txt ./
# WITH_VOICE=true adds local speech-to-text (Whisper on onnxruntime, ~290 MB of weights fetched on first use)
ARG WITH_VOICE=false
RUN pip install -r requirements.txt -r requirements-postgres.txt \
 && if [ "$WITH_VOICE" = "true" ]; then pip install -r requirements-voice.txt; fi

COPY app ./app
COPY alembic.ini ./
COPY migrations ./migrations
COPY scripts ./scripts
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

RUN useradd --create-home --uid 10001 medverse \
 && mkdir -p /data/storage /data/hf \
 && chown -R medverse /data \
 && chmod 0755 /usr/local/bin/docker-entrypoint.sh
USER medverse

ENV APP_ENV=production \
    STORAGE_DIR=/data/storage \
    HF_HOME=/data/hf \
    HF_HUB_DISABLE_TELEMETRY=1

EXPOSE 8000
HEALTHCHECK --interval=20s --timeout=4s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"

ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]
