# Security Policy

## Supported Versions

This is a portfolio project. Security updates are applied as quickly as possible, but there is no formal SLA.

## Reporting a Vulnerability

If you discover a security vulnerability, please open a GitHub issue with the label `security` or reach out directly via LinkedIn. Do not open a public issue for sensitive vulnerabilities.

## Threat Model

### Assets
- API keys (OpenAI, Anthropic, Slack)
- User data (if any project stores user inputs)
- SQLite databases (eval results, request logs, etc.)

### Threats
1. **API key exposure** — keys committed to git, logged to stdout, or exposed in error messages
2. **Prompt injection** — malicious user inputs that manipulate LLM behavior
3. **Data leakage** — eval datasets or request logs containing PII
4. **Denial of service** — excessive requests exhausting API quotas or rate limits
5. **Dependency vulnerabilities** — outdated packages with known CVEs

### Mitigations

| Threat | Mitigation | Status |
|--------|-----------|--------|
| API key exposure | `.env` in `.gitignore`; keys loaded from environment only | ✅ |
| Prompt injection | Input validation; no user input directly inserted into system prompts | ✅ |
| Data leakage | PII redaction in eval dataset generator; no persistent storage of raw user inputs | ✅ |
| DoS | Rate limiting; per-team budgets; circuit breakers | ✅ (Project 11) |
| Dependency vulns | Dependabot alerts; `pip-audit` in CI | ⚠️ (Add to CI) |

## Security Best Practices

### API Keys
- Never commit API keys to git. Use `.env.example` as a template only.
- Rotate keys every 90 days if in production.
- Use separate keys for development and production.
- Monitor API key usage for anomalies (unexpected cost spikes, unusual locations).

### Input Validation
- All user inputs are validated via Pydantic models before processing.
- Maximum input length limits are enforced (e.g., 10,000 characters for text inputs).
- No user input is directly interpolated into system prompts without sanitization.

### Logging
- API keys are never logged (redacted in all log output).
- User inputs may be logged for debugging — PII is redacted where applicable.
- Logs are structured JSON for auditability.

### Deployment
- Containers run as non-root user.
- No secrets in Docker images (use runtime environment variables).
- HTTPS only in production (no HTTP fallback).
- CORS is configured to allow only trusted origins.

## Dependency Scanning

Run `pip-audit` to check for known vulnerabilities:

```bash
pip install pip-audit
pip-audit --desc
```

Recommended: Add to CI pipeline:

```yaml
- name: Security audit
  run: |
    pip install pip-audit
    pip-audit --desc
```
