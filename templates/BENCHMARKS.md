# Benchmarks

## Evaluation Methodology

All benchmarks were run on:
- **Hardware:** Apple M3 Pro (or equivalent cloud instance: AWS `m6i.large`)
- **Python:** 3.11
- **Date:** 2025-XX-XX  # UPDATE THIS

## Task: [Primary Task Description]

[Describe what you're measuring — e.g., "email classification accuracy", "retrieval precision", "cost per request", etc.]

## Results

### Baseline vs System

| Metric | Baseline (X) | This System | Improvement |
|--------|-------------|-------------|-------------|
| Accuracy | 78% | 84% | +6% |
| Latency (p50) | 800 ms | 120 ms | -85% |
| Latency (p95) | 1,500 ms | 300 ms | -80% |
| Cost / 1K requests | $0.50 | $0.05 | -90% |
| Throughput | 10 req/s | 50 req/s | +400% |

### Detailed Latency Breakdown

| Stage | p50 | p95 | p99 | Notes |
|-------|-----|-----|-----|-------|
| Preprocessing | 5 ms | 10 ms | 20 ms | Input validation, tokenization |
| [Core Logic] | 100 ms | 250 ms | 400 ms | Main algorithm / LLM call |
| Postprocessing | 10 ms | 20 ms | 40 ms | Formatting, validation |
| **Total** | **115 ms** | **280 ms** | **460 ms** | |

### Cost Analysis

| Component | Cost per Call | Calls per Day | Daily Cost |
|-----------|-------------|---------------|------------|
| [LLM Model] | $0.001 | 1,000 | $1.00 |
| [Embedding] | $0.0001 | 1,000 | $0.10 |
| [Storage] | $0.00 | — | $0.00 |
| **Total** | | | **$1.10/day** |

Monthly estimate at 1,000 calls/day: **~$33/month**

## Comparison with Alternatives

| Approach | Accuracy | Latency | Cost | Maintenance |
|----------|----------|---------|------|-------------|
| [Alternative A] | 75% | 600 ms | $0.40/1K | Low |
| [Alternative B] | 82% | 400 ms | $0.20/1K | Medium |
| **This System** | **84%** | **120 ms** | **$0.05/1K** | **Medium** |

## Load Test Results

Tool: `locust` (or `k6`)

| Concurrent Users | RPS | p50 Latency | p95 Latency | Error Rate |
|------------------|-----|-------------|-------------|------------|
| 10 | 25 | 120 ms | 280 ms | 0% |
| 50 | 100 | 150 ms | 400 ms | 0% |
| 100 | 180 | 200 ms | 600 ms | 0.1% |
| 200 | 250 | 350 ms | 1,200 ms | 2% |

**Capacity:** System handles ~100 RPS sustainably before latency degrades.

## Reproducing Results

```bash
# Install dependencies
pip install -e ".[dev]"

# Run evaluation
python src/eval_runner.py

# Run load test
locust -f load_tests/locustfile.py --host http://localhost:8000

# Run benchmark script
python benchmarks/run_benchmarks.py
```

## Notes

- Benchmarks use synthetic data. Results on real data may vary.
- LLM outputs are non-deterministic. Reported values are averages of 3 runs.
- Cost estimates assume OpenAI API pricing as of [date]. Actual costs may vary.
