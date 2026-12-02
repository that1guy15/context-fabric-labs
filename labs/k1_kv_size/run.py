"""K1: how big is the KV cache, really? Check the arithmetic against what llama.cpp allocates.

For each context length and cache precision, start llama-server, read the KV cache size it reports, and
compare it with 2 (K and V) x layers x KV heads x head size x bytes per value x tokens.

Why it matters: the KV cache is the model's working state, and its size per token decides how much fits in memory
and what it costs to store or move. It is derived from the model's shape, so you can predict it.
Usage: python3 labs/k1_kv_size/run.py [ollama_tag_or_gguf_path]    (default qwen3:8b)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common.llama import refresh_latest, BYTES_PER_VALUE, RESULTS, Server, kv_report, model_meta, resolve_model, save  # noqa: E402

TAG = sys.argv[1] if len(sys.argv) > 1 else "qwen3:8b"
CONTEXTS = [4096, 16384, 32768]
TYPES = ["f16", "q8_0", "q4_0"]


def main():
    model = resolve_model(TAG)
    rows, meta = [], None
    for ctx in CONTEXTS:
        for t in TYPES:
            with Server(model, ctx, t, t, log=RESULTS / "k1-server.log") as srv:
                log = srv.text()
            meta = meta or model_meta(log)
            kv = kv_report(log)
            values_per_token = 2 * meta["n_layer"] * meta["n_head_kv"] * meta["head_dim"]
            expected_mib = values_per_token * BYTES_PER_VALUE[t] * kv["cells"] / 2**20
            rows.append({"ctx": ctx, "type": t, **kv, "expected_mib": round(expected_mib, 2),
                         "kib_per_token": round(kv["total_mib"] * 1024 / kv["cells"], 2),
                         "match": abs(kv["total_mib"] - expected_mib) < 0.01 * expected_mib})
            print(f"ctx={ctx:>6} {t:>5}: llama.cpp {kv['total_mib']:>9.2f} MiB | arithmetic {expected_mib:>9.2f} MiB "
                  f"| {rows[-1]['kib_per_token']} KiB/token | {'match' if rows[-1]['match'] else 'DIFFERENT'}")
    out = save(f"k1-kv-size-{TAG.replace(':', '-')}", {"model": TAG, "gguf": model.name, "meta": meta, "rows": rows})
    md = ["| Context | Cache type | llama.cpp allocated (MiB) | Arithmetic (MiB) | KiB per token |",
          "|---|---|---|---|---|"]
    md += [f"| {r['ctx']:,} | {r['type']} | {r['total_mib']:,.2f} | {r['expected_mib']:,.2f} | {r['kib_per_token']} |"
           for r in rows]
    out.with_suffix(".md").write_text(
        f"# K1: KV cache size, {TAG}\n\nModel as llama.cpp loaded it: {meta['n_layer']} layers, {meta['n_head_kv']} KV "
        f"heads, head size {meta['head_dim']}. Arithmetic: 2 × layers × KV heads × head size × bytes per value × "
        f"tokens.\n\n" + "\n".join(md) + "\n")
    print(f"\nSaved {out} and {out.with_suffix('.md')}; updated {refresh_latest()}")


if __name__ == "__main__":
    main()
