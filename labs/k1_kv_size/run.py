"""K1: how big is the KV cache, really? Check the arithmetic against what llama.cpp allocates.

For every token in its context window, a model keeps a key vector and a value vector at every layer. That's the KV
cache. Its size follows from the model's shape:

  bytes = 2 (K and V) × layers × KV heads × head size × bytes per value × tokens

For each context length and cache precision below, the lab starts llama-server, reads the KV cache size from the
server's own log, and compares it with that arithmetic.

Why it matters: the KV cache decides how many users and how much context fit in GPU memory, and what it costs to
store or move a cache. If the arithmetic matches, you can predict it for any model before you buy hardware.

Usage: python3 labs/k1_kv_size/run.py [ollama_tag_or_gguf_path]    (default qwen3:8b)
Then:  python3 labs/k1_kv_size/compare.py   (or `make k1-compare`) checks your run against the reference run.

It uses port 8090, the port in the lab's hand steps (K2 and K3 use 8091), so stop the server in terminal 2 first.
"""

import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common.llama import LAB, refresh_latest, BYTES_PER_VALUE, RESULTS, Server, kv_report, model_meta, resolve_model, model_label, save, slug  # noqa: E402

TAG = sys.argv[1] if len(sys.argv) > 1 else "qwen3:8b"
CONTEXTS = [4096, 16384, 32768]  # context window sizes, in tokens
TYPES = ["f16", "q8_0", "q4_0"]  # cache precision: 16-bit floats, then two of ggml's quantized formats
TOLERANCE = 0.01  # "match" means llama.cpp's figure is within 1% of the arithmetic
PORT = 8090  # the port the README's server commands use


def main():
    try:  # a server left running from the hand steps would answer this run's health checks
        socket.create_connection(("127.0.0.1", PORT), timeout=1).close()
        sys.exit(f"Port {PORT} is in use. If it's the llama-server from the steps, press Ctrl-C in terminal 2, "
                 "then run make k1 again.")
    except OSError:
        pass  # nothing is listening: the port is free
    model = resolve_model(TAG)
    print(f"K1: KV cache size against the arithmetic, model {TAG}")
    print(f"{len(CONTEXTS) * len(TYPES)} runs. Each starts llama-server and reads the cache size from its log.\n")
    rows, meta = [], None
    for ctx in CONTEXTS:
        for t in TYPES:
            # Start the server with this window and cache type, then stop it: the KV cache is reserved, and its
            # size logged, at startup. No prompt is sent.
            with Server(model, ctx, t, t, port=PORT, log=RESULTS / "k1-server.log") as srv:
                log = srv.text()
            if meta is None:
                meta = model_meta(log)  # the model's shape, as llama.cpp printed it while loading
                values_per_token = 2 * meta["n_layer"] * meta["n_head_kv"] * meta["head_dim"]
                print(f"Model shape from llama.cpp's log: {meta['n_layer']} layers, {meta['n_head_kv']} KV heads, "
                      f"head size {meta['head_dim']}.")
                print(f"So every token stores 2 × {meta['n_layer']} × {meta['n_head_kv']} × {meta['head_dim']} = "
                      f"{values_per_token:,} values.\n")
                print(f"{'context':>8}  {'cache':<5} {'llama.cpp allocated':>20} {'arithmetic':>13} {'per token':>11}")
            kv = kv_report(log)  # what llama.cpp says it allocated
            expected_mib = values_per_token * BYTES_PER_VALUE[t] * kv["cells"] / 2**20
            rows.append({"ctx": ctx, "type": t, **kv, "expected_mib": round(expected_mib, 2),
                         "kib_per_token": round(kv["total_mib"] * 1024 / kv["cells"], 2),
                         "match": abs(kv["total_mib"] - expected_mib) < TOLERANCE * expected_mib})
            print(f"{ctx:>8,}  {t:<5} {kv['total_mib']:>16,.2f} MiB {expected_mib:>9,.2f} MiB "
                  f"{rows[-1]['kib_per_token']:>7} KiB   {'match' if rows[-1]['match'] else 'DIFFERENT'}")

    out = save(f"k1-kv-size-{slug(TAG)}", {"model": model_label(TAG), "gguf": model.name, "meta": meta, "rows": rows})
    md = ["| Context | Cache type | llama.cpp allocated (MiB) | Arithmetic (MiB) | KiB per token |",
          "|---|---|---|---|---|"]
    md += [f"| {r['ctx']:,} | {r['type']} | {r['total_mib']:,.2f} | {r['expected_mib']:,.2f} | {r['kib_per_token']} |"
           for r in rows]
    out.with_suffix(".md").write_text(
        f"# K1: KV cache size, {TAG}\n\nModel as llama.cpp loaded it: {meta['n_layer']} layers, {meta['n_head_kv']} KV "
        f"heads, head size {meta['head_dim']}. Arithmetic: 2 × layers × KV heads × head size × bytes per value × "
        f"tokens.\n\n" + "\n".join(md) + "\n")
    latest = refresh_latest()
    print(f"\nResults: {out.relative_to(LAB)} (and .md)")
    print(f"Updated: {latest.relative_to(LAB)}")
    print("Next: `make k1-compare` checks your run against the reference run.")


if __name__ == "__main__":
    main()
