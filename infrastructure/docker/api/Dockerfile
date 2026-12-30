# API image. Build from the repository root:  docker build -f infrastructure/docker/api/Dockerfile -t careerpulse-api .
# CPU-only PyTorch keeps the image smaller. Models (data/ml), reports and the document index are mounted by docker-compose, not baked in.
FROM python:3.12-slim AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /src
RUN pip install --index-url https://download.pytorch.org/whl/cpu "torch==2.6.0"
COPY pyproject.toml README.md ./
COPY apps apps
COPY data_platform data_platform
COPY ingestion ingestion
COPY configs configs
RUN pip install ".[app,agents,ml]" && python -m spacy download en_core_web_sm

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HF_HOME=/cache/hf TRANSFORMERS_OFFLINE=0
RUN useradd --create-home --uid 10001 app && mkdir -p /cache /app/data/cache && chown -R app /cache /app
COPY --from=build /usr/local /usr/local
WORKDIR /app
COPY --chown=app apps apps
COPY --chown=app data_platform data_platform
COPY --chown=app ingestion ingestion
COPY --chown=app configs configs
COPY --chown=app alembic.ini alembic.ini
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=4).status == 200 else 1)"
CMD ["python", "-m", "uvicorn", "apps.backend.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
