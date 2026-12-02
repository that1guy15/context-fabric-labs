"""K3: store or recompute? The net4ai "Internet for the KV Cache" trade-off, measured on your desk.

For each model and prompt length: time the prompt from scratch (recompute), save that KV cache to a file (its real
size in bytes), restore it, and confirm the next request is served from the restored cache. Then compute the link
speed at which moving those bytes beats recomputing them: bytes x 8 / recompute seconds. Above that speed, fetch;
below it, recompute.

The crossover is computed from measured bytes and measured recompute time on this Mac. A GPU server recomputes much
faster, which raises the crossover: re-run the same script there before quoting datacenter numbers.

Why it matters: a saved cache is only worth fetching over the network if the link moves it faster than the GPU can
recompute it. That crossover is what a storage or network fabric for KV caches has to beat.
Usage: python3 labs/k3_store_vs_recompute/run.py [ollama_tag_or_gguf_path ...]   (default qwen3:8b qwen3:32b)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common.llama import refresh_latest, RESULTS, Server, context_tokens, resolve_model, save  # noqa: E402

TAGS = sys.argv[1:] or ["qwen3:8b", "qwen3:32b"]
LENGTHS = [2000, 8000, 24000]
SLOTS = RESULTS / "kvslots"


def main():
    SLOTS.mkdir(parents=True, exist_ok=True)
    rows = []
    for tag in TAGS:
        with Server(resolve_model(tag), 32768, extra=["--slot-save-path", str(SLOTS)],
                    log=RESULTS / "k3-server.log") as srv:
            all_tokens = context_tokens(srv, max(LENGTHS))
            srv.post("/completion", {"prompt": "warm up", "n_predict": 1})
            for n in LENGTHS:
                prompt = srv.post("/detokenize", {"tokens": all_tokens[:n]})["content"]
                srv.post("/slots/0?action=erase", {})
                cold = srv.post("/completion", {"prompt": prompt, "n_predict": 1, "cache_prompt": True})["timings"]
                name = f"k3-{tag.replace(':', '-')}-{n}.bin"
                saved = srv.post("/slots/0?action=save", {"filename": name})
                srv.post("/slots/0?action=erase", {})
                restored = srv.post("/slots/0?action=restore", {"filename": name})
                warm = srv.post("/completion", {"prompt": prompt, "n_predict": 1, "cache_prompt": True})["timings"]
                (SLOTS / name).unlink(missing_ok=True)
                recompute_s = cold["prompt_ms"] / 1000
                row = {"model": tag, "tokens": cold["prompt_n"], "recompute_ms": round(cold["prompt_ms"], 1),
                       "kv_bytes": saved["n_written"], "kib_per_token": round(saved["n_written"] / cold["prompt_n"] / 1024, 1),
                       "save_ms": round(saved["timings"]["save_ms"], 1),
                       "restore_ms": round(restored["timings"]["restore_ms"], 1),
                       "after_restore_from_cache": warm["cache_n"], "after_restore_recomputed": warm["prompt_n"],
                       "crossover_gbit_s": round(saved["n_written"] * 8 / recompute_s / 1e9, 2)}
                rows.append(row)
                print(f"{tag:<10} {row['tokens']:>6} tokens | recompute {row['recompute_ms']:>9.1f} ms | KV "
                      f"{row['kv_bytes'] / 2**20:>8.1f} MiB | restore {row['restore_ms']:>7.1f} ms | after restore: "
                      f"{row['after_restore_from_cache']} cached, {row['after_restore_recomputed']} recomputed | "
                      f"fetch beats recompute above {row['crossover_gbit_s']} Gbit/s")
    out = save("k3-store-vs-recompute", {"models": TAGS, "rows": rows})
    md = ["| Model | Tokens | Recompute (ms) | KV size (MiB) | KiB per token | Restore from local file (ms) | "
          "Fetch beats recompute above (Gbit/s, computed) |", "|---|---|---|---|---|---|---|"]
    md += [f"| {r['model']} | {r['tokens']:,} | {r['recompute_ms']:,.1f} | {r['kv_bytes'] / 2**20:,.1f} | "
           f"{r['kib_per_token']} | {r['restore_ms']:,.1f} | {r['crossover_gbit_s']} |" for r in rows]
    out.with_suffix(".md").write_text(
        "# K3: store vs recompute, measured on this Mac\n\nCrossover = KV bytes × 8 ÷ recompute seconds: the link "
        "speed above which fetching the saved cache beats recomputing it (ignores protocol overhead and contention). "
        "A datacenter GPU recomputes faster, which raises the crossover.\n\n" + "\n".join(md) + "\n")
    print(f"\nSaved {out} and {out.with_suffix('.md')}; updated {refresh_latest()}")


if __name__ == "__main__":
    main()
