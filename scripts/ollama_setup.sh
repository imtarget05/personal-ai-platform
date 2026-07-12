#!/bin/bash

# Ollama Setup Script for Personal AI Platform
# This script installs Ollama and pulls recommended models.

OLLAMA_VERSION="0.1.32" # Latest stable version
OLLAMA_URL="https://ollama.com/download/ollama-linux-amd64" # Adjust for your OS/arch

# --- 1. Install Ollama ---
echo "--- Installing Ollama ---"
if command -v ollama &> /dev/null; then
    echo "Ollama is already installed."
else
    echo "Downloading Ollama..."
    curl -L $OLLAMA_URL -o /tmp/ollama
    chmod +x /tmp/ollama
    sudo mv /tmp/ollama /usr/local/bin/ollama
    echo "Ollama installed to /usr/local/bin/ollama"

    # Install as a systemd service (Linux only)
    if [[ "$OSTYPE" == "linux-gnu"* ]]; then
        echo "Setting up Ollama as a systemd service..."
        sudo useradd -r -s /bin/false -m -d /usr/share/ollama ollama
        sudo tee /etc/systemd/system/ollama.service > /dev/null <<EOF
[Unit]
Description=Ollama Service
After=network-online.target

[Service]
ExecStart=/usr/local/bin/ollama serve
User=ollama
Group=ollama
Restart=always
RestartSec=3
Environment="OLLAMA_HOST=0.0.0.0"

[Install]
WantedBy=default.target
EOF
        sudo systemctl daemon-reload
        sudo systemctl enable ollama
        sudo systemctl start ollama
        echo "Ollama service started."
    else
        echo "Ollama installed, but not set up as a service. Please start it manually: ollama serve"
    fi
fi

# --- 2. Pull Recommended Models ---
echo "--- Pulling Recommended Models ---"

# Check if Ollama server is running
if ! curl -s http://localhost:11434/api/tags > /dev/null; then
    echo "Ollama server is not running. Please start it first (e.g., 'ollama serve' or 'sudo systemctl start ollama')."
    echo "Skipping model pull."
    exit 1
fi

MODELS=(
    "qwen2.5:7b"
    "deepseek-coder:6.7b"
    "llama3:8b"
)

for model in "${MODELS[@]}"; do
    echo "Pulling $model..."
    ollama pull "$model"
    if [ $? -eq 0 ]; then
        echo "$model pulled successfully."
    else
        echo "Failed to pull $model. Please check your internet connection or Ollama logs."
    fi
done

echo "--- Ollama setup complete ---"
echo "You can now run 'ollama list' to see installed models."
echo "If you encounter issues, check Ollama documentation: https://ollama.com/docs/faq"