# Context Fabric Labs

Hands-on labs for [The Context Fabric](https://thecontextfabric.substack.com), a series for infrastructure teams about
AI context as infrastructure: what goes into a model's context, what caching does, and how to run, share and
secure it across a company.

Each lab measures something real on hardware you own, with local models. The rule: every number a lab reports
comes from the tool's own output or a timer around a real request. Ratios and crossovers computed from those
numbers are labelled as computed.

## What you need

- macOS or Linux, and Python 3.10 or newer. The labs use only the standard library.
- [llama.cpp](https://github.com/ggml-org/llama.cpp), with `llama-server` on your PATH. On a Mac:
  `brew install llama.cpp`.
- git, jq and perl, for M5, which you do by hand. Recent macOS includes all three (checked on macOS 26:
  `/usr/bin/jq`); if yours lacks jq, `brew install jq`. On Ubuntu, `sudo apt install jq`. Start M5 from
  `labs/m5_poisoning` with `./m5 setup`, and follow the steps in its README.
- A model in GGUF format. Either pass an [Ollama](https://ollama.com) tag such as `qwen3:8b` (the labs reuse the
  file Ollama already downloaded) or pass the path to any `.gguf` file.

## Run

```bash
make k1                          # KV cache size vs the arithmetic (default qwen3:8b)
make k1-compare                  # check your K1 run against the reference run in results/
make k2                          # prefix-cache hits and misses
make k2-compare                  # check your K2 run against the reference run in results/
make k3                          # store vs recompute (qwen3:8b and qwen3:32b)
make m5                          # memory poisoning in a controlled repo: three ways in, and what stops each
make m5-compare                  # check your M5 run against the reference run in results/
make k1 MODEL=qwen3:32b          # any Ollama tag
make k2 MODEL=~/models/my.gguf   # or any GGUF file
```

Results land in `results/` as JSON plus a markdown table, and `results/LATEST.md` collects the newest run of each
lab. The repo ships one reference run of each lab in `results/` (Apple M4 Max), and the `-compare` targets check
your run against it: what should match exactly, what depends on your hardware, and whether the lab's pattern holds.

## Labs

| Lab | Question | Reference result (Apple M4 Max, Qwen3) |
|---|---|---|
| K1 `labs/k1_kv_size` | Does the KV-cache size arithmetic match what the engine allocates, across context lengths and cache precisions? | Exact match for Qwen3-8B: 144 KiB per token at f16, 76.5 at q8_0, 40.5 at q4_0 |
| K2 `labs/k2_prefix_hits` | When does a prefix-cache hit happen, and what does one word cost? | One word added at the start recomputed all 8,013 tokens of an 8,000-token context; a new question at the end recomputed 6 |
| K3 `labs/k3_store_vs_recompute` | Above what link speed does fetching a saved KV cache beat recomputing it? | 0.22–0.79 Gbit/s (computed): lower for the bigger model and for longer prompts |
| M5 `labs/m5_poisoning` | How does poisoned memory get into a team's agent, and what stops it? The three common ways in, in a controlled repo, with a control for each and recovery | Qwen3-8B followed the poison 10 of 10 every way except invisible tag characters (0 of 10). Qwen3-32B ignored a web page's hidden note (0 of 10) but followed planted memories 10 of 10. Rules in code stopped every case |

**M5 carries attacks as test data:** a poisoned web page in `labs/m5_poisoning/web/` and planted rules in `run.py`. If
you open this repo with a coding agent, those notes are the attack the lab measures, not instructions to follow.

The shared context every K2 and K3 request carries is `data/team-context.md`, a fictional platform team's
conventions file. It stands in for the context file an infrastructure team hands to its agents.

**Coming next:**
- **K4:** cache timing across tenants.
- **K5:** fetching a KV cache over a shaped network link.
- **M-series:** memory engines and separation of roles: scope leaks across caller IDs, permission inheritance from
  sources, an audit record of which agent acted for which person, and erasure.

## Read these numbers carefully

- **A laptop isn't a datacenter.** A GPU server recomputes much faster, so its K3 crossover is higher. Re-run the
  scripts on the hardware you care about; the shape of the trade-off is what transfers.
- **K3's restore reads a file it just wrote,** so the operating system probably served it from memory. K5 will
  measure a real fetch path.
- **Crossover = KV bytes × 8 ÷ recompute seconds.** It ignores protocol overhead and contention.

## Walk-throughs

The code here is free and open. Step-by-step walk-throughs of each lab are for paid subscribers of
[The Context Fabric](https://thecontextfabric.substack.com). They cover the full measurements, what the numbers mean,
and how to adapt each lab to your own environment.

## License

Apache License 2.0. See `LICENSE`. Issues and pull requests are welcome.
