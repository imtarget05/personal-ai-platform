FROM python:3.12-slim
WORKDIR /app
COPY server.py .
COPY automation.py .
COPY shipyard/ shipyard/
RUN pip install --no-cache-dir fastapi uvicorn httpx pydantic pydantic-settings asyncpg
EXPOSE 8091
ENV PORT=8091
CMD ["python", "-m", "uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8091"]
