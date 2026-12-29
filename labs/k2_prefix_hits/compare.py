"""Check your K2 run against the reference run that ships in results/.

The reference is the labs' small model, Qwen3-1.7B, on an Apple M4 Max, 29 Dec 2026. If you ran qwen3:8b, it's the
2 Dec 2026 run of that model instead.

- Token counts depend only on the model file, the shared context and llama.cpp, not on your hardware. With either of
  those models and the default 8,000-token context they should be identical to the reference.
- Prompt times depend on your hardware and on what else is running, so expect different numbers.
- The pattern should hold on any model: hits reuse almost everything and take milliseconds, a change at the start
  reuses nothing, and a change in the middle reuses only the part before it.

Usage: python3 labs/k2_prefix_hits/compare.py [your_results.json]   (default: your newest K2 run)
"""

import json
import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common.llama import LAB, RESULTS  # noqa: E402

def say(text: str, first: str = "", rest: str = "   ") -> None:
    """Print a sentence wrapped to 78 columns, with `rest` indenting the lines after the first."""
    print(textwrap.fill(text, 78, initial_indent=first, subsequent_indent=rest))


# The runs that ship with the repo, by model. Yours is compared with the one for the same model, or with the first.
REFERENCES = {"Qwen3-1.7B-Q8_0.gguf": RESULTS / "k2-prefix-hits-Qwen3-1.7B-Q8_0-2026-12-29T1014.json",
              "qwen3:8b": RESULTS / "k2-prefix-hits-qwen3-8b-2026-12-02T1013.json"}


def pattern_checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """What K2 shows, checked on one run. These hold on any model, so they work when the token counts can't match."""
    cold, repeat, new_question, start, middle = rows[:5]  # any cases you add after these five aren't checked
    total = cold["from_cache"] + cold["recomputed"]
    return [
        ("The identical repeat reused the whole prompt except the last token", repeat["recomputed"] <= 1),
        ("A new question at the end recomputed only the question", new_question["recomputed"] < 0.01 * total),
        ("A word added at the start reused nothing", start["from_cache"] == 0),
        # The changed word sits halfway through the context, so the reusable part is about the first half.
        ("A word changed in the middle reused about the first half, the part before the change",
         0.4 * total < middle["from_cache"] < 0.6 * total),
        ("Both hits were at least 10 times faster than the cold run",
         max(repeat["prompt_ms"], new_question["prompt_ms"]) * 10 < cold["prompt_ms"]),
    ]


def main():
    yours = [p for p in RESULTS.glob("k2-prefix-hits-*.json") if p not in REFERENCES.values()]
    mine = Path(sys.argv[1]) if len(sys.argv) > 1 else max(yours, key=lambda p: p.stat().st_mtime, default=None)
    if mine is None:
        sys.exit("There's no K2 run of your own in results/ yet. Run `make k2` first.")
    run = json.loads(mine.read_text())
    reference = REFERENCES.get(run["model"], next(iter(REFERENCES.values())))
    ref = json.loads(reference.read_text())
    print("Comparing two runs in results/:")
    print(f"  reference  {reference.name}  ({ref['model']}, M4 Max)")
    print(f"  yours      {mine.name if mine.parent == RESULTS else mine}  ({run['model']})\n")

    same_setup = (run["model"], run["prefix_tokens"]) == (ref["model"], ref["prefix_tokens"])
    if same_setup:
        say("1. Token counts. Same model and context as the reference, so these should be identical.")
    else:
        say(f"1. Token counts. Your run used {run['model']} with {run['prefix_tokens']:,} context tokens and the "
            f"reference used {ref['model']} with {ref['prefix_tokens']:,}, so these won't match. Check the "
            "pattern in part 3 instead.")
    print(f"   {'':<33}{'from cache':>17}{'recomputed':>18}")
    print(f"   {'Case':<33}{'ref':>9}{'yours':>8}{'ref':>10}{'yours':>8}")
    differ = 0
    for a, b in zip(ref["rows"], run["rows"]):
        same = (a["from_cache"], a["recomputed"]) == (b["from_cache"], b["recomputed"])
        differ += not same
        print(f"   {b['case']:<33}{a['from_cache']:>9,}{b['from_cache']:>8,}{a['recomputed']:>10,}"
              f"{b['recomputed']:>8,}  {'same' if same else 'DIFF'}")

    print()
    say("2. Prompt time in milliseconds. This depends on your hardware, so expect different numbers.")
    print(f"   {'Case':<33}{'ref':>10}{'yours':>10}")
    for a, b in zip(ref["rows"], run["rows"]):
        print(f"   {b['case']:<33}{a['prompt_ms']:>10,.1f}{b['prompt_ms']:>10,.1f}")

    print("\n3. The pattern, checked on your run:")
    checks = pattern_checks(run["rows"])
    for text, ok in checks:
        say(f"{'yes' if ok else 'NO '}  {text}", first="   ", rest="        ")

    print()
    if all(ok for _, ok in checks) and (differ == 0 or not same_setup):
        print("Your run reproduces K2." + (" Every token count matches the reference." if same_setup else ""))
    else:
        say("Something differs from what K2 expects. Check that no other program was using the GPU, then look at "
            "results/k2-server.log for warnings.")


if __name__ == "__main__":
    main()
