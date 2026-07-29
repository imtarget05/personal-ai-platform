# Personal AI Platform — Microservices Architecture

## Overview

Kiến trúc Microservice với Spring Boot API Gateway, tích hợp OpenInterpreter và OpenMontage.

```
                    React Frontend (:3000)
                          │
                          ▼
                  Spring Boot API (:8080)
                          │
     ┌──────────────┬──────────────┬──────────────┐
     ▼              ▼              ▼
 AI Gateway     OpenInterpreter  OpenMontage
 (Ollama/Qwen)     (:5000)         (:8000)
     │              │              │
     ▼              ▼              ▼
 Ollama/Qwen     Local Sandbox   Video Pipeline
 OpenAI/OpenRouter
                          │
     ┌──────────────┬─────┴────────┐
     ▼              ▼              ▼
 PostgreSQL      Qdrant         Redis
 (:5432)         (:6333)        (:6379)
```

## AI Gateway

### Interface
```java
public interface AIProvider {
    String getProviderName();
    ChatResponse chat(ChatRequest request);
    Flux<String> chatStream(ChatRequest request);
    String getDefaultModel();
    ExecuteResponse code(ExecuteRequest request);
    VideoCreateResponse video(VideoCreateRequest request);
    List<Map<String, Object>> search(String query, int topK);
    String summarize(String content);
}
```

### Providers
- **Ollama (Qwen local)** — Local LLM, chạy trên Mac mini. Model: `qwen2.5:7b` (Cloudflare-compatible, 7B parameters)
- **OpenAI** — GPT-4o, GPT-4o-mini (cloud)
- **OpenRouter** — Claude, Gemini, etc. (cloud)

### Qwen Model Sizes cho Cloudflare Deploy

| Model | Parameters | RAM | Cloudflare Compatible | Use Case |
|-------|-----------|-----|----------------------|----------|
| `qwen2.5:0.5b` | 0.5B | 1GB | ✅ | Edge inference, simple tasks |
| `qwen2.5:1.5b` | 1.5B | 2GB | ✅ | Lightweight chat, classification |
| `qwen2.5:3b` | 3B | 4GB | ✅ | General chat, code generation |
| `qwen2.5:7b` | 7B | 8GB | ✅ **Recommended** | Best balance speed/quality |
| `qwen2.5:14b` | 14B | 16GB | ⚠️ Heavy | High quality, needs GPU |
| `qwen2.5:32b` | 32B | 32GB | ❌ | Production, needs GPU |
| `qwen2.5:72b` | 72B | 64GB | ❌ | Max quality, needs GPU |

**Khuyến nghị:** `qwen2.5:7b` (7B parameters) là lựa chọn tối ưu cho Cloudflare deploy — đủ thông minh cho hầu hết tác vụ, chạy tốt trên 8GB RAM, không cần GPU.

### API Flow
```
User → React → Spring Boot → AI Gateway
                                  ├── Ollama/Qwen (local, qwen2.5:7b)
                                  ├── OpenAI (cloud, gpt-4o)
                                  └── OpenRouter (cloud, claude-3.5-sonnet)
                                  ├── OpenInterpreter (code execution)
                                  └── OpenMontage (video generation)
```

## Phase 1: OpenInterpreter Integration

### Architecture
```
Spring Boot → InterpreterService → OpenInterpreter CLI → Terminal
```

### API
```bash
POST /ai/execute
{
    "task": "Fix login API",
    "language": "python"
}
```

### Features
- Explain project
- Review code
- Generate CRUD
- Optimize SQL
- Fix Bug
- Write Test
- Generate Swagger
- Generate Dockerfile
- Generate Kubernetes YAML

## Phase 2: OpenMontage Integration

### Architecture
```
Spring Boot → MontageService → OpenMontage → FFmpeg → Remotion → Storage
```

### API
```bash
POST /video/create
{
    "topic": "REST API",
    "duration": 60
}
```

### Workflow
Prompt → Research → Script → Image → Voice → Subtitle → Video → Storage → URL

## Phase 3: Harness CI/CD

```
Git Push → Build → Unit Test → Sonar → Docker → Push Image → Deploy K8s → Health Check → Slack
```

## Database Schema

| Table | Description |
|-------|-------------|
| `ai_tasks` | Track all AI operations |
| `ai_sessions` | Conversation sessions |
| `chat_history` | Chat messages |
| `video_jobs` | Video generation jobs |
| `agent_logs` | Agent activity logs |
| `agent_memory` | Agent memories |
| `code_generation` | Code generation tasks |
| `workflow_history` | Workflow executions |

## Docker Compose Services

| Service | Port | Profile |
|---------|------|---------|
| backend | 8080 | microservices |
| frontend | 3000 | microservices |
| openinterpreter | 5000 | microservices |
| openmontage | 8000 | microservices |
| nginx | 80 | microservices |
| postgres | 5432 | core |
| redis | 6379 | core |
| qdrant | 6333 | core |
| ollama | 11434 | ai |

## Backend Packages

```
backend/src/main/java/com/personalai/platform/
├── ai/           # AIProvider interface + Ollama/OpenAI/OpenRouter providers
├── config/       # AppConfig, CorsConfig, WebClientConfig
├── controller/   # AIController, HealthController, GlobalExceptionHandler
├── gateway/      # GatewayService — central AI routing
├── interpreter/  # InterpreterService → OpenInterpreter
├── llm/          # LLMRouterService, ContextOptimizer, TokenOptimizer, AgentSkillRegistry
├── model/
│   ├── dto/      # 7 DTOs
│   └── entity/   # 8 JPA entities
├── montage/      # MontageService → OpenMontage
├── rag/          # RAGService, QwenRAGService (hybrid search, agentic retrieval)
├── repository/   # 7 Spring Data JPA repositories
├── service/      # AIService orchestrator
└── workflow/     # WorkflowService
```

## Quick Start

```bash
# Clone external repos
make clone-repos

# Start core infrastructure
make stack-core

# Start microservices
make stack-microservices

# Local development
make backend-build
make backend-run

make frontend-install
make frontend-run
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/chat` | Chat with AI |
| GET | `/api/v1/chat/stream` | Streaming chat (SSE) |
| POST | `/ai/execute` | Execute code via OpenInterpreter |
| POST | `/api/v1/execute` | Execute code (alias) |
| POST | `/video/create` | Create video via OpenMontage |
| POST | `/api/v1/video/create` | Create video (alias) |
| GET | `/api/v1/video/jobs/{jobId}` | Get video job status |
| GET | `/api/v1/search` | Vector search |
| POST | `/api/v1/summarize` | Summarize content |
| GET | `/api/v1/providers` | List available AI providers |
| GET | `/api/v1/status` | System status |
| GET | `/health` | Health check |