# 🚀 Oracle Cloud ARM Deployment

## Quick Deploy (1-liner)
```bash
curl -fsSL https://raw.githubusercontent.com/imtarget05/personal-ai-platform/main/deploy/oracle/install.sh | bash
```

## Manual Deploy

### 1. SSH into Oracle Instance
```bash
ssh ubuntu@YOUR_ORACLE_IP
```

### 2. Run Deploy Script
```bash
curl -fsSL https://raw.githubusercontent.com/imtarget05/personal-ai-platform/main/deploy/oracle/deploy.sh -o deploy.sh
chmod +x deploy.sh
./deploy.sh
```

### 3. Setup Cloudflare Tunnel (for public access)
```bash
cloudflared tunnel login
cloudflared tunnel create palp-ai
# Edit config path: ~/.cloudflared/config.yml
# Content: see cloudflared-config.yml in this folder
cloudflared tunnel run palp-ai
```

### 4. Enable Auto-start
```bash
sudo cp palp.service /etc/systemd/system/
sudo systemctl enable palp.service
sudo systemctl start palp.service
```

## Services After Deploy
- Chat UI: http://localhost:3000
- API Gateway: http://localhost:8000
- Ollama: http://localhost:11434
- Prometheus: http://localhost:9090
