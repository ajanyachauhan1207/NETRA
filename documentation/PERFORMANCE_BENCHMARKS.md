# Module 9: Performance & Quality Benchmarking Plan

## Benchmark Categories (`evals/benchmark_autonomous.py`)
1. Simple tasks (`DIRECT`)
2. Multi-stage research (source & citation verification)
3. Complex coding (plan -> code -> test -> evaluate -> correct)
4. Data analysis (calculation & reproducibility verification)
5. Multi-agent DAG execution (`PARALLEL` + `HYBRID`)
6. Long-running checkpoint/resume workflows (pause/resume + failure recovery)

## Measured Metrics
- `p50`, `p95`, `p99` latency (ms)
- Time to first useful output (`ttf_useful_ms`)
- Model calls & token consumption
- Task completion rate & recovery success rate
- Output verification pass rate / quality score
- Estimated cost per successful task (USD)

## Baseline Comparison
All benchmarks compare directly against the existing NETRA baseline (`core/planner.py` / sequential execution) with zero fabricated external API numbers.
