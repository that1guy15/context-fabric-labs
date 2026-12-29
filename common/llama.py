"""Shared helpers for the KV-cache labs: find a local model, run llama-server, read what it reports.

Every number a lab prints comes from llama.cpp's own output or from a timer around a real request.
"""

from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import time
import urllib.request
from pathlib import Path

LAB = Path(__file__).resolve().parent.parent
RESULTS = LAB / "results"
OLLAMA = Path.home() / ".ollama" / "models"


SETUP_SERVER = LAB / "tools" / "llama" / "llama-server"  # what setup.sh downloaded; without it, the one on your PATH
CONTEXT = LAB / "data" / "team-context.md"  # the shared context the labs send: a fictional team's conventions file


class ModelNotFound(SystemExit):
    """No model file where the lab looked. A SystemExit, so any lab command prints its message and stops, no trace."""


def resolve_model(arg: str) -> Path:
    """A GGUF file path as given, or an Ollama tag such as qwen3:8b (reusing the file Ollama downloaded)."""
    path = Path(arg).expanduser()
    if path.is_file():
        with path.open("rb") as fh:
            if fh.read(4) != b"GGUF":
                raise ValueError(f"{path} is not a GGUF file")
        return path
    if "/" in arg or arg.endswith(".gguf"):  # meant as a file, so don't look in Ollama's folder for it
        if arg == "model.gguf":  # the link setup.sh makes, and what `make k1`, `make k2` and `make k3` use
            raise ModelNotFound("The labs aren't set up in this folder yet. In the repo's top folder, run ./setup.sh")
        raise ModelNotFound(f"There's no file at {path}. Give the full path to a .gguf file that exists.")
    return ollama_gguf(arg)


def context_tokens(srv: "Server", n: int) -> list[int]:
    """The first n tokens of the shared context, repeated as often as needed to reach n."""
    one = srv.tokenize(CONTEXT.read_text())
    return (one * (n // len(one) + 1))[:n]


def ollama_gguf(tag: str) -> Path:
    """Path of the GGUF file Ollama already downloaded for `name:tag`, so labs reuse it instead of downloading."""
    name, _, version = tag.partition(":")
    manifest = OLLAMA / "manifests" / "registry.ollama.ai" / "library" / name / (version or "latest")
    if not manifest.is_file():  # Ollama isn't installed here, or hasn't downloaded this model
        raise ModelNotFound(
            f"Ollama hasn't downloaded {tag} on this computer (there's no {manifest}).\n"
            f"If you use Ollama, download it with:  ollama pull {tag}\n"
            f"If you don't, run ./setup.sh in the repo's top folder: it downloads a small model for the labs.")
    layers = json.loads(manifest.read_text())["layers"]
    digest = next(lay["digest"] for lay in layers if lay["mediaType"].endswith("image.model"))
    path = OLLAMA / "blobs" / digest.replace(":", "-")
    with path.open("rb") as fh:  # read only the 4-byte magic, never the whole model
        if fh.read(4) != b"GGUF":
            raise ValueError(f"{path} is not a GGUF file")
    return path


class Server:
    """One llama-server process on 127.0.0.1, with its log kept for parsing."""

    def __init__(self, model: Path, ctx: int, cache_k: str = "f16", cache_v: str = "f16", port: int = 8091,
                 extra: list[str] | None = None, log: Path | None = None):
        self.port, self.log = port, log or RESULTS / f"server-{port}.log"
        self.log.parent.mkdir(parents=True, exist_ok=True)
        self.args = [str(SETUP_SERVER) if SETUP_SERVER.exists() else "llama-server",
                     "-m", str(model),                 # the GGUF model file
                     "-c", str(ctx),                   # context window in tokens; the KV cache is sized for it
                     "-ngl", "99",                     # put every layer on the GPU
                     "-np", "1",                       # one slot, so every request shares one cache
                     "--host", "127.0.0.1", "--port", str(port),  # local only
                     "-fa", "on",                      # flash attention
                     "-lv", "4",                       # verbose log: it includes the KV cache size line K1 reads
                     "--cache-type-k", cache_k, "--cache-type-v", cache_v,  # cache precision for K and V
                     *(extra or [])]
        self.proc = None

    def __enter__(self):
        self.fh = self.log.open("w")
        try:
            self.proc = subprocess.Popen(self.args, stdout=self.fh, stderr=subprocess.STDOUT, start_new_session=True)
        except FileNotFoundError:
            raise SystemExit("llama-server isn't on this computer yet. In the repo's top folder, run ./setup.sh") from None
        deadline = time.time() + 300
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(f"llama-server exited early; see {self.log}")
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health", timeout=2) as r:
                    if r.status == 200:
                        return self
            except OSError:
                pass
            time.sleep(0.5)
        raise TimeoutError(f"llama-server not healthy after 300 s; see {self.log}")

    def __exit__(self, *exc):
        if self.proc and self.proc.poll() is None:
            os.killpg(self.proc.pid, signal.SIGTERM)
            try:
                self.proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                os.killpg(self.proc.pid, signal.SIGKILL)
        self.fh.close()

    def text(self) -> str:
        return self.log.read_text(errors="replace")

    def post(self, path: str, body: dict, timeout: float = 900) -> dict:
        """One request to llama-server's HTTP API, such as /completion; returns its JSON reply."""
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())

    def tokenize(self, text: str) -> list[int]:
        return self.post("/tokenize", {"content": text})["tokens"]


def model_meta(log: str) -> dict:
    """Layers, KV heads and head size, as llama.cpp printed them when it loaded the model."""
    def num(key):
        m = re.search(rf"\b{key}\s*=\s*(\d+)", log)
        return int(m.group(1)) if m else None
    return {"n_layer": num("n_layer"), "n_head": num("n_head"), "n_head_kv": num("n_head_kv"),
            "head_dim": num("n_embd_head_k"), "n_ctx_train": num("n_ctx_train")}


def kv_report(log: str) -> dict:
    """The KV cache llama.cpp actually allocated: total MiB, cells (tokens), and the K and V parts."""
    m = re.search(r"llama_kv_cache\w*:\s*size\s*=\s*([\d.]+)\s*MiB\s*\(\s*(\d+)\s*cells,\s*(\d+)\s*layers.*?"
                  r"K \((\w+)\):\s*([\d.]+)\s*MiB,\s*V \((\w+)\):\s*([\d.]+)\s*MiB", log)
    if not m:
        raise ValueError("no KV cache size line found in the llama-server log")
    return {"total_mib": float(m.group(1)), "cells": int(m.group(2)), "layers": int(m.group(3)),
            "k_type": m.group(4), "k_mib": float(m.group(5)), "v_type": m.group(6), "v_mib": float(m.group(7))}


# Bytes per stored value for each cache type: f16 is 2 bytes; ggml's q8_0 packs 32 values into 34 bytes and
# q4_0 packs 32 values into 18 bytes.
BYTES_PER_VALUE = {"f16": 2.0, "bf16": 2.0, "q8_0": 34 / 32, "q4_0": 18 / 32}


def _model_file(tag: str) -> Path:
    """The file a path names, so results say which model ran: for the model.gguf link, the file it points at."""
    path = Path(tag).expanduser()
    return Path(os.readlink(path)) if path.is_symlink() else path


def model_label(tag: str) -> str:
    """The model as results files record it: the Ollama tag, or a GGUF file's name (never its full path)."""
    return _model_file(tag).name if ("/" in tag or tag.endswith(".gguf")) else tag


def slug(tag: str) -> str:
    """A results-file name for a model: an Ollama tag (qwen3:8b -> qwen3-8b) or a GGUF path (its file name)."""
    return _model_file(tag).stem if ("/" in tag or tag.endswith(".gguf")) else tag.replace(":", "-")


def save(name: str, payload: dict) -> Path:
    stamp = time.strftime("%Y-%m-%dT%H%M")
    path = RESULTS / f"{name}-{stamp}.json"
    path.write_text(json.dumps(payload, indent=2) + "\n")
    return path


def newest_run(pattern: str, exclude: Path) -> Path | None:
    """Your most recent results file for a lab, leaving out the reference run that ships with the repo."""
    runs = [p for p in RESULTS.glob(pattern) if p != exclude]
    return max(runs, key=lambda p: p.stat().st_mtime) if runs else None


def refresh_latest() -> Path:
    """results/LATEST.md: the newest summary from each lab, on one page."""
    newest = {}
    for md in sorted(RESULTS.glob("[km][0-9]-*.md")):
        newest[md.name.split("-")[0]] = md  # sorted by name, so the last one per lab is the newest run
    parts = ["# Lab results\n",
             "Each section is the latest run of one lab in `labs/`. Re-run a lab and this page updates.\n"]
    for lab in sorted(newest):
        parts.append(newest[lab].read_text().replace("# ", "## ", 1) + f"\n*From `{newest[lab].name}`.*\n")
    out = RESULTS / "LATEST.md"
    out.write_text("\n".join(parts))
    return out


if __name__ == "__main__":  # `python3 common/llama.py path qwen3:8b`: the model file setup.sh links
    import sys
    if sys.argv[1:2] != ["path"] or len(sys.argv) != 3:
        sys.exit("usage: python3 common/llama.py path MODEL   (an Ollama tag such as qwen3:8b, or a .gguf file)")
    try:
        print(resolve_model(sys.argv[2]))
    except (ModelNotFound, ValueError) as err:  # a plain message and exit 1, so setup.sh stops there
        sys.exit(str(err))
