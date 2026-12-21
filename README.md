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
  `brew install llama.cpp`. On Linux, download the build for your CPU from llama.cpp's
  [releases](https://github.com/ggml-org/llama.cpp/releases) (`...-bin-ubuntu-x64.tar.gz` or
  `...-bin-ubuntu-arm64.tar.gz`), unpack it, and put that folder on your PATH. A fresh Ubuntu also needs
  `sudo apt install libgomp1`, or `llama-server` won't start.
- git, curl, jq and perl, for the steps you type. Recent macOS includes all four (checked on macOS 26:
  `/usr/bin/jq`); if yours lacks jq, `brew install jq`. On Ubuntu, `sudo apt install jq curl`.
- A lab with a README in its folder is done by hand from it, for example K1 from `labs/k1_kv_size/README.md`. The
  `make` targets below are each README's last step, the batch run, after you've done each case yourself.
- A model in GGUF format. Either pass an [Ollama](https://ollama.com) tag such as `qwen3:8b` (the labs reuse the
  file Ollama already downloaded) or pass the path to any `.gguf` file.

**No GPU, or 8 GB of memory?** Use the small model, Qwen3-1.7B (1.8 GB, Apache-2.0). From this folder:

```bash
curl -L --create-dirs -o models/Qwen3-1.7B-Q8_0.gguf https://huggingface.co/Qwen/Qwen3-1.7B-GGUF/resolve/main/Qwen3-1.7B-Q8_0.gguf
```

```bash
shasum -a 256 models/Qwen3-1.7B-Q8_0.gguf
```

It should print `061b54daade076b5d3362dac252678d17da8c68f07560be70818cace6590cb1a`. Then pass it to any lab, for
example `make k1 MODEL=models/Qwen3-1.7B-Q8_0.gguf`. Checked on a Linux VM with 4 CPU cores, 8 GB of memory and no
GPU: K1 and K2 reproduce (their `-compare` targets say so), K1 in 18 s, K2 in about 2 minutes and K3 in about 6.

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

The code here is free and open, and so are the steps. A lab with a README in its folder is a hands-on lab: the
README walks you through it command by command, and each part ends with questions to think through. Paid
subscribers of [The Context Fabric](https://thecontextfabric.substack.com) get the full walk-throughs: the same
steps with their outputs and what they mean, the answers to those questions, a tour of the code, and how to run it
in production.

## License

Apache License 2.0. See `LICENSE`. Issues and pull requests are welcome.
