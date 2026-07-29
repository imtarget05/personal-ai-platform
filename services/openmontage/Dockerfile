# OpenMontage Service — wraps the cloned OpenMontage repo
# Repo: https://github.com/calesthio/OpenMontage.git
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies (ffmpeg for video, node for Remotion)
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg curl nodejs npm git \
    && rm -rf /var/lib/apt/lists/*

# Copy the cloned repo
COPY repo/ /app/repo/

# Install OpenMontage Python dependencies
RUN pip install --no-cache-dir -r /app/repo/requirements.txt

# Install Remotion CLI for video rendering
RUN npm install -g @remotion/cli

# Install OpenMontage package
RUN cd /app/repo && pip install -e .

# Copy our API wrapper server
COPY server.py /app/server.py

EXPOSE 8000

CMD ["python", "server.py"]