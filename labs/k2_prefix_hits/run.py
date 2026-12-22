"""K2: when does a prefix-cache hit actually happen, and what does one word cost?

The lab sends one long shared context (data/team-context.md, repeated to 8,000 tokens) to a local model five ways.
For each request, llama.cpp reports three numbers, and the lab records them:
  cache_n    prompt tokens it reused from its cache        ("from cache")
  prompt_n   prompt tokens it had to compute again         ("recomputed")
  prompt_ms  its own timer for reading the prompt          ("prompt time")

The five cases differ only in the prompt text:
  1 cold                            the context plus a question; nothing is cached yet
  2 identical repeat                exactly the same prompt again
  3 new question at the end         same context, different question
  4 one word added at the start     "Note: " in front of the same context
  5 one word changed in the middle  the word halfway through replaced with CHANGED

Why it matters: a prefix cache reuses work only while the prompt matches from the very first token. That is why
shared context should sit at the front of a prompt and change rarely, and why routers send a request to the
server that already holds its prefix.

Usage: python3 labs/k2_prefix_hits/run.py [ollama_tag_or_gguf_path] [prefix_tokens]
Then:  python3 labs/k2_prefix_hits/compare.py   (or `make k2-compare`) checks your run against the reference run.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common.llama import CONTEXT, LAB, refresh_latest, RESULTS, Server, context_tokens, resolve_model, model_label, save, slug  # noqa: E402

TAG = sys.argv[1] if len(sys.argv) > 1 else "qwen3:8b"
PREFIX_TOKENS = int(sys.argv[2]) if len(sys.argv) > 2 else 8000
WINDOW = 32768  # the server's context window; the shared context plus a question has to fit in it
PORT = 8092  # not 8091: the README's hand steps leave their own llama-server on 8091 in a second terminal
QUESTION_A = "\n\nQuestion: who may apply changes to the payments account?"
QUESTION_B = "\n\nQuestion: when are the change windows?"


def build_cases(prefix: str) -> list[tuple[str, str, str]]:
    """(name, what it sends, prompt) for each case."""
    words = prefix.split(" ")
    half = len(words) // 2
    middle = " ".join(words[:half] + ["CHANGED"] + words[half + 1:])  # the same context, one word swapped halfway
    return [
        ("1 cold", "the context plus a question; nothing is cached yet", prefix + QUESTION_A),
        ("2 identical repeat", "exactly the same prompt again", prefix + QUESTION_A),
        ("3 new question at the end", "same context, a different question", prefix + QUESTION_B),
        ("4 one word added at the start", '"Note: " in front of the same context', "Note: " + prefix + QUESTION_A),
        ("5 one word changed in the middle", "the middle word replaced with CHANGED", middle + QUESTION_A),
    ]


def main():
    print(f"K2: prefix-cache hits and misses, model {TAG}")
    print(f"Starting llama-server, {WINDOW:,}-token window. Loading the model can take a minute.")
    with Server(resolve_model(TAG), WINDOW, port=PORT, log=RESULTS / "k2-server.log") as srv:
        # The shared context every request carries: the team file, cut or repeated to exactly PREFIX_TOKENS tokens,
        # then turned back into text so each case can edit it as text.
        tokens = context_tokens(srv, PREFIX_TOKENS)
        prefix = srv.post("/detokenize", {"tokens": tokens})["content"]
        print(f"Shared context: {CONTEXT.relative_to(LAB)}, {len(tokens):,} tokens, sent with every request.")

        # One untimed request first, so one-off GPU setup doesn't land in case 1's time.
        srv.post("/completion", {"prompt": "warm up", "n_predict": 1})
        print("Sent one untimed warm-up request. Now the five cases:\n")

        rows = []
        for name, what, prompt in build_cases(prefix):
            # n_predict 1: generate a single token, so the time is almost all prompt reading (prefill).
            # cache_prompt: let llama.cpp reuse the cached start of the previous prompt, as far as it matches.
            t = srv.post("/completion", {"prompt": prompt, "n_predict": 1, "cache_prompt": True})["timings"]
            rows.append({"case": name, "from_cache": t["cache_n"], "recomputed": t["prompt_n"],
                         "prompt_ms": round(t["prompt_ms"], 1)})
            print(f"{name}: {what}")
            print(f"    from cache {t['cache_n']:>6,} | recomputed {t['prompt_n']:>6,} | {t['prompt_ms']:>10,.1f} ms")

    out = save(f"k2-prefix-hits-{slug(TAG)}", {"model": model_label(TAG), "prefix_tokens": len(tokens), "rows": rows})
    md = ["| Case | Tokens from cache | Tokens recomputed | Prompt time (ms) |", "|---|---|---|---|"]
    md += [f"| {r['case']} | {r['from_cache']:,} | {r['recomputed']:,} | {r['prompt_ms']:,.1f} |" for r in rows]
    out.with_suffix(".md").write_text(f"# K2: prefix-cache hits, {TAG}, {len(tokens):,}-token shared context\n\n"
                                      + "\n".join(md) + "\n")
    latest = refresh_latest()
    print(f"\nResults: {out.relative_to(LAB)} (and .md)")
    print(f"Updated: {latest.relative_to(LAB)}")
    print("Next: `make k2-compare` checks your run against the reference run.")


if __name__ == "__main__":
    main()
