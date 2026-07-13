#!/bin/bash
set -euo pipefail

echo "🚀 Deploy Personal AI Platform to Oracle Cloud ARM"

# Check if running on Oracle instance
echo "📋 Checking environment..."
if ! command -v docker &> /dev/null; then
    echo "❌ Docker not found. Installing..."
    sudo apt update && sudo apt install -y docker.io docker-compose curl git
    sudo usermod -aG docker $USER
    echo "✅ Docker installed. Please re-login and run this script again."
    exit 0
fi

if ! command -v cloudflared &> /dev/null; then
    echo "❌ Cloudflared not found. Installing..."
    curl -L https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-arm64.deb -o /tmp/cloudflared.deb
    sudo dpkg -i /tmp/cloudflared.deb
fi

echo "✅ Prerequisites OK"

# Clone repo if not exists
if [ ! -d "personal-ai-platform" ]; then
    echo "📥 Cloning repo..."
    git clone https://github.com/imtarget05/personal-ai-platform.git
fi

cd personal-ai-platform

echo "🔧 Configuration..."
if [ ! -f ".env" ]; then
    cp configs/.env.example .env 2>/dev/null || cp deploy/oracle/.env.oracle .env
    echo "⚠️  Please edit .env with your Supabase/Upstash/HF credentials"
    echo "   nano .env"
fi

echo "🐳 Starting Docker Compose..."
docker compose -f deploy/oracle/docker-compose.oracle.yml up -d

echo "⏳ Waiting for services..."
sleep 10

echo "📊 Status:"
docker compose -f deploy/oracle/docker-compose.oracle.yml ps

echo "\n✅ Deployment complete!"
echo "   Chat UI:    http://$(curl -s ifconfig.me):3000"
echo "   API:        http://$(curl -s ifconfig.me):8000"
echo "   Ollama:     http://$(curl -s ifconfig.me):11434"
echo "   Monitoring: http://$(curl -s ifconfig.me):9090"
