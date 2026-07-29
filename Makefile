#####################################################################
# Personal AI Platform — Unified Monorepo
# Mai Nguyễn Bỉnh Tấn
# Tự chạy 24/7 · Tự học · Tự kiếm tiền · Tự chuyển về STK
#####################################################################

.PHONY: help preflight install dev local-ui local-api up down logs status clean test build setup-llm setup-llm-large setup-llm-medium setup-llm-small setup-llm-gpt-oss test-llm lint heal deploy-models hf-setup agent-daemon stack-core stack-ai stack-n8n stack-apps stack-monitoring stack-knowledge-os stack-frontend stack-full stack-microservices stack-ms backend-build backend-run frontend-install frontend-run

help:
	@echo "🧠 Personal AI Platform — Unified Commands"
	@echo ""
	@echo "  Setup & Install:"
	@echo "    make install              Install all dependencies (Python + Node)"
	@echo "    make preflight            Check required local tools and versions"
	@echo "    make setup-llm            Pull all Ollama models (8B-72B)"
	@echo "    make setup-llm-large      Pull 70B+ models (Qwen 72B, DeepSeek R1 70B, Llama 3.3 70B)"
	@echo "    make setup-llm-medium     Pull 30B models (Qwen 32B, DeepSeek Coder 33B)"
	@echo "    make setup-llm-small      Pull 8-14B models (Qwen 14B, DeepSeek 8B, Llama 3.2)"
	@echo "    make setup-llm-gpt-oss    Setup GPT-OSS models (Apache 2.0 - works with 24GB RAM)"
	@echo "    make hf-setup             Setup Hugging Face integration"
	@echo "    make deploy-models        Deploy all large models + GPT-OSS + HF setup"
	@echo ""
	@echo "  Docker & Services:"
	@echo "    make dev              Start full stack with docker-compose"
	@echo "    make local-ui         Serve Chat UI only at http://localhost:3000"
	@echo "    make local-api        Run gateway locally at http://localhost:8000"
	@echo "    make up               Start infrastructure (Redis, Qdrant, Postgres, Kafka, RabbitMQ, Ollama)"
	@echo "    make down             Stop all containers"
	@echo "    make logs             Show all service logs"
	@echo "    make status           Check health of all services"
	@echo "    make build            Rebuild all Docker images"
	@echo "    make clean            Remove volumes, containers, and cache"
	@echo ""
	@echo "  Testing & Linting:"
	@echo "    make test             Run all test suites"
	@echo "    make test-llm         Test LLM Router"
	@echo "    make lint             Lint Python code with ruff"
	@echo ""
	@echo "  Self-Healing:"
	@echo "    make heal             Run self-healing health check once"
	@echo "    make heal-daemon      Run self-healing monitor in background"
	@echo ""
	@echo "  Autonomous Agents:"
	@echo "    make agent-daemon     Run self-running autonomous agent system"

# ═══════════════════════════════════════════════════════════════
# Setup
# ═══════════════════════════════════════════════════════════════

preflight:
	@command -v docker >/dev/null || { echo "❌ Docker is required for the full stack"; exit 1; }
	@docker compose version >/dev/null || { echo "❌ Docker Compose v2 is required"; exit 1; }
	@python3 -c 'import sys; assert sys.version_info >= (3, 10), "Python 3.10+ is required"'
	@command -v node >/dev/null || { echo "❌ Node.js is required"; exit 1; }
	@echo "✅ Local prerequisites are available"

install:
	@echo "📦 Installing shared package..."
	cd packages/shared-python && pip install -e ".[all]"
	@echo "📦 Installing Python app dependencies..."
	cd apps/aiops-platform && pip install -r requirements.txt
	cd apps/repo-assistant && pip install -e .
	cd apps/news && pip install -r requirements.txt
	cd apps/reach && pip install -e .
	cd apps/n8n-orchestrator && pip install -r requirements.txt
	cd apps/hermes && pip install -r requirements.txt
	@echo "📦 Installing gateway deps..."
	pip install fastapi uvicorn httpx python-multipart pytest pytest-asyncio
	@echo "📦 Installing Node dependencies..."
	cd apps/content-suite/content-workflow && npm install
	cd apps/content-suite/sop-generator && npm install
	cd apps/knowledge-os/frontend && npm install
	cd apps/harness && npm install
	@echo "✅ All dependencies installed"

# ═══════════════════════════════════════════════════════════════
# Docker Compose
# ═══════════════════════════════════════════════════════════════

dev:
	@test -f .env || cp configs/.env.example .env
	docker compose up --build

local-ui:
	python3 -m http.server 3000 --directory apps/chat-ui/public

local-api:
	PYTHONPATH=.:packages/shared-python:apps/ollama_bridge uvicorn agents.gateway:app --host 127.0.0.1 --port 8000 --reload

up:
	@test -f .env || cp configs/.env.example .env
	docker compose up -d ollama redis qdrant postgres kafka rabbitmq n8n chat-ui

down:
	docker compose down

logs:
	docker compose logs -f --tail=100

status:
	@echo "🔍 Service Health Status:"
	@echo ""
	@echo "  Infrastructure:"
	@curl -s http://localhost:11434/api/tags 2>/dev/null | grep '"name"' | head -1 | sed 's/.*"name": "\([^"]*\)".*/    ✅ Ollama (\1)/' || echo "    ❌ Ollama"
	@curl -s http://localhost:6333/healthz 2>/dev/null | grep -q ok && echo "    ✅ Qdrant" || echo "    ❌ Qdrant"
	@redis-cli ping 2>/dev/null | grep -q PONG && echo "    ✅ Redis" || echo "    ❌ Redis"
	@pg_isready -h localhost -p 5432 -U pap 2>/dev/null && echo "    ✅ Postgres" || echo "    ❌ Postgres"
	@echo ""
	@echo "  Platform Services:"
	@curl -s http://localhost:8000/health 2>/dev/null | grep -q ok && echo "    ✅ AIOps Gateway (8000)" || echo "    ❌ AIOps Gateway (8000)"
	@curl -s http://localhost:3000 2>/dev/null | grep -q "Personal AI" && echo "    ✅ Chat UI (3000)" || echo "    ❌ Chat UI (3000)"
	@curl -s http://localhost:5678/healthz 2>/dev/null | grep -q ok && echo "    ✅ n8n (5678)" || echo "    ❌ n8n (5678)"
	@echo ""
	@echo "  Optional:"
	@curl -s http://localhost:8001/health 2>/dev/null | grep -q ok && echo "    ✅ Knowledge OS (8001)" || echo "    ❌ Knowledge OS (8001)"
	@curl -s http://localhost:8002/health 2>/dev/null | grep -q ok && echo "    ✅ Repo Assistant (8002)" || echo "    ❌ Repo Assistant (8002)"
	@echo ""
	@echo "  Kafka Topics:"
	@docker exec kafka kafka-topics --list --bootstrap-server localhost:29092 2>/dev/null | head -5 || echo "    ❌ Kafka"
	@echo ""

build:
	docker compose build --no-cache

# ═══════════════════════════════════════════════════════════════
# LLM Setup
# ═══════════════════════════════════════════════════════════════

setup-llm:
	@echo "🧠 Pulling all Ollama models (8B-72B)..."
	bash scripts/deploy_large_models.sh all

setup-llm-large:
	@echo "🧠 Pulling large models (70B+)..."
	bash scripts/deploy_large_models.sh large

setup-llm-medium:
	@echo "🧠 Pulling medium models (30B)..."
	bash scripts/deploy_large_models.sh medium

setup-llm-small:
	@echo "🧠 Pulling small models (8-14B)..."
	bash scripts/deploy_large_models.sh small

setup-llm-gpt-oss:
	@echo "🧠 Setting up GPT-OSS models (Apache 2.0)..."
	bash scripts/deploy_large_models.sh gpt-oss

setup-llm-docker:
	@echo "🧠 Pulling Ollama models via Docker..."
	docker exec ollama ollama pull qwen2.5:72b || true
	docker exec ollama ollama pull deepseek-r1:70b || true
	docker exec ollama ollama pull llama3.3:70b || true
	docker exec ollama ollama pull deepseek-coder:33b || true
	docker exec ollama ollama pull qwen2.5:14b || true

hf-setup:
	@echo "🤗 Setting up Hugging Face integration..."
	bash scripts/deploy_large_models.sh hf

deploy-models:
	@echo "🚀 Deploying all models + Hugging Face..."
	bash scripts/deploy_large_models.sh all

test-llm:
	@echo "🧪 Testing LLM Router..."
	cd apps/ollama_bridge && python3 -c \
		"import asyncio; from llm_router import LLMRouter; \
		r = LLMRouter(); print(asyncio.run(r.route('Viết code Python')))"

# ═══════════════════════════════════════════════════════════════
# Testing
# ═══════════════════════════════════════════════════════════════

test:
	@echo "🧪 Running tests..."
	cd apps/aiops-platform && pytest tests/ -v --tb=short
	cd apps/repo-assistant && pytest tests/ -v --tb=short
	cd apps/knowledge-os/backend && pytest tests/ -v --tb=short
	cd apps/news && pytest tests/ -v --tb=short
	cd apps/reach && pytest tests/ -v --tb=short
	cd apps/hermes && pytest tests/ -v --tb=short
	cd apps/harness && npm test

# ═══════════════════════════════════════════════════════════════
# Linting
# ═══════════════════════════════════════════════════════════════

lint:
	@echo "🔍 Linting Python code..."
	pip install ruff
	ruff check agents/ lanes/ orchestration/ scripts/ integration/ apps/hermes/
	ruff format --check agents/ lanes/ orchestration/ scripts/ integration/ apps/hermes/

# ═══════════════════════════════════════════════════════════════
# Self-Healing
# ═══════════════════════════════════════════════════════════════

heal:
	@echo "🩺 Running self-healing health check..."
	python scripts/self_heal.py

heal-daemon:
	@echo "🩺 Starting self-healing monitor..."
	python scripts/self_heal.py --daemon --interval 60

# ═══════════════════════════════════════════════════════════════
# Autonomous Agents
# ═══════════════════════════════════════════════════════════════

agent-daemon:
	@echo "🤖 Starting autonomous agent daemon..."
	python scripts/agent_daemon.py

# ═══════════════════════════════════════════════════════════════
# Cleanup
# ═══════════════════════════════════════════════════════════════

clean:
	docker compose down -v
	docker system prune -f
	rm -rf apps/aiops-platform/__pycache__
	rm -rf apps/knowledge-os/backend/__pycache__
	rm -rf apps/repo-assistant/__pycache__
	rm -rf apps/news/__pycache__
	rm -rf apps/reach/__pycache__
	rm -rf apps/hermes/__pycache__
	rm -rf apps/ollama_bridge/__pycache__
	rm -rf agents/__pycache__
	rm -rf lanes/__pycache__
	rm -rf orchestration/__pycache__
	rm -rf scripts/__pycache__
	@echo "🧹 Cleaned up"

# ═══════════════════════════════════════════════════════════════
# Stack Profiles
# ═══════════════════════════════════════════════════════════════

stack-core:
	@echo "🚀 Starting core stack..."
	docker compose up -d --profile core

stack-ai:
	@echo "🧠 Starting AI stack..."
	docker compose up -d --profile ai

stack-n8n:
	@echo "🔁 Starting n8n stack..."
	docker compose up -d --profile n8n

stack-apps:
	@echo "🧩 Starting apps stack..."
	docker compose up -d --profile apps

stack-monitoring:
	@echo "📊 Starting monitoring stack..."
	docker compose up -d --profile monitoring

stack-knowledge-os:
	@echo "📚 Starting Knowledge OS..."
	docker compose up -d --profile knowledge-os

stack-frontend:
	@echo "🖥️ Starting frontend stack..."
	docker compose up -d --profile frontend

stack-shipyard:
	@echo "🚢 Starting Shipyard Dashboard..."
	docker compose up -d --profile shipyard

stack-full: stack-core stack-ai stack-n8n stack-apps
	@echo "✅ Full stack started (without monitoring/knowledge-os/frontend). Use stack-monitoring / stack-knowledge-os / stack-frontend as needed."

# ═══════════════════════════════════════════════════════════════
# Microservices (Spring Boot + AI Gateway + OpenInterpreter + OpenMontage)
# ═══════════════════════════════════════════════════════════════

stack-microservices: stack-core
	@echo "🚀 Starting microservices stack (Spring Boot + AI Gateway)..."
	docker compose up -d --profile microservices
	@echo ""
	@echo "  Services:"
	@echo "    Frontend:     http://localhost:3000"
	@echo "    Backend API:  http://localhost:8080"
	@echo "    Interpreter:  http://localhost:5000"
	@echo "    Montage:      http://localhost:8003"
	@echo "    Nginx Proxy:  http://localhost:80"

stack-ms: stack-microservices

backend-build:
	@echo "🔨 Building Spring Boot backend..."
	cd backend && mvn clean package -DskipTests

backend-run:
	@echo "🚀 Running Spring Boot backend locally..."
	cd backend && mvn spring-boot:run -Dspring-boot.run.arguments="--server.port=8080"

frontend-install:
	@echo "📦 Installing frontend dependencies..."
	cd frontend && npm install --legacy-peer-deps

frontend-run:
	@echo "🚀 Running React frontend..."
	cd frontend && npm start

# ═══════════════════════════════════════════════════════════════
# Clone External Repos (OpenInterpreter, OpenMontage, Harness)
# ═══════════════════════════════════════════════════════════════

clone-repos:
	@echo "📦 Cloning external repos..."
	@test -d services/openinterpreter/repo || git clone https://github.com/OpenInterpreter/openinterpreter.git services/openinterpreter/repo
	@test -d services/openmontage/repo || git clone https://github.com/calesthio/OpenMontage.git services/openmontage/repo
	@test -d services/harness/repo || git clone https://github.com/harness/harness.git services/harness/repo
	@echo "✅ All repos cloned"

clone-openinterpreter:
	@test -d services/openinterpreter/repo || git clone https://github.com/OpenInterpreter/openinterpreter.git services/openinterpreter/repo
	@echo "✅ OpenInterpreter cloned"

clone-openmontage:
	@test -d services/openmontage/repo || git clone https://github.com/calesthio/OpenMontage.git services/openmontage/repo
	@echo "✅ OpenMontage cloned"

clone-harness:
	@test -d services/harness/repo || git clone https://github.com/harness/harness.git services/harness/repo
	@echo "✅ Harness cloned"
