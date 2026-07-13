#!/bin/bash
set -euo pipefail

# Detect architecture
ARCH=$(uname -m)
if [ "$ARCH" != "aarch64" ]; then
    echo "❌ This script is for ARM64 (aarch64) only. Current: $ARCH"
    exit 1
fi

echo "🚀 Oracle ARM64 Deployment Script"

# Install dependencies
echo "📦 Installing Docker + tools..."
sudo apt update -qq
sudo apt install -y -qq docker.io docker-compose curl git > /dev/null 2>&1
sudo usermod -aG docker $USER

# Install cloudflared
if ! command -v cloudflared &> /dev/null; then
    echo "☁️ Installing cloudflared..."
    curl -sL https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-arm64.deb -o /tmp/cloudflared.deb
    sudo dpkg -i /tmp/cloudflared.deb > /dev/null 2>&1
fi

# Clone repo
if [ ! -d "personal-ai-platform" ]; then
    echo "📥 Cloning repo..."
    git clone https://github.com/imtarget05/personal-ai-platform.git
fi

cd personal-ai-platform

# Setup env
if [ ! -f ".env" ]; then
    echo "⚙️  Creating .env..."
    cp deploy/oracle/.env.oracle .env
    echo "⚠️  EDIT .env with your credentials: nano .env"
fi

# Create systemd service
echo "🔧 Installing systemd service..."
sudo tee /etc/systemd/system/palp.service > /dev/null << 'SERVICEFILE'
[Unit]
Description=Personal AI Platform
After=docker.service
[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=/home/ubuntu/personal-ai-platform
ExecStart=/usr/bin/docker compose -f deploy/oracle/docker-compose.oracle.yml up -d
ExecStop=/usr/bin/docker compose -f deploy/oracle/docker-compose.oracle.yml down
[Install]
WantedBy=multi-user.target
SERVICEFILE
sudo systemctl daemon-reload
sudo systemctl enable palp.service

# Start services
echo "🐳 Starting Docker Compose..."
docker compose -f deploy/oracle/docker-compose.oracle.yml up -d

IP=$(curl -s ifconfig.me)
echo "\n✅ Deployment complete!"
echo "   Chat UI:    http://$IP:3000"
echo "   API:        http://$IP:8000"
echo "   Ollama:     http://$IP:11434"
echo "   Monitoring: http://$IP:9090"
echo "\n⚠️  Next: Setup Cloudflare Tunnel for public HTTPS"
echo "   cloudflared tunnel login"
echo "   cloudflared tunnel create palp-ai"
