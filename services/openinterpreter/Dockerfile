# OpenInterpreter Service — wraps the cloned openinterpreter repo
# Repo: https://github.com/OpenInterpreter/openinterpreter.git
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    git curl build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy the cloned repo
COPY repo/ /app/repo/

# Install Open Interpreter from pip (the repo is available for reference/customization)
RUN pip install --no-cache-dir open-interpreter fastapi uvicorn

# Copy our API wrapper server
COPY server.py /app/server.py

EXPOSE 5000

CMD ["python", "server.py"]