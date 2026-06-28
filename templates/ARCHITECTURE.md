# Architecture Decision Records

## ADR 001: Why SQLite for persistence?

**Status:** Accepted

**Context:** We needed a lightweight database for storing results/logs without requiring external infrastructure (PostgreSQL, Redis, etc.). The project is designed to be self-contained and runnable locally without Docker.

**Decision:** Use SQLite for all persistence needs.

**Consequences:**
- ✅ Zero setup — works out of the box
- ✅ Single file — easy to back up, inspect with any SQLite browser
- ✅ No network dependency — works offline
- ❌ Not suitable for concurrent writes at scale
- ❌ No built-in replication or clustering

**Alternative considered:** PostgreSQL. Rejected because it adds infrastructure complexity that conflicts with the "clone and run" philosophy. If scale becomes a concern, PostgreSQL is a straightforward migration path.

---

## ADR 002: Why OpenAI GPT-4o-mini as the default model?

**Status:** Accepted

**Context:** We needed a capable, fast, and cost-effective model for the primary use case.

**Decision:** Use GPT-4o-mini as the default. Make the model configurable via environment variable.

**Rationale:**
- GPT-4o-mini is ~20× cheaper than GPT-4o while retaining 95%+ of capability for most tasks
- Cost per evaluation run is <$0.01, making CI integration affordable
- Switching to GPT-4o is one line change via `EVAL_MODEL` env var

**Alternatives considered:**
- Claude 3.5 Haiku: Similar price, slightly different output style. Could be added as fallback.
- Local models (Llama 3, Mistral): Rejected due to inference complexity and hardware requirements.
- GPT-4o: Available as upgrade path when higher quality is needed.

---

## ADR 003: Why FastAPI for the API layer?

**Status:** Accepted

**Context:** Several projects expose REST APIs. We needed a framework with async support, automatic OpenAPI docs, and minimal boilerplate.

**Decision:** Use FastAPI for all API endpoints.

**Rationale:**
- Native async/await support — critical for I/O-bound LLM calls
- Automatic OpenAPI/Swagger generation — no extra documentation work
- Built-in data validation with Pydantic — catches errors at the boundary
- Type hints throughout — works with mypy for static analysis
- Industry standard for Python APIs in 2024–2025

**Alternatives considered:**
- Flask: Rejected — no native async, more boilerplate for the same result
- Django: Rejected — overkill for microservices; adds ORM complexity we don't need
- Quart: Rejected — smaller ecosystem than FastAPI

---

## ADR 004: Why YAML for configuration?

**Status:** Accepted

**Context:** Projects need external configuration (prompts, team settings, routing rules) that should be version-controlled and human-editable.

**Decision:** Use YAML for all configuration files.

**Rationale:**
- Human-readable and writable — non-engineers can edit prompts
- Comments supported — critical for explaining config choices
- Hierarchical structure — maps well to nested config objects
- Standard for DevOps tooling (Kubernetes, Docker Compose, etc.)

**Alternatives considered:**
- JSON: Rejected — no comments, harder to read for complex configs
- TOML: Rejected — less familiar to most developers, flatter structure
- Python files: Rejected — mixes code and config, harder to validate
- Environment variables: Used for secrets only, not for complex config

---

## ADR 005: Docker & Docker Compose strategy

**Status:** Accepted

**Context:** Each project needs to be reproducible across environments (local, CI, staging, production).

**Decision:** Provide a `Dockerfile` (single service) and `docker-compose.yml` (full stack) for every project.

**Rationale:**
- Dockerfile: For deployment to any container platform (AWS ECS, GCP Cloud Run, Fly.io, Railway)
- docker-compose.yml: For local development — one command to spin up the full stack
- Multi-stage builds: Keep production images small (<200MB)
- Non-root user: Security best practice for production containers

**Image strategy:**
- Base: `python:3.11-slim` — good balance of size and compatibility
- Build stage: Install build dependencies, compile wheels
- Runtime stage: Copy only necessary artifacts, run as non-root user

---

## ADR 006: Testing strategy

**Status:** Accepted

**Context:** LLM-powered applications are hard to test because outputs are non-deterministic and API calls cost money.

**Decision:** Three-tier testing approach.

**Tier 1 — Unit tests (pytest):**
- Mock all LLM API calls using `unittest.mock`
- Test business logic, data transformation, error handling
- Run on every PR via GitHub Actions (free, fast)
- Target: >80% code coverage

**Tier 2 — Integration tests (pytest):**
- Run against real APIs with small test datasets
- Marked with `@pytest.mark.slow` — skipped in CI, run before releases
- Test end-to-end pipelines with real data
- Cost: <$0.10 per run

**Tier 3 — Evaluation benchmarks:**
- Golden dataset evaluation — the ground truth for the system
- Run weekly or on-demand
- Generate comparison reports vs baselines
- Cost: varies by project, typically $0.50–$2.00

**Mocking strategy:**
- Never call real APIs in CI
- Use `MagicMock` and `AsyncMock` for synchronous and async calls
- Create realistic mock responses that exercise edge cases (empty output, error, malformed JSON)

---

## ADR 007: Why this project structure?

**Status:** Accepted

**Context:** Consistent structure across 15 projects makes them easier to maintain and present as a portfolio.

**Standard structure:**
```
project-name/
├── src/                    # Source code
├── tests/                  # Test suite
├── docs/                   # Additional documentation (optional)
├── prompts/                # Versioned prompts (if applicable)
├── config/                 # YAML configuration
├── data/                   # Training/evaluation data
├── sample_docs/            # Sample inputs for demos
├── .github/workflows/      # CI/CD
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml          # Modern Python packaging
├── requirements.txt        # Runtime dependencies
├── .env.example            # Environment template
├── README.md               # Project overview
├── ARCHITECTURE.md         # Design decisions
├── CONTRIBUTING.md         # How to contribute
├── CHANGELOG.md            # Version history
├── LICENSE                 # MIT
└── Makefile                # Standard commands
```

**Benefits:**
- Familiar to any Python developer
- Works with standard tools (pytest, mypy, ruff, pip)
- Clear separation of concerns
- Easy to containerize (Dockerfile at root, src/ copied in)

---

## ADR 008: Logging & observability

**Status:** Accepted

**Context:** Production systems need visibility into what's happening. The default Python `logging` module is sufficient but lacks structure.

**Decision:** Use `structlog` for structured logging in all projects.

**Rationale:**
- JSON output — easy to parse with log aggregators (ELK, Datadog, CloudWatch)
- Context binding — attach request IDs, user IDs, trace IDs to every log line
- Type safety — works with mypy
- Performance — zero-cost when logging is disabled

**Default configuration:**
- Development: colored console output with human-readable format
- Production: JSON output to stdout (12-factor app style)
- Every log line includes: timestamp, level, logger name, request_id (if available)
