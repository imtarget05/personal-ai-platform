# Kế Hoạch Merger — Personal AI Platform

## Tóm tắt

Merger **11 project AI** thành 1 monorepo hoàn chỉnh, chạy 1 lệnh `docker-compose up`.

## Các project gốc

| # | Project | Tech | Đã merger |
|---|---------|------|-----------|
| 1 | AI-Agent-Automation | Python, FastAPI, LangGraph | ✅ apps/aiops-platform |
| 2 | AI-Content-Workflow-System | Node.js, OpenRouter | ✅ apps/content-suite/content-workflow |
| 3 | AI-SOP-Generator | Next.js, React | ✅ apps/content-suite/sop-generator |
| 4 | Harness | TypeScript, Node.js | ✅ apps/harness + integration/bridge.ts |
| 5 | MCP-repo-assistant | Python, FastAPI, LangGraph | ✅ apps/repo-assistant |
| 6 | Agent-Reach | Python | ✅ apps/reach |
| 7 | News | Python | ✅ apps/news |
| 8 | agentic-knowledge-os | Python, FastAPI, Next.js | ✅ apps/knowledge-os |
| 9 | n8n-workflows | n8n | ✅ apps/n8n-orchestrator |
| 10 | deep-research-report.md | Markdown | ✅ docs/ARCHITECTURE_RESEARCH.md |
| 11 | hermes-agent | Python | ✅ apps/hermes + integration/bridge.py |

## Logic đã tích hợp

### Từ Harness
- **Orchestrator**: Fallback chain routing (Hermes → rule → semantic → remote)
- **Intent Detection**: Keyword-based routing (có thể thay bằng NLP)
- **Integration Bridge**: TypeScript bridge kết nối với Kafka/RabbitMQ/Redis

### Từ Hermes
- **Mixture-of-Agents (MoA)**: Chạy nhiều model song song, aggregate kết quả
- **Sub-agent Delegation**: Tạo agent con cho từng task cụ thể
- **Skill Registry**: research, code, content, social
- **Cost Tracking**: Theo dõi token usage
- **Integration Bridge**: Python bridge kết nối với platform

### Từ AI-Agent-Automation
- **Self-Healing**: Monitor services, auto-restart, Slack alert
- **Guardrail**: PII masking, prompt injection detection
- **Approval Flow**: Human-in-the-loop cho dangerous ops
- **Corrective RAG**: Query expansion + re-ranking + LLM grading

### Từ deep-research-report.md
- **Architecture**: Containerized, layered (Inference → Orchestrator → Data Store → Frontend)
- **Optimization**: vLLM for production, Q4_K_M quantization
- **Communication**: LangGraph DAG + RabbitMQ/Kafka async
- **Security**: Sandboxed execution, encrypt at rest/transit

## Kiến trúc tổng thể

```
┌─────────────────────────────────────────────────────────────┐
│                    Chat UI (localhost:3000)                │
│         Research | Content | Code | Social | Trading        │
└────────────────────┬────────────────────────────────────────┘
                     │
        ┌────────────┴────────────┐
        │   AIOps Gateway (8000)  │
        │   LangGraph Router      │
        └────┬────────┬──────────┘
             │        │
    ┌────────┘        └────────┐
    ▼                          ▼
 Harness (4000)           Hermes (5000)
 Agent Orchestrator      Multi-Agent System
    │                          │
    └────────────┬─────────────┘
                 │
    ┌────────────┴────────────┐
    ▼                         ▼
 Ollama (Qwen/DeepSeek)   Cloud LLM (OpenAI/Claude)
    │                         │
    └────────────┬────────────┘
                 │
    ┌────────────┼────────────┐
    │            │            │
  Redis      Kafka      RabbitMQ
  (cache)   (queue)    (events)
    │            │            │
    └────────────┼────────────┘
                 │
    ┌────────────┴────────────┐
    │                         │
  Qdrant                 Postgres
  (vector)                (db)
```

## Cách chạy

```bash
make dev         # Chạy 18 services
make setup-llm   # Pull Qwen, DeepSeek, Llama
make status      # Health check all
make test-llm    # Test LLM Router
```

## Kế hoạch phát triển tiếp theo

1. **Phase 1**: Chạy ổn định với Ollama local
2. **Phase 2**: Tích hợp vLLM cho production throughput
3. **Phase 3**: Deploy lên Cloudflare Workers
4. **Phase 4**: Thêm custom models fine-tuned trên dữ liệu cá nhân
5. **Phase 5**: Auto-monetization pipeline