# ═══════════════════════════════════════════════════════════════
# Personal AI Platform — AIOps Gateway Dockerfile
# ═══════════════════════════════════════════════════════════════

FROM python:3.11-slim as builder

WORKDIR /build

# Install build deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libpq-dev && \
    rm -rf /var/lib/apt/lists/*

# Copy requirements first for layer caching
COPY packages/shared-python /build/packages/shared-python
COPY apps/ollama-bridge/requirements.txt /build/ollama-requirements.txt

RUN pip install --user --no-cache-dir \
    -e /build/packages/shared-python \
    -r /build/ollama-requirements.txt \
    fastapi uvicorn[standard] httpx asyncpg redis python-multipart \
    sentence-transformers qdrant-client kafka-python \
    langfuse prometheus-client pydantic-settings

# ═══════════════════════════════════════════════════════════════
# Runtime stage
# ═══════════════════════════════════════════════════════════════
FROM python:3.11-slim

WORKDIR /app

# Install runtime deps only
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 curl && \
    rm -rf /var/lib/apt/lists/*

# Copy installed packages from builder
COPY --from=builder /root/.local /root/.local
ENV PATH=/root/.local/bin:$PATH

# Copy source code
COPY agents/ /app/agents/
COPY apps/ollama-bridge/ /app/apps/ollama-bridge/
COPY lanes/ /app/lanes/
COPY orchestration/ /app/orchestration/
COPY integration/ /app/integration/
COPY packages/shared-python/ /app/packages/shared-python/
# Runtime configuration is supplied by Docker Compose. Never bake local
# credentials into an image (and configs/.env is intentionally not committed).

# Python path
ENV PYTHONPATH=/app:/app/packages/shared-python:/app/apps/ollama-bridge
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["uvicorn", "agents.gateway:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
