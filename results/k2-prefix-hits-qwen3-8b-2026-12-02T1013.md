# K2: prefix-cache hits, qwen3:8b, 8,000-token shared context

| Case | Tokens from cache | Tokens recomputed | Prompt time (ms) |
|---|---|---|---|
| 1 cold | 0 | 8,011 | 11,476.6 |
| 2 identical repeat | 8,010 | 1 | 17.7 |
| 3 new question at the end | 8,002 | 6 | 32.5 |
| 4 one word changed at the start | 0 | 8,013 | 12,148.8 |
| 5 one word changed in the middle | 3,984 | 4,028 | 6,931.0 |
