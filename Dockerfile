# A hardened production image for Render (or any Docker-compatible host).
# Python 3.12 has broad wheel support for the PDF/OCR dependencies.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HV_SEMANTIC=0 \
    HV_DATA_DIR=/var/data

WORKDIR /app

# Tesseract provides Vietnamese OCR for uploaded scans and image-only PDFs.
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-vie \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system appuser \
    && useradd --system --gid appuser --home-dir /app --no-create-home appuser

COPY requirements.production.txt ./requirements.production.txt
RUN pip install --no-cache-dir -r requirements.production.txt

# Copy only runtime modules and compiled UI assets (exclude tests, scripts, and dev sources).
COPY core ./core
COPY server ./server
COPY migrations ./migrations
COPY data ./data
COPY ui ./ui
COPY artifacts/hocvu/dist/public ./artifacts/hocvu/dist/public
COPY manage.py .env.example ./

RUN mkdir -p /var/data /app/data/audio /app/data/backups \
    && chown -R appuser:appuser /var/data /app/data

USER appuser

EXPOSE 10000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import os, urllib.request; p = os.environ.get('PORT', '10000'); urllib.request.urlopen(f'http://127.0.0.1:{p}/api/health', timeout=4).read()"

CMD ["sh", "-c", "python manage.py serve --host 0.0.0.0 --port ${PORT:-10000}"]
