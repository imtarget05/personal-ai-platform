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

### 6. AI Model Catalog (Production Ready)
**Coding Models:**
- Qwen3-Coder 32B/7B: Rất mạnh cho coding chuyên biệt, hợp viết mới, refactor, function calling
- DeepSeek R1: Mạnh về suy luận, debug logic khó, giải bài toán nhiều bước
- Llama 3.3 8B: Cho tác vụ lập trình tổng quát, boilerplate, refactor vừa phải

**Content Writing Models:**
- Qwen3 4B/7B: Viết content nhanh, outline, SEO draft, caption, bài social
- Hermes-3: Bám prompt tốt, trả lời tự nhiên cho content workflow

**Image Generation Models:**
- SDXL Base 1.0: Chất lượng cao, hệ sinh thái rộng
- DreamShaper 8: Nhẹ hơn, phù hợp máy yếu
- Realistic Vision v5.1: Ảnh chân thực, product shot, portrait
- Anything v5: Hợp anime/illustration

**Video Generation Models:**
- Wan 2.1: Text-to-video, image-to-video local
- HunyuanVideo: Video chất lượng cao
- LTX Video: Tạo clip ngắn từ prompt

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
- **gpt-oss-20b-2m**: ~20B parameters, **2M context** với YaRN RoPE scaling
- **gpt-oss-120b**: ~120B parameters - bỏ qua (cần GPU cao)

### Cách sử dụng LOCAL (không cần API key):

```bash
# 1. Chạy hệ thống
make up

# 2. Tải model GPT-OSS-20B (transformers)
pip install transformers accelerate optimum bitsandbytes
huggingface-cli download openai/gpt-oss-20b --local-dir models/gpt-oss-20b

# 3. Hoặc sử dụng script tự động
make setup-llm-gpt-oss

# 4. Gọi trong code - 128k context:
router.generate("prompt", model="gpt-oss-20b")

# 5. Gọi với 2M context (cho văn bản dài):
router.generate("prompt", model="gpt-oss-20b-2m", context_window=2000000)
```

### Ưu điểm GPT-OSS (Local):
- ✅ License Apache 2.0 (mở, có thể fine-tune)
- ✅ Context 128k dài (hoặc 2M với YaRN scaling)
- ✅ Hỗ trợ tool-calling tốt
- ✅ Chạy được trên 24GB RAM với quantization (q4_k_m)
- ✅ Không cần API key, chi phí = 0

### Context 2M - YaRN RoPE Scaling:
Khi dùng `gpt-oss-20b-2m`, hệ thống sẽ tự động áp dụng YaRN scaling để mở rộng context từ 128k lên 2 triệu token.

### Hugging Face API (tùy chọn - cho inference nhanh hơn):
Nếu có Hugging Face API key, có thể dùng inference API:
```bash
export HF_TOKEN=your_hf_token
router.generate("prompt", model="hf-gpt-oss-20b", use_api=true)
```

---

## 🙏 Tác giả

**Mai Nguyễn Bỉnh Tấn** — Personal AI Platform
