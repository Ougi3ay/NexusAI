src
├── nexus
│   ├── main.py
│   ├── py.typed
│   ├── cmd/                        # CLI entrypoints (keep thin; delegate to modules)
│   ├── shared/                     # Truly cross-cutting primitives only
│   │   ├── config.py
│   │   ├── security/
│   │   │   └── crypto.py
│   │   └── db/
│   │       └── session.py          # Engine, Base metadata, session factory
│   └── modules/
│       ├── auth/
│       │   ├── api.py              # v1 router
│       │   ├── service.py
│       │   └── models.py
│       ├── chat/
│       │   ├── api.py
│       │   ├── domain.py
│       │   ├── service.py
│       │   └── models.py
│       ├── agent/
│       │   ├── api.py
│       │   ├── domain.py
│       │   ├── orchestrator.py
│       │   ├── graph.py
│       │   └── checkpointer.py
│       ├── models/                 # LLM routing & health
│       │   ├── api.py
│       │   ├── domain.py
│       │   ├── router.py
│       │   ├── factory.py
│       │   └── health.py
│       ├── rag/
│       │   ├── api.py
│       │   ├── domain.py
│       │   ├── service.py
│       │   ├── chunker.py
│       │   ├── embeddings.py
│       │   └── models.py
│       ├── tools/
│       │   ├── api.py
│       │   ├── domain.py
│       │   ├── registry.py
│       │   ├── http_tool.py
│       │   └── python_sandbox.py
│       ├── evals/
│       │   ├── api.py
│       │   └── service.py
│       ├── observability/
│       │   ├── api.py
│       │   ├── domain.py
│       │   ├── metrics.py
│       │   └── rate_limiter.py
│       └── training/
│           ├── api.py
│           ├── domain.py
│           ├── service.py
│           ├── queue.py
│           └── worker.py
└── nexus_ai.egg-info/              # Git-ignored build artifact (avoid committing)