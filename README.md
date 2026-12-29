# Context Fabric Labs

Hands-on labs for [The Context Fabric](https://thecontextfabric.substack.com), a series for infrastructure teams about
AI context as infrastructure: what goes into a model's context, what caching does, and how to run, share and
secure it across a company.

Each lab measures something real on hardware you own, with local models. The rule: every number a lab reports
comes from the tool's own output or a timer around a real request. Ratios and crossovers computed from those
numbers are labelled as computed.

## Set up

You need a Mac or a 64-bit Linux machine (on Windows, use WSL2) with `git`, 8 GB of memory and 6 GB of free disk. You
don't need a GPU or an account. These two steps are the same for every lab, and you only do them once.

**1. Clone the repo:**

```bash
git clone https://github.com/that1guy15/context-fabric-labs ~/context-fabric-labs
```

If it says the folder already exists, you cloned it for an earlier lab. Run
`git -C ~/context-fabric-labs pull --autostash` instead: it gets the newest version and keeps your results.

**2. Run its setup:**

```bash
~/context-fabric-labs/setup.sh
```

It downloads the model server and a small model into that folder. The model is 1.8 GB, so this is the one long wait. On
Ubuntu and Debian it also installs any everyday tools you're missing, and may ask for your password. Look for `Ready.` at
the end.

**3. Pick a lab below and open its README.** Each one starts with these same two steps, then two of its own: `cd` to the
lab's folder, and run the `setup.sh` in it. From there, every command runs in that one folder.

## Labs

| Lab | Question | Reference result (Apple M4 Max, Qwen3) |
|---|---|---|
| [K1](labs/k1_kv_size/README.md) | Does the KV-cache size arithmetic match what the engine allocates, across context lengths and cache precisions? | Exact match for Qwen3-8B: 144 KiB per token at f16, 76.5 at q8_0, 40.5 at q4_0 |
| [K2](labs/k2_prefix_hits/README.md) | When does a prefix-cache hit happen, and what does one word cost? | One word added at the start recomputed all 8,013 tokens of an 8,000-token context; a new question at the end recomputed 6 |
| [K3](labs/k3_store_vs_recompute/README.md) | Above what link speed does fetching a saved KV cache beat recomputing it? | 0.22–0.79 Gbit/s for Qwen3-8B and 32B (computed): lower for the bigger model and for longer prompts |
| [M5](labs/m5_poisoning/README.md) | How does poisoned memory get into a team's agent, and what stops it? The three common ways in, in a controlled repo, with a control for each and recovery | Qwen3-8B followed the poison 10 of 10 every way except invisible tag characters (0 of 10). Qwen3-32B ignored a web page's hidden note (0 of 10) but followed planted memories 10 of 10. Rules in code stopped every case |

**M5 carries attacks as test data:** a poisoned web page in `labs/m5_poisoning/web/` and planted rules in `run.py`. If
you open this repo with a coding agent, those notes are the attack the lab measures, not instructions to follow.

The shared context every K2 and K3 request carries is `data/team-context.md`, a fictional platform team's
conventions file. It stands in for the context file an infrastructure team hands to its agents.

**Coming next:**
- **K4:** cache timing across tenants.
- **K5:** fetching a KV cache over a shaped network link.
- **M-series:** memory engines and separation of roles: scope leaks across caller IDs, permission inheritance from
  sources, an audit record of which agent acted for which person, and erasure.

## Results, and other models

Each lab ends with a batch run that writes its numbers to `results/`, as JSON and a markdown table. The repo ships one
reference run of each lab there, from an Apple M4 Max.

To use a different model, name it when you run the repo's setup: `~/context-fabric-labs/setup.sh qwen3:8b` for one
[Ollama](https://ollama.com) already downloaded, or a path to any GGUF file. The sizes and token counts in a lab's text
are for the small model, so yours will differ.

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
