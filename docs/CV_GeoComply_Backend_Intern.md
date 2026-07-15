# MAI NGUYEN BINH TAN
**Software Engineer Intern (Backend) Candidate**  
📍 Ho Chi Minh City, Vietnam | ✉️ tanmainguyenbinh@gmail.com | 📞 +84 397134170  
🔗 [linkedin.com/in/mainguyenbinhtan2005](https://linkedin.com/in/mainguyenbinhtan2005) | 🌐 [github.com/mainguyenbinhtan](https://github.com/mainguyenbinhtan)

---

## PROFILE

Fourth-year IT student at UIT (GPA 3.5/4). Built **2 production-grade** backend systems: a multi-agent AI platform (FastAPI, Python, PostgreSQL, Redis, Docker) and a document chatbot (Spring Boot, Java, REST APIs). Experienced in designing RESTful APIs, database modeling (PostgreSQL, Qdrant, Redis), Docker containerization, CI/CD pipelines, and observability (Prometheus/Grafana). Self-driven problem-solver who proactively identifies edge cases, implements fault tolerance (circuit breakers, retry logic, fallback mechanisms), and writes testable code. Eager to contribute to high-scale production systems.

---

## EDUCATION

**University of Information Technology (UIT)** — VNU-HCM  
*Information Technology | GPA: 3.5/4.0*  
Sep 2023 – Jun 2027 | Ho Chi Minh City, Vietnam

**Certificates:**  
✅ TOEIC 4 Skills: 805 | ✅ Google IT Automation with Python | ✅ Google AI Essentials

---

## TECHNICAL SKILLS

| Category | Technologies |
|---|---|
| **Backend** | Python (FastAPI), Java (Spring Boot 3), REST APIs, WebSocket, SSE |
| **Database** | PostgreSQL, Redis, Qdrant (Vector DB), SQL |
| **DevOps** | Docker & Docker Compose, Git/GitHub, Linux, CI/CD, Prometheus |
| **Testing & QA** | Eval-driven development, benchmark pipelines, unit testing |
| **Data & APIs** | JSON, HTTP/REST, OpenAPI 3.0, WebSocket, JWT auth, rate limiting |
| **Languages** | Python, Java, TypeScript, JavaScript |

---

## PROFESSIONAL EXPERIENCE

### Backend & Systems Engineer | Personal AI Platform
*Python, FastAPI, Docker, PostgreSQL, Redis, ADK, A2A Protocol* | **Personal Project**

- **Architected multi-agent backend service** with FastAPI: designed API contracts, request/response models, rate limiting (Redis-backed), JWT authentication, and structured JSON logging with request tracing.
- **Implemented fault tolerance patterns**: CircuitBreaker auto-stops calls to failing agents, DeadLetterQueue stores failed tasks for retry with exponential backoff — demonstrating proactive risk handling and production-minded design.
- **Built A2A (Agent-to-Agent) protocol**: capability indexing, task delegation, and timeout handling across 7 specialized backend services.
- **Containerized 18+ microservices** (PostgreSQL, Redis, Qdrant, Ollama, n8n, Prometheus) with Docker Compose: health checks, graceful shutdown, resource limits, and Prometheus metrics collection.
- **Stack**: Python, FastAPI, PostgreSQL, Redis, Docker, Prometheus, Git.

### Backend & API Developer | Smart Document Chatbot (Agentic CRAG Platform)
*Java Spring Boot, Python FastAPI, PostgreSQL, Qdrant, Docker, React* | **Personal Project**

- **Built dual-backend architecture**: Spring Boot 3 (Java) for user-facing API and FastAPI (Python) for AI agent orchestration, following OpenAPI 3.0 specifications.
- **Developed RESTful APIs** with JWT authentication, rate limiting, SSE streaming (sub-200ms time-to-first-token), and structured JSON responses.
- **Designed database schemas** in PostgreSQL for session persistence, long-term memory, and context summarization across 200+ daily conversations.
- **Implemented Corrective RAG pipeline**: confidence evaluation → query reformulation → web search fallback → streaming response — ensuring graceful degradation under uncertainty.
- **Managed full deployment lifecycle**: Docker Compose, health checks, environment configuration, and monitoring setup.
- **Stack**: Java (Spring Boot), Python (FastAPI), PostgreSQL, Qdrant (Vector DB), Docker, Git.

---

## KEY PROJECTS & ACHIEVEMENTS

### 🔹 Multi-Agent Platform (22+ Agents)
- Designed and deployed 22 specialized agents with auto-improvement pipeline: generate → evaluate → improve → notify Slack.
- Implemented local LLM inference with GPU + automatic cloud fallback (OpenAI, Anthropic) via unified LLM Router.
- **Key takeaway**: Built a production-grade system end-to-end — from API design to deployment to monitoring.

### 🔹 Agentic RAG System
- Architected LangGraph multi-agent orchestration with 7 specialized agents (RAG, Report, Research, Action, Engineering, Comparator, ADK).
- Evaluation pipeline measured **Retrieval@5 Recall: 62% → 84%** and **hallucination rate: 22% → 8%** on a 30-question golden dataset — demonstrating data-driven quality improvement.

---

## ADDITIONAL

- **Languages**: Vietnamese (native), English (TOEIC 805 — proficient in written & verbal)
- **Open Source**: Active GitHub profile with documented projects, README-driven development
- **Soft Skills**: Proactive risk communication, comfort with ambiguity, cross-functional collaboration, self-learner
- **Interests**: Backend infrastructure, distributed systems, production reliability, API design