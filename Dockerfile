# Backend image: FastAPI + the product catalogue. The React frontend is
# deployed separately (Vercel) and is not part of this image.
FROM python:3.12.15-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DB_DIR=/data

WORKDIR /app

# Dependencies first so code changes do not reinstall them.
COPY fastapi_server/requirements.txt .
RUN pip install -r requirements.txt

COPY fastapi_server/*.py fastapi_server/favicon.ico fastapi_server/bigbasket_products.csv ./

# Run as an unprivileged user; SQLite (products.db) is created in /data.
RUN useradd --system --uid 10001 --no-create-home app \
    && mkdir -p /data && chown app /data
USER app

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"]

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
