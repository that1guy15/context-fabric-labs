# K3: store vs recompute, measured on this Mac

Crossover = KV bytes × 8 ÷ recompute seconds: the link speed above which fetching the saved cache beats recomputing it (ignores protocol overhead and contention). A datacenter GPU recomputes faster, which raises the crossover.

| Model | Tokens | Recompute (ms) | KV size (MiB) | KiB per token | Restore from local file (ms) | Fetch beats recompute above (Gbit/s, computed) |
|---|---|---|---|---|---|---|
| qwen3:8b | 2,000 | 2,969.6 | 281.3 | 144.0 | 17.8 | 0.79 |
| qwen3:8b | 8,000 | 12,561.4 | 1,125.1 | 144.0 | 70.1 | 0.75 |
| qwen3:8b | 24,000 | 57,895.0 | 3,375.4 | 144.0 | 246.1 | 0.49 |
| qwen3:32b | 2,000 | 12,167.9 | 500.0 | 256.0 | 37.4 | 0.34 |
| qwen3:32b | 8,000 | 56,026.9 | 2,000.1 | 256.0 | 130.3 | 0.3 |
| qwen3:32b | 24,000 | 232,739.1 | 6,000.4 | 256.0 | 433.0 | 0.22 |
