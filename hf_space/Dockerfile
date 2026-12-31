FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    FRAUDWEAVE_MODELS_DIR=/app/models \
    FRAUDWEAVE_MAX_UPLOAD_BYTES=10485760 \
    FRAUDWEAVE_ANALYSIS_TIMEOUT=120 \
    FRAUDWEAVE_RATE_LIMIT_PER_MINUTE=30 \
    FRAUDWEAVE_OCR_LANGUAGES=en

RUN apt-get update \
    && apt-get install -y --no-install-recommends libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && python -c "from rapidocr_onnxruntime import RapidOCR; RapidOCR()"

COPY app.py service.py ./
COPY fraudweave ./fraudweave
COPY models ./models

RUN useradd --create-home --uid 1000 appuser \
    && chown -R appuser:appuser /app
USER 1000

EXPOSE 7860
HEALTHCHECK --interval=30s --timeout=5s --start-period=45s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:7860/health', timeout=4)"

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "7860", "--workers", "1", "--timeout-keep-alive", "75"]
