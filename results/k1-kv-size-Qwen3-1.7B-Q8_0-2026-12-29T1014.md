# K1: KV cache size, model.gguf

Model as llama.cpp loaded it: 28 layers, 8 KV heads, head size 128. Arithmetic: 2 × layers × KV heads × head size × bytes per value × tokens.

| Context | Cache type | llama.cpp allocated (MiB) | Arithmetic (MiB) | KiB per token |
|---|---|---|---|---|
| 4,096 | f16 | 448.00 | 448.00 | 112.0 |
| 4,096 | q8_0 | 238.00 | 238.00 | 59.5 |
| 4,096 | q4_0 | 126.00 | 126.00 | 31.5 |
| 16,384 | f16 | 1,792.00 | 1,792.00 | 112.0 |
| 16,384 | q8_0 | 952.00 | 952.00 | 59.5 |
| 16,384 | q4_0 | 504.00 | 504.00 | 31.5 |
| 32,768 | f16 | 3,584.00 | 3,584.00 | 112.0 |
| 32,768 | q8_0 | 1,904.00 | 1,904.00 | 59.5 |
| 32,768 | q4_0 | 1,008.00 | 1,008.00 | 31.5 |
