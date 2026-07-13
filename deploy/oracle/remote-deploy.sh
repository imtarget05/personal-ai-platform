#!/bin/bash
set -euo pipefail

ORACLE_IP="${1:-}"
SSH_USER="${2:-ubuntu}"
SSH_KEY="${3:-}"

if [ -z "$ORACLE_IP" ]; then
    echo "Usage: ./remote-deploy.sh <ORACLE_IP> [SSH_USER] [SSH_KEY_PATH]"
    echo "Example: ./remote-deploy.sh 123.45.67.89 ubuntu ~/.ssh/oracle"
    exit 1
fi

echo "🚀 Remote Deploy to Oracle: $ORACLE_IP"

# Build SSH args
SSH_ARGS="-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null"
if [ -n "$SSH_KEY" ]; then
    SSH_ARGS="-i $SSH_KEY $SSH_ARGS"
fi

# Upload scripts
TMP_DIR="/tmp/palp-deploy-$$"
mkdir -p "$TMP_DIR"

cat > "$TMP_DIR/install.sh" << 'INNER'
#!/bin/bash
set -euo pipefail
ARCH=$(uname -m)
if [ "$ARCH" != "aarch64" ]; then echo "❌ Not ARM64: $ARCH"; exit 1; fi
sudo apt update -qq && sudo apt install -y -qq docker.io docker-compose curl git > /dev/null 2>&1
sudo usermod -aG docker $USER
if ! command -v cloudflared &> /dev/null; then
  curl -sL https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-arm64.deb -o /tmp/cloudflared.deb
  sudo dpkg -i /tmp/cloudflared.deb > /dev/null 2>&1
fi
if [ ! -d personal-ai-platform ]; then git clone https://github.com/imtarget05/personal-ai-platform.git; fi
cd personal-ai-platform
[ -f .env ] || cp deploy/oracle/.env.oracle .env
sudo tee /etc/systemd/system/palp.service > /dev/null << 'SYSTEMD'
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
SYSTEMD
sudo systemctl daemon-reload && sudo systemctl enable palp.service
sudo docker compose -f deploy/oracle/docker-compose.oracle.yml up -d
IP=$(curl -s ifconfig.me)
echo "\n✅ Done http://$IP:3000"
INNER

chmod +x "$TMP_DIR/install.sh"

# Copy & execute
scp $SSH_ARGS "$TMP_DIR/install.sh" $SSH_USER@$ORACLE_IP:/tmp/install.sh
ssh $SSH_ARGS $SSH_USER@$ORACLE_IP "bash /tmp/install.sh"

echo "\n🎉 Remote deploy executed. Check output above."
