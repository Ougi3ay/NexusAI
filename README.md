# Nexus AI

> Nexus AI is a modular, AI-native backend built with FastAPI, async SQLAlchemy, and PostgreSQL (`pgvector`). It provides a unified API layer for managing multi-provider LLM routing, stateful conversations, human-in-the-loop (HITL) agent workflows, hybrid retrieval-augmented generation (RAG), sandboxed tool execution, fine-tuning job orchestration, and built-in observability.


Batch 1 — Core Wiring & Auth (Start Here)
frontend/package.json (confirm scripts, dependencies, and PrismJS/router/state setup)

frontend/src/App.tsx (top-level tabs, auth state, and workspace mounting)

frontend/src/api/client.ts (base URL, Bearer token handling, refresh logic, error shape)

frontend/src/api/auth.ts (login/register/refresh/logout/me contracts)

Batch 2 — Chat & HITL (Highest Complexity)
frontend/src/api/chat.ts (conversation CRUD, message send, and SSE streaming helpers)

frontend/src/components/ChatHitlWorkspace.tsx (streaming, starter prompts, HITL resume, and prismjs rendering)

Batch 3 — Remaining Workspaces & API Clients
frontend/src/api/models.ts + frontend/src/components/ModelsAndKeysWorkspace.tsx

frontend/src/api/rag.ts + frontend/src/components/RagCitationsWorkspace.tsx

frontend/src/api/tools.ts + frontend/src/components/ToolSandboxRunner.tsx

frontend/src/api/training.ts, frontend/src/api/evals.ts, and frontend/src/components/TrainingAndEvalsDashboard.tsx

Recommended Build Order
models (start here)
Everything else calls an LLM or embedding model. Build the provider router, unified completion/streaming interface, token/cost tracking, and structured-output/tool-calling contracts first. Verify with a single smoke test before adding any orchestration.

auth
Lock down API keys, JWT/session identity, user/workspace scoping, and role permissions early. Retrofitting multi-tenant isolation into chat, rag, and agent checkpoints later is where subtle data leaks happen.

observability (thin v1)
Don't build a full dashboard yet—just wire structured logs, request/trace IDs, latency, token usage, and error capture before you add loops. Debugging a stuck agent stream or failing tool call without trace IDs is painful.

tools
Define your tool registry, JSON/Pydantic argument validation, timeouts, sandboxing, and structured error payloads. A tool should work reliably as a plain unit-tested function before an LLM ever decides to call it.

rag
Treat retrieval as a specialized tool: ingestion, chunking, embeddings (reusing models), hybrid search, and citation metadata. Verify retrieval quality independently of the agent prompt.

agent
Now wire the reason → act → observe loop on top of models, tools, and rag, with checkpointed state, explicit max_steps, and human-in-the-loop (HITL) interrupts for risky actions.

chat
Expose the user-facing layer: thread history, SSE streaming (separating status/reasoning events from final tokens), and the UI workspace wired to auth, chat, and agent resume endpoints.

training (last)
Fine-tuning, preference data, and automated eval loops only pay off once you have real traffic, logged traces from observability, and verified failure modes from agent and rag.