# Production Readiness Checklist

This document tracks what is required to deploy this project to production.

## Deployment Checklist

### Infrastructure
- [ ] Docker image builds and runs (`docker build -t name . && docker run name`)
- [ ] Docker image size < 200MB (use multi-stage builds)
- [ ] docker-compose.yml works for local development
- [ ] Environment variables documented in `.env.example`
- [ ] Secrets are not committed to git (verified with `git log -p --all | grep -i password`)
- [ ] Health check endpoint exists (`/health` or `/healthz`)
- [ ] Graceful shutdown on SIGTERM (if using FastAPI/uvicorn)

### Monitoring & Observability
- [ ] Structured logging (JSON format in production)
- [ ] Request ID propagation across all async calls
- [ ] Basic metrics endpoint (`/metrics` with Prometheus format)
- [ ] Error tracking (Sentry or similar) — at least error logging
- [ ] Performance: p50, p95, p99 latency measured and documented
- [ ] Throughput: requests/sec at peak load documented
- [ ] Cost tracking: per-request cost logged (for LLM projects)

### Security
- [ ] API keys are validated (not just checked for existence)
- [ ] Rate limiting implemented and tested
- [ ] Input validation on all endpoints (Pydantic models)
- [ ] No SQL injection vulnerabilities (parameterized queries)
- [ ] No shell injection (no `os.system` or `subprocess` with user input)
- [ ] Sensitive data (PII) is redacted from logs
- [ ] CORS configured correctly (not `allow_origins=["*"]` in production)
- [ ] HTTPS only in production (redirect HTTP to HTTPS)

### Reliability
- [ ] Circuit breaker for external API calls (LLM providers)
- [ ] Retry logic with exponential backoff and jitter
- [ ] Timeout on all external API calls (< 30 seconds)
- [ ] Graceful degradation when LLM provider is down
- [ ] Database connection pooling (if using PostgreSQL)
- [ ] Backup strategy for SQLite databases (if applicable)
- [ ] Zero-downtime deployment strategy (blue/green or rolling)

### Testing
- [ ] Unit tests > 80% coverage
- [ ] Integration tests for external API calls (mocked)
- [ ] Load test performed (locust or k6)
- [ ] Chaos test: what happens when OpenAI is down?
- [ ] End-to-end test of the full user flow

### Documentation
- [ ] README has setup instructions that work on a fresh machine
- [ ] API documentation available (OpenAPI/Swagger or Redoc)
- [ ] Environment variables documented with examples
- [ ] Deployment instructions for at least one platform (AWS/GCP/Fly.io/Railway)
- [ ] Runbook for common incidents (e.g., "What to do if eval pipeline fails")
- [ ] On-call escalation path (even if solo — future you will thank you)

## Runbook: Common Incidents

### Incident 1: LLM API rate limit exceeded

**Symptoms:** 429 errors from OpenAI/Anthropic, fallback to secondary provider.

**Impact:** Increased latency, higher cost (fallback provider), potential user-facing errors.

**Response:**
1. Check `/metrics` for request rate vs configured RPM
2. Verify circuit breaker status (should be open if sustained failures)
3. If using gateway: check per-team usage, identify the heavy consumer
4. Mitigate: increase rate limit buffer, add request queue, or temporarily reduce model
5. Post-incident: analyze whether rate limit was legitimate traffic or a bug

### Incident 2: Evaluation pipeline failing in CI

**Symptoms:** GitHub Actions eval workflow fails, PR is blocked.

**Response:**
1. Check Actions logs for the specific failure
2. If API key issue: verify `OPENAI_API_KEY` secret is set and valid
3. If eval failure: download the HTML report artifact, check which cases failed
4. If regression is real: fix the prompt/code and re-run
5. If false positive: adjust the threshold or add the case to exceptions

### Incident 3: Database corruption (SQLite)

**Symptoms:** SQLite errors, missing data, corrupted results.

**Response:**
1. Stop the application immediately (prevent further writes)
2. Back up the corrupted file: `cp db.sqlite db.sqlite.corrupted.$(date +%s)`
3. Try SQLite recovery: `sqlite3 db.sqlite ".recover" | sqlite3 db.sqlite.recovered`
4. If recovery fails: restore from last backup
5. Prevention: implement WAL mode, regular backups, or migrate to PostgreSQL

## Cost Estimates

| Component | Cost | Notes |
|-----------|------|-------|
| LLM API calls | $0.01–$2.00/day | Depends on traffic volume |
| Hosting (Fly.io) | $5–$20/month | 1–2 shared CPUs, 512MB–1GB RAM |
| Hosting (AWS ECS) | $15–$50/month | Fargate, includes ALB costs |
| Monitoring (Sentry) | $0–$26/month | Free tier covers most hobby projects |
| Logging (CloudWatch) | $0–$5/month | Minimal for small projects |
| **Total** | **$20–$100/month** | For a small production deployment |

## Deployment Targets

### Option A: Fly.io (Recommended for hobby/side projects)
- `fly deploy` — one command
- Persistent volumes for SQLite databases
- Built-in HTTPS, auto-scaling, metrics
- Free tier: 3 shared CPUs, 3GB RAM

### Option B: Railway
- GitHub integration — push to deploy
- Automatic HTTPS, environment variables
- Generous free tier
- Less control than Fly.io but zero config

### Option C: AWS ECS Fargate
- Full control, production-grade
- Requires Terraform or CloudFormation
- More expensive but scales to enterprise
- Use if you need VPC, IAM, multi-region

### Option D: GCP Cloud Run
- Serverless containers — pay per request
- Automatic scaling to zero
- Good for variable traffic patterns
- Requires GCP project setup

## Scaling Roadmap

### Phase 1: Single instance (current)
- One container, SQLite on local disk
- Handles 10–100 requests/min
- Manual deployments

### Phase 2: Horizontally scaled
- PostgreSQL on RDS/Cloud SQL
- Redis for caching and rate limiting
- 2–3 container instances behind a load balancer
- Handles 1,000+ requests/min
- CI/CD pipeline for automated deployments

### Phase 3: Multi-region
- Deploy to 2+ regions for latency and redundancy
- Global load balancer with health checks
- PostgreSQL read replicas in each region
- Handles 10,000+ requests/min
- Full observability stack (Datadog, Grafana, PagerDuty)
