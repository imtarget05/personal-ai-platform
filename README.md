# 🧠 Personal AI Platform

**Tự chạy 24/7 · Tự học · Tự kiếm tiền · Tự chuyển về STK**

Hệ thống AI cá nhân tích hợp từ **11 project** thành 1 monorepo hoàn chỉnh.

---

## 🏗 Kiến Trúc Tổng Quan

```
┌─────────────────────────────────────────────────────────────┐
│  Chat UI (3000)  │  Dashboard  │  Knowledge OS (3002)      │
│  Static HTML/JS    │  React/Vite  │  Next.js                  │
└────────┬─────────────────────┬────────────────────┬─────────┘
         │                     │                    │
         └────────────┬────────┴────────┬───────────┘
                      │                 │
              ┌───────┴───────┐  ┌─────┴──────┐
              │  AIOps Gateway │  │ n8n (5678) │
              │  FastAPI (8000)│  │ Workflows  │
              └───────┬───────┘  └────────────┘
                      │
         ┌────────────┼────────────┐
         │            │            │
    ┌────┴────┐ ┌────┴────┐ ┌────┴────┐
    │Harness  │ │Hermes   │ │Orchestrator│
    │(4000)   │ │(5000)   │ │(22+ agents)│
    │TS Bridge│ │Py Bridge│ │            │
    └────┬────┘ └────┬────┘ └────┬─────┘
         │            │           │
         └────────────┼───────────┘
                      │
              ┌───────┴───────┐
              │  LLM Router    │
              │  Ollama → Cloud│
              └───────┬───────┘
                      │
    ┌─────┬──────┬───┴───┬──────┬─────┐
    │     │      │       │      │     │
  Redis Qdrant Postgres Kafka RabbitMQ Ollama
  (cache)(vector)(db)   (queue)(events)(local LLM)
```

---

## 🚀 Cách Chạy

```bash
# 1. Cài đặt dependencies
make install

# 2. Khởi động toàn bộ stack
cp configs/.env.example .env
# Sửa .env với thông tin cá nhân (email, STK, QR, API keys)
make dev

# 3. Hoặc chạy infrastructure riêng
make up

# 4. Kiểm tra health
make status

# 5. Pull Ollama models
make setup-llm
```

---

## 📁 Cấu Trúc Thư Mục

```
personal-ai-platform/
├── apps/
│   ├── aiops-platform/       # AI-Agent-Automation gốc
│   ├── chat-ui/              # Giao diện chat 6 modes
│   ├── content-suite/        # Content workflow + SOP generator
│   ├── harness/              # TypeScript agent orchestrator
│   ├── hermes/              # Python multi-agent system
│   ├── knowledge-os/         # FastAPI + Next.js RAG
│   ├── n8n-orchestrator/     # n8n workflow engine
│   ├── news/                 # RSS crawler + dashboard
│   ├── ollama-bridge/        # Unified LLM Router
│   ├── reach/                # Social media CLI tool
│   ├── repo-assistant/       # MCP repo assistant
│   └── social-agent/         # Social automation + email template
├── agents/                   # 22+ specialized agents + gateway
├── lanes/
│   ├── lane1_rag/            # 6 kiến trúc RAG (CRAG, Self-RAG, Hybrid...)
│   ├── lane2_agents/         # Persistent memory 3-tier
│   └── lane3_mcp/            # Cross-agent communication
├── orchestration/            # Workflow engine (5 patterns)
├── packages/
│   └── shared-python/        # Config, Redis, Qdrant, Postgres, Models
├── integration/              # Harness + Hermes bridges
├── infra/                    # Prometheus, Grafana, Kafka
├── scripts/                  # Self-healing monitor
├── configs/.env.example      # Environment variables
├── docker-compose.yml        # 18+ services
├── Dockerfile               # AIOps Gateway
├── Makefile                 # Unified commands
└── MERGER_REVIEW_AND_PLAN.md # Kế hoạch chi tiết
```

---

## 🔧 Các Tính Năng Chính

### 1. Social Automation (n8n)
- **TikTok/YouTube/Facebook**: Tự động tạo content, đăng bài 6 tiếng/lần
- **QR Ngân hàng**: Tự động chèn vào mỗi bài đăng
- **Email template**: HTML template với QR, STK, thông tin cá nhân
- **Người gửi**: AI Agent tự động xác định `SENDER_NAME` từ context

### 2. Memory & Context Persistence
- **3-tier**: Redis (hot) + Postgres (warm) + Disk (cold)
- **Crash recovery**: Tự động phục hồi session, messages, context
- **Checkpointing**: Mỗi 30s lưu state vào Postgres
- **Cross-agent**: MCP protocol với circuit breaker, retry, DLQ

### 3. RAG Architecture (6 kiến trúc)
- **Simple RAG**: Retrieve → Generate
- **Hybrid RAG**: Semantic + Keyword + Rerank
- **CRAG**: Relevance scoring + Fallback search khi score thấp
- **Self-RAG**: Self-critique + Iterative retrieval (max 3 lần)
- **Graph RAG**: Entity/Relationship traversal
- **Agentic RAG**: Multi-tool routing + Validation

### 4. Guardrails & Security
- PII masking (phone, email, credit card, CMND)
- Prompt injection detection
- Harmful content filtering

### 5. Self-Healing
- Health check tất cả services
- Auto-restart Docker containers
- Slack alerts khi service down

---

## ⚙️ Environment Variables

```bash
# Cá nhân
PERSONAL_NAME="Mai Nguyễn Bỉnh Tấn"
PERSONAL_EMAIL=your-email@gmail.com
BANK_NAME="Vietcombank"
BANK_ACCOUNT="1234567890"
BANK_QR_URL=https://your-qr-image.png

# Social APIs
TIKTOK_ACCESS_TOKEN=...
YOUTUBE_ACCESS_TOKEN=...
FACEBOOK_ACCESS_TOKEN=...

# LLM
OPENAI_API_KEY=...
ANTHROPIC_API_KEY=...
OLLAMA_MODEL=qwen2.5:14b

# Infrastructure
DATABASE_URL=postgresql://...
REDIS_URL=redis://...
QDRANT_URL=http://...
```

---

## 📝 Kế Hoạch Phát Triển

| Phase | Nội dung | Trạng thái |
|-------|----------|------------|
| 1 | Core Infrastructure (Docker, Gateway, Shared) | ✅ Hoàn thành |
| 2 | Integration (Bridges, Social, n8n) | ✅ Hoàn thành |
| 3 | Frontend & UX | 🔄 Chuẩn bị |
| 4 | Production Hardening | 🔄 Chuẩn bị |
| 5 | Monetization & Deploy | 🔄 Chuẩn bất tri |

## 🧠 GPT-OSS Models (Apache 2.0 - Local)

**Model mới từ OpenAI - chạy local hoàn toàn:**
- **gpt-oss-20b**: ~20B parameters, 128k context - phù hợp với 24GB RAM
- **gpt-oss-120b**: ~120B parameters - bỏ qua (cần GPU cao)

### Cách sử dụng LOCAL (không cần API key):

```bash
# 1. Chạy hệ thống
make up

# 2. Tải model GPT-OSS-20B (transformers)
pip install transformers accelerate optimum bitsandbytes
huggingface-cli download openai/gpt-oss-20b --local-dir models/gpt-oss-20b

# 3. Hoặc sử dụng Ollama (khi hỗ trợ)
# ollama pull gpt-oss-20b

# 4. Gọi trong code:
router.generate("prompt", model="gpt-oss-20b")  # Chế độ local mặc định
```

### Ưu điểm GPT-OSS (Local):
- ✅ License Apache 2.0 (mở, có thể fine-tune)
- ✅ Context 128k dài
- ✅ Hỗ trợ tool-calling tốt
- ✅ Chạy được trên 24GB RAM với quantization (q4_k_m)
- ✅ Không cần API key, chi phí = 0

### Yêu cầu phần cứng:
- RAM: 24GB (đủ để chạy gpt-oss-20b với quantization)
- GPU: Tùy chọn (nếu có GPU sẽ nhanh hơn)

---

## 🙏 Tác giả

**Mai Nguyễn Bỉnh Tấn** — Personal AI Platform
