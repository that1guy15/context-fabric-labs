"""Check your K1 run against the reference run that ships in results/.

The reference is the labs' small model, Qwen3-1.7B, on an Apple M4 Max, 29 Dec 2026. If you ran qwen3:8b, it's the
27 Nov 2026 run of that model instead.

K1 measures sizes, not times, so nothing here depends on your hardware. With either of those models every number should
be identical to the reference. On any model, llama.cpp's allocation should match the arithmetic in every row.

Usage: python3 labs/k1_kv_size/compare.py [your_results.json]   (default: your newest K1 run)
"""

import json
import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common.llama import LAB, RESULTS, BYTES_PER_VALUE  # noqa: E402

def say(text: str, first: str = "", rest: str = "   ") -> None:
    """Print a sentence wrapped to 78 columns, with `rest` indenting the lines after the first."""
    print(textwrap.fill(text, 78, initial_indent=first, subsequent_indent=rest))


# The runs that ship with the repo, by model. Yours is compared with the one for the same model, or with the first.
REFERENCES = {"Qwen3-1.7B-Q8_0.gguf": RESULTS / "k1-kv-size-Qwen3-1.7B-Q8_0-2026-12-29T1014.json",
              "qwen3:8b": RESULTS / "k1-kv-size-qwen3-8b-2026-11-27T0951.json"}


def pattern_checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """What K1 shows, checked on one run. These hold on any model."""
    per_type = {}
    for r in rows:
        per_type.setdefault(r["type"], set()).add(r["kib_per_token"])
    f16 = {r["ctx"]: r["kib_per_token"] for r in rows if r["type"] == "f16"}  # the baseline at each context
    ratios_ok = bool(f16) and all(
        abs(r["kib_per_token"] / f16[r["ctx"]] - BYTES_PER_VALUE[r["type"]] / BYTES_PER_VALUE["f16"]) < 0.001
        for r in rows if r["ctx"] in f16)
    return [
        ("llama.cpp's allocation matched the arithmetic in every row", all(r["match"] for r in rows)),
        ("The size per token is the same at every context length, so the cache grows in a straight line",
         all(len(v) == 1 for v in per_type.values())),
        ("q8_0 and q4_0 shrink it by their bytes per value (34/64 and 18/64 of f16)", ratios_ok),
    ]


def main():
    yours = [p for p in RESULTS.glob("k1-kv-size-*.json") if p not in REFERENCES.values()]
    mine = Path(sys.argv[1]) if len(sys.argv) > 1 else max(yours, key=lambda p: p.stat().st_mtime, default=None)
    if mine is None:
        sys.exit("There's no K1 run of your own in results/ yet. Run `make k1` first.")
    run = json.loads(mine.read_text())
    reference = REFERENCES.get(run["model"], next(iter(REFERENCES.values())))
    ref = json.loads(reference.read_text())
    print("Comparing two runs in results/:")
    print(f"  reference  {reference.name}  ({ref['model']}, M4 Max)")
    print(f"  yours      {mine.name if mine.parent == RESULTS else mine}  ({run['model']})\n")

    shape = ("n_layer", "n_head_kv", "head_dim")
    same_model = all(ref["meta"][k] == run["meta"][k] for k in shape)
    say("1. Model shape, from llama.cpp's log" + (". Same as the reference." if same_model else
        ". Different from the reference, so the sizes in part 2 won't match. Check part 3 instead."))
    for k, label in zip(shape, ("layers", "KV heads", "head size")):
        print(f"   {label:<10}reference {ref['meta'][k]:>4}   yours {run['meta'][k]:>4}")

    print()
    say("2. Cache size llama.cpp allocated, in MiB" + (". Same model, so these should be identical." if same_model
        else ""))
    print(f"   {'Context':>8}  {'Cache':<6}{'reference':>11}{'yours':>11}{'KiB/token':>11}")
    differ = 0
    for a, b in zip(ref["rows"], run["rows"]):
        same = a["total_mib"] == b["total_mib"]
        differ += not same
        print(f"   {b['ctx']:>8,}  {b['type']:<6}{a['total_mib']:>11,.2f}{b['total_mib']:>11,.2f}"
              f"{b['kib_per_token']:>11}   {'same' if same else 'DIFF'}")

    print("\n3. The pattern, checked on your run:")
    checks = pattern_checks(run["rows"])
    for text, ok in checks:
        say(f"{'yes' if ok else 'NO '}  {text}", first="   ", rest="        ")

    print()
    if all(ok for _, ok in checks) and (differ == 0 or not same_model):
        print("Your run reproduces K1." + (" Every size matches the reference." if same_model else ""))
    else:
        say("Something differs from what K1 expects. Look at results/k1-server.log for the llama_kv_cache line.")


if __name__ == "__main__":
    main()
