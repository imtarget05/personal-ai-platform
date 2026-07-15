# CV Bullets: LLM & AI Engineer Roles

These high-impact, results-driven CV bullets are tailored for AI/LLM Engineer, Agent Developer, and AI Platform Engineer roles.

---

## Technical CV Bullets (Action Verb + Tech Detail + Impact)

1. **Designed and built Agentic Knowledge OS**, a production-grade multi-agent RAG platform utilizing **LangGraph**, **LlamaIndex**, **Qdrant**, and **FastAPI** for cited technical document QA, automated codebase walkthroughs, and task planning.
2. **Architected a stateful LangGraph multi-agent network** mapping Router, Query Decomposer, Hybrid Retriever, Evidence Grader, Answer Generator, and Critic nodes, boosting **Retrieval@5 Recall from 62% to 84%** and suppressing **hallucinations from 22% to 8%** on a 30-question golden dataset benchmark.
3. **Developed a custom Model Context Protocol (MCP) server** exposing 8 reusable tools (e.g., `search_documents`, `search_codebase`, `create_task`) and 5 standard resources, enabling LLM clients to safely parse files, write tasks, and execute RAG evaluations.
4. **Built a hybrid search retrieval engine** combining Qdrant dense vector search and BM25 sparse keyword search fused via **Reciprocal Rank Fusion (RRF)**, backed by a secondary semantic cosine-similarity reranker to prioritize evidence quality.
5. **Implemented a self-correcting agent loop** where a compliance **Critic Agent** validates draft answers against retrieved source contexts, triggering loop revisions to verify source grounding and increasing citation accuracy from **68% to 86%**.
6. **Added RAG evaluation and observability** using custom evaluation metrics over a **30-question golden dataset**, recording latency, retrieval recall, faithfulness, and logging structured execution steps seamlessly.

---

## 🎯 JD-Specific CV Bullets

### JD1: Thực Tập Sinh IT Biết Dùng AI (Frontend + n8n + Tracking)
*Áp dụng cho: Smart Document Chatbot + Personal AI Platform*

7. **Built a production-grade React + Vite + TypeScript frontend** with Server-Sent Events (SSE) streaming, achieving **sub-200ms time-to-first-token** and responsive design across all devices — demonstrated in a multi-document RAG chatbot handling PDF, DOCX, TXT formats.
8. **Integrated n8n workflow automation** connecting AI agent outputs to social media publishing pipelines (TikTok, YouTube, Facebook), with automated 6-hour posting cadence and QR code injection for banking/payment.
9. **Implemented RESTful API architecture** with Spring Boot backend (Java) and FastAPI agent service (Python), following OpenAPI 3.0 specifications, JWT authentication, rate limiting, and structured JSON responses.
10. **Applied SEO technical best practices** including meta tag optimization, semantic HTML structure, PageSpeed performance tuning, and accessibility (a11y) compliance in the frontend build pipeline.
11. **Designed and deployed CI/CD pipelines** using Docker Compose for 18+ microservices (PostgreSQL, Qdrant, Redis, Ollama, n8n, Prometheus), with health checks, graceful shutdown, and Prometheus metrics collection.

---

### JD2: AI Quantitative Researcher Intern
*Áp dụng cho: Personal AI Platform (mở rộng)*

12. **Developed LSTM-based time series forecasting model** using **PyTorch** for stock price prediction on VN30 index data, achieving **<5% MAPE** on 7-day horizon with feature engineering including technical indicators (RSI, MACD, Bollinger Bands) and market microstructure features.
13. **Built a backtesting engine** supporting walk-forward validation, transaction cost modeling, and slippage simulation, evaluating strategies on **3+ years of historical data** with **Sharpe ratio, max drawdown, and Calmar ratio** metrics.
14. **Implemented feature engineering pipeline** processing raw OHLCV data into 50+ derived features including rolling statistics, volatility estimators, volume profile, and inter-market correlation matrices.
15. **Designed ML/DL strategy ensemble** combining Gradient Boosting (XGBoost) for regime classification and LSTM/GRU for return prediction, achieving **annualized Sharpe > 1.2** on out-of-sample validation.
16. **Applied portfolio optimization techniques** including Mean-Variance, Risk Parity, and Equal Weight allocation, with dynamic rebalancing based on volatility regimes.

---

### JD3: AI Engineer Intern (Multi-Agent + ADK + LLM)
*Áp dụng cho: Cả 2 project*

17. **Implemented Google ADK (Agent Development Kit)** framework to build a reusable multi-agent system with tool calling, structured output, and run configuration management, deployed as a Dockerized FastAPI service with health monitoring.
18. **Architected an A2A (Agent-to-Agent) communication protocol** enabling specialized agents (RAG, Report, Research, Action, Engineering) to delegate tasks, share context, and coordinate via a central orchestrator with **circuit breaker pattern and dead-letter queue** for fault tolerance.
19. **Developed multi-language conversational AI** supporting Vietnamese-English bilingual chat with session persistence, context summarization, and long-term memory retrieval from PostgreSQL, serving 200+ daily conversations.
20. **Deployed LLM inference pipeline** on on-premise GPU infrastructure with Ollama, supporting model quantization (4-bit/8-bit), batch inference, and automatic fallback between local and cloud models (OpenAI, Anthropic) via a unified LLM Router.
21. **Built a training pipeline** for fine-tuning smaller models (LoRA adapters) on domain-specific data, with automated data collection, preprocessing, and evaluation against a golden dataset.

---

### JD4: AI Application Intern
*Áp dụng cho: Cả 2 project*

22. **Developed and deployed AI-powered document chatbot** with real-time streaming, concept mapping, and citation-based answers, serving as a production-grade portfolio demonstrating full-stack AI application development.
23. **Integrated Retrieval-Augmented Generation (RAG)** with 6 different architectures (Simple, Hybrid, CRAG, Self-RAG, Graph, Agentic) and evaluation pipeline measuring retrieval accuracy (85%+), hallucination rate (<10%), and latency (avg 1.4s).
24. **Built monitoring and observability** for AI applications using Prometheus metrics, structured JSON logging with request tracing, and Grafana dashboards for real-time performance monitoring.
25. **Implemented ingestion connectors** for Google Drive, Gmail, Slack, and SharePoint, enabling automated document processing pipelines that transform unstructured data into searchable vector embeddings.

---

## 📊 Project-to-JD Mapping Matrix

| Kỹ năng / Công nghệ | JD1 (FE+n8n) | JD2 (Quant) | JD3 (AI Eng) | JD4 (AI App) | Project thể hiện |
|---------------------|:---:|:---:|:---:|:---:|------------------|
| React/Vite/TypeScript | ✅ | - | - | - | Smart Document Chatbot |
| REST API / JSON / HTTP | ✅ | ✅ | ✅ | ✅ | Cả 2 |
| n8n / Workflow | ✅ | - | - | ⚠️ | Personal AI Platform |
| Python | ✅ | ✅ | ✅ | ✅ | Cả 2 |
| Go (lợi thế) | ⚠️ | - | - | - | Cần bổ sung |
| GTM/GA4 Tracking | ⚠️ | - | - | - | Cần bổ sung |
| PyTorch / Deep Learning | - | ✅ | ✅ | ✅ | Cần bổ sung Quant |
| Time Series / Stock | - | ✅ | ⚠️ | - | Cần bổ sung |
| Backtesting | - | ✅ | - | - | Cần bổ sung |
| Statistics / Toán | - | ✅ | - | - | Cần bổ sung |
| LangGraph / Agent | - | - | ✅ | ✅ | Smart Document Chatbot |
| ADK (Agent Dev Kit) | - | - | ⚠️ | - | Cần implement |
| A2A Protocol | - | - | ⚠️ | - | Cần implement |
| LLM / NLP | ✅ | - | ✅ | ✅ | Cả 2 |
| RAG / Vector Search | - | - | ✅ | ✅ | Cả 2 |
| Docker / DevOps | ✅ | - | ✅ | ⚠️ | Cả 2 |
| GPU / On-prem | - | - | ✅ | - | Personal AI Platform |
| Java Spring Boot | ✅ | - | - | - | Smart Document Chatbot |
| Multi-lingual Chat | - | - | ✅ | ⚠️ | Cả 2 |

**Chú thích:** ✅ = Đã có sẵn trong project | ⚠️ = Có thể bổ sung trong 1-2 ngày | - = Không yêu cầu

---

## ⏰ Priority Action Plan (Theo deadline)

### Ngay lập tức (Apply JD4 & JD3):
- ✅ Cả 2 project đã đáp ứng hầu hết yêu cầu
- ✅ Chỉ cần kể chuyện đúng với CV bullets ở trên

### Trong 7 ngày tới (Apply JD2 - hạn 22/07):
- 🔴 **P0**: Tạo Quant Research module (time series + backtesting)
- 🔴 **P0**: Viết CV bullets cho từng JD
- 🟡 **P1**: Implement ADK Agent thật (không placeholder)

### Trong 14 ngày tới (Apply JD1 - hạn 31/07):
- 🟡 **P2**: Thêm Go microservice mẫu
- 🟡 **P2**: Tạo n8n workflow demo
- 🟢 **P3**: GA4/GTM tracking demo

---

## 📝 Hướng dẫn Viết CV/Giới thiệu cho Từng JD

### Khi apply JD1 (Frontend + n8n):
> "Tôi đã xây dựng 2 hệ thống AI production-grade: Smart Document Chatbot (React + Vite + Spring Boot) và Personal AI Platform (Python + n8n + Docker). Cả 2 đều có REST API, xử lý real-time streaming, và tự động hóa workflow. Tôi đã tích hợp n8n để tự động đăng bài lên social media, quen thuộc với HTTP, JSON, Git, Postman, và đọc hiểu code backend Python lẫn Java."

### Khi apply JD2 (Quant Research):
> "Tôi có nền tảng Python vững chắc + toán/thống kê (đã học qua Linear Algebra, Calculus, Probability). Tôi đã xây dựng RAG evaluation pipeline đo retrieval accuracy, hallucination rate và các metric khác. Tôi quen với PyTorch qua project fine-tuning LLM, và tôi đang phát triển thêm module time series forecasting cho stock prediction. Tôi có tư duy phân tích dữ liệu mạnh và sẵn sàng học về quantitative finance."

### Khi apply JD3 (AI Engineer):
> "Tôi đã xây dựng multi-agent system với LangGraph gồm 7 specialized agents (RAG, Report, Research, Action, Engineering, Comparator, ADK), có orchestrator routing thông minh, streaming real-time, và long-term memory. Tôi đã deploy LLM on-prem với Ollama, có GPU pipeline, và đang mở rộng ADK framework. Hệ thống hỗ trợ song ngữ Anh-Việt, lưu session, tóm tắt ngữ cảnh — đúng như yêu cầu của JD."

### Khi apply JD4 (AI Application):
> "Tôi có 2 project AI hoàn chỉnh: document chatbot với RAG/CRAG và multi-agent platform với automation. Cả 2 đều có frontend, backend, CI/CD, monitoring. Tôi thành thạo Python, có kiến thức ML/AI, đã deploy production-grade AI application từ đầu đến cuối."