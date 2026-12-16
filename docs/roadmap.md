# Nexus AI - Project Roadmap

> Development roadmap for building a general-purpose AI assistant and autonomous agent platform using Python 3.12+, FastAPI, LangChain, LangGraph, PostgreSQL (`pgvector`), Redis, and PyTorch/PEFT/TRL.

## Development Phases

- [x] **Phase 1: Project Foundation** — Repository structure, `pyproject.toml`, `docker-compose.yml` (PostgreSQL + `pgvector`, Redis, MinIO), Pydantic settings, async SQLAlchemy + Alembic, auth/RBAC, health checks, and baseline tests.
- [x] **Phase 2: LLM Engine** — Centralized Model Registry, Fernet-encrypted API key vault, LangChain adapters (OpenAI, Google Gemini, Anthropic Claude, OpenRouter, Hugging Face, Ollama), capability metadata, health checks, retries, fallbacks, and token/cost tracking.
- [x] **Phase 3: Conversation Engine** — Thread and message persistence, dynamic context window management, system prompt configuration, and Server-Sent Events (SSE) token streaming.
- [x] **Phase 4: Agent Runtime** — Stateful LangGraph `StateGraph` execution runtime, PostgreSQL checkpointing, execution limits (max steps/tokens), error recovery, and human-in-the-loop interrupts.
- [x] **Phase 5: Tool Engine** — Dynamic tool registry with Pydantic input/output schemas, RBAC permission policies, HTTP/web search/file/database tools, isolated Docker Python sandbox, and audit logging.
- [x] **Phase 6: RAG Engine**
- [x] **Phase 6: Memory Engine** — Redis working memory, automated episodic conversation summarization, semantic long-term memory (`pgvector`), TTL expiration, and user-scoped memory controls.
- [x] **Phase 7: Fine-Tuning & Isolated Worker Architecture**
- [ ] **Phase 7: Knowledge Engine & RAG** — Async document ingestion (PDF, DOCX, Markdown, Web), semantic chunking, embedding generation, hybrid search (`pgvector` + `tsvector`), reranking, metadata filters, versioning, and source citations.
- [ ] **Phase 8: Reasoning & Planning Engine** — Plan-and-Execute LangGraph workflows, task decomposition, observation evaluation, dynamic replanning on tool failures, and structured reasoning traces.
- [ ] **Phase 9: Multimodal Engine** — Image and audio upload to object storage, vision/multimodal model routing, multimodal message schemas, and visual/document analysis.
- [ ] **Phase 10: Model Training & Fine-Tuning** — Isolated `nexus-trainer` subsystem using PyTorch, Transformers, PEFT, and TRL for dataset validation/preprocessing, SFT/LoRA/QLoRA training, evaluation, checkpointing, and Model Registry integration.
- [ ] **Phase 11: Multi-Agent System** — LangGraph supervisor/orchestration patterns coordinating specialized agents (Research, Knowledge, Data Analysis, Coding, Customer Support, Planning, Execution) with strict state and tool boundaries.
- [ ] **Phase 12: Evaluation & Production Deployment** — LangSmith tracing, RAG and agent evaluation suites, prompt injection guardrails, rate limiting, observability, and production hardening.

## Execution Rule

Implement **one phase at a time** and wait for explicit approval before advancing to the next phase.