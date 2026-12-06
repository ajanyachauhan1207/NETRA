FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

ARG INSTALL_PROD=false

COPY requirements.txt requirements-prod.txt ./
RUN pip install --no-cache-dir -r requirements.txt && \
    if [ "$INSTALL_PROD" = "true" ]; then pip install --no-cache-dir -r requirements-prod.txt; fi

COPY . .

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import httpx; r = httpx.get('http://127.0.0.1:8000/health', timeout=3); assert r.status_code == 200"

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
