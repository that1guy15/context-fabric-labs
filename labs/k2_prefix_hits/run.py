"""K2: when does a prefix-cache hit actually happen? One changed token early in a prompt throws the cache away.

Sends the same long shared context five ways and records, from llama.cpp's own timings, how many tokens came
from the cache (cache_n) and how many had to be recomputed (prompt_n):
  1 cold, 2 identical repeat, 3 different question at the end, 4 one word changed at the start,
  5 one word changed in the middle.

Why it matters: a prefix cache only helps when the start of the prompt is byte-for-byte the same, which is why
shared context files should change rarely and sit at the front, and why routers send requests to where the cache is.
Usage: python3 labs/k2_prefix_hits/run.py [ollama_tag_or_gguf_path] [prefix_tokens]
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common.llama import refresh_latest, RESULTS, Server, context_tokens, resolve_model, save  # noqa: E402

TAG = sys.argv[1] if len(sys.argv) > 1 else "qwen3:8b"
PREFIX_TOKENS = int(sys.argv[2]) if len(sys.argv) > 2 else 8000


def main():
    with Server(resolve_model(TAG), 32768, log=RESULTS / "k2-server.log") as srv:
        tokens = context_tokens(srv, PREFIX_TOKENS)  # the team's shared context file every request carries
        prefix = srv.post("/detokenize", {"tokens": tokens})["content"]
        words = prefix.split(" ")
        middle = " ".join(words[: len(words) // 2] + ["CHANGED"] + words[len(words) // 2 + 1:])
        qa, qb = "\n\nQuestion: who may apply changes to the payments account?", "\n\nQuestion: when are the change windows?"
        cases = [("1 cold", prefix + qa), ("2 identical repeat", prefix + qa),
                 ("3 new question at the end", prefix + qb), ("4 one word changed at the start", "Note: " + prefix + qa),
                 ("5 one word changed in the middle", middle + qa)]
        srv.post("/completion", {"prompt": "warm up", "n_predict": 1})  # compile GPU kernels before timing
        rows = []
        for name, prompt in cases:
            t = srv.post("/completion", {"prompt": prompt, "n_predict": 1, "cache_prompt": True})["timings"]
            rows.append({"case": name, "from_cache": t["cache_n"], "recomputed": t["prompt_n"],
                         "prompt_ms": round(t["prompt_ms"], 1)})
            print(f"{name:<34} from cache {t['cache_n']:>6} | recomputed {t['prompt_n']:>6} | {t['prompt_ms']:>9.1f} ms")
    out = save(f"k2-prefix-hits-{TAG.replace(':', '-')}", {"model": TAG, "prefix_tokens": len(tokens), "rows": rows})
    md = ["| Case | Tokens from cache | Tokens recomputed | Prompt time (ms) |", "|---|---|---|---|"]
    md += [f"| {r['case']} | {r['from_cache']:,} | {r['recomputed']:,} | {r['prompt_ms']:,.1f} |" for r in rows]
    out.with_suffix(".md").write_text(f"# K2: prefix-cache hits, {TAG}, {len(tokens):,}-token shared context\n\n"
                                      + "\n".join(md) + "\n")
    print(f"\nSaved {out} and {out.with_suffix('.md')}; updated {refresh_latest()}")


if __name__ == "__main__":
    main()
