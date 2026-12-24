FROM python:3.11-slim-bookworm

# Production is the safe default for this image. Local Compose explicitly
# selects development and binds its ports to loopback.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    APP_ENV=production \
    PORT=8000 \
    CHROMA_DB_PATH=/data/chroma \
    HF_HOME=/data/model-cache/huggingface \
    TIKTOKEN_CACHE_DIR=/data/model-cache/tiktoken \
    TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates libgomp1 tesseract-ocr tesseract-ocr-eng \
    && test -f "${TESSDATA_PREFIX}/eng.traineddata" \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
# Use the existing pinned Torch version, with CPU wheels rather than CUDA.
RUN torch_version="$(sed -n 's/^torch==//p' requirements.txt | tr -d '\r')" \
    && test -n "$torch_version" \
    && python -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu "torch==${torch_version}+cpu" \
    && python -m pip install --no-cache-dir -r requirements.txt \
    && python -m pip check \
    && python -c "import torch; assert torch.version.cuda is None"

RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 --create-home app \
    && mkdir -p /data/chroma /data/model-cache/huggingface /data/model-cache/tiktoken \
    && chown -R 10001:10001 /data

# The allowlisted build context excludes secrets, PDFs and local indexes.
COPY *.py ./
USER 10001:10001
EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=180s --retries=10 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ['PORT'] + '/health', timeout=3).close()"

CMD ["sh", "-c", "exec python -m uvicorn main:app --host 0.0.0.0 --port \"${PORT}\" --workers 1"]
