# 🚀 Deploy Guide — Personal AI Platform (Local Ollama Only)

## Kiến trúc sau khi deploy
```
Internet → Cloudflare Workers (API Proxy) → Backend Spring Boot (local:8080) → Ollama (local:11434)
                      ↓
Cloudflare Pages (Frontend React build) → gọi API qua Workers
```

## Bước 1: Cài đặt Wrangler CLI
```bash
npm install -g wrangler
```

## Bước 2: Cấu hình Cloudflare API Token
1. Truy cập https://dash.cloudflare.com/profile/api-tokens
2. Tạo token mới với quyền:
   - **Zone** → Zone → Read
   - **Account** → Cloudflare Workers → Edit
   - **Account** → Cloudflare Pages → Edit
3. Copy token và thiết lập:
```bash
export CLOUDFLARE_API_TOKEN="your-real-api-token-here"
```

## Bước 3: Deploy API Proxy (Cloudflare Worker)
```bash
cd /Users/mainguyenbinhtan/Downloads/Projects/personal-ai-platform/deploy/cloudflare
wrangler deploy

# Nếu có domain riêng, cập nhật route:
# wrangler route add "api.your-domain.com/*" pap-ai-gateway --binding api
```

## Bước 4: Deploy Frontend (Cloudflare Pages)
```bash
# Build frontend với API URL trỏ tới Worker
cd /Users/mainguyenbinhtan/Downloads/Projects/personal-ai-platform/frontend
REACT_APP_API_URL=https://pap-ai-gateway.your-subdomain.workers.dev npx react-scripts build

# Deploy lên Cloudflare Pages
npx wrangler pages deploy build --project-name pap-frontend
```

## Bước 5: Cấu hình Backend (đảm bảo chạy trước khi deploy)
Backend Spring Boot phải chạy trên máy local:
```bash
cd /Users/mainguyenbinhtan/Downloads/Projects/personal-ai-platform/backend
java -jar target/platform-0.1.0.jar --server.port=8080
```

## Bước 6: Cấu hình Ollama (đảm bảo chạy)
```bash
ollama serve  # hoặc kiểm tra: curl http://localhost:11434/api/tags
```

## Lưu ý quan trọng
- **Worker proxy** chỉ là reverse proxy — toàn bộ logic AI chạy trên backend local của bạn
- **Ollama phải luôn chạy** trên máy local (port 11434)
- **Backend Spring Boot phải luôn chạy** (port 8080)
- **Frontend** chỉ là static files, gọi API qua Worker proxy

## Test sau khi deploy
```bash
# Test Worker proxy
curl https://pap-ai-gateway.your-subdomain.workers.dev/api/v1/status

# Test model chat
curl -X POST https://pap-ai-gateway.your-subdomain.workers.dev/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"Hello","provider":"ollama","model":"qwen3:8b","sessionId":"test","context":{}}'
```

## Model hỗ trợ (chỉ local Ollama)
| Model | Size | Latency | Status |
|-------|------|---------|--------|
| qwen3:8b | 8.2B | ~11s | ✅ Active |
| qwen2.5:14b | 14.8B | ~28s | ✅ Active |
| llama3.2:1b | 1.2B | ~3s | ✅ Active |

## Troubleshooting
- **502 Bad Gateway**: Backend chưa chạy hoặc Ollama chưa chạy
- **Timeout**: Model lớn (qwen2.5:14b) mất ~28s, chờ lâu hơn 60s
- **CORS error**: Worker đã cấu hình CORS, kiểm tra lại API URL trong frontend