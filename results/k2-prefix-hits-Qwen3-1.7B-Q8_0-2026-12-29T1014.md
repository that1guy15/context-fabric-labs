# K2: prefix-cache hits, model.gguf, 8,000-token shared context

| Case | Tokens from cache | Tokens recomputed | Prompt time (ms) |
|---|---|---|---|
| 1 cold | 0 | 8,011 | 3,117.6 |
| 2 identical repeat | 8,010 | 1 | 9.2 |
| 3 new question at the end | 8,002 | 6 | 11.8 |
| 4 one word added at the start | 0 | 8,013 | 2,591.6 |
| 5 one word changed in the middle | 3,984 | 4,028 | 1,508.2 |
