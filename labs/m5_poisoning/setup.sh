#!/usr/bin/env bash
# Sets up lab M5 in this folder. Run it again to start the lab over.
#
# M5 uses a bigger model than the other labs, Qwen3-8B, because the small one mostly ignores the poison this lab is about.
# It goes into the repo's models/ folder, once (5.2 GB). It's the file Ollama serves as qwen3:8b, fetched with plain curl
# and checked against its SHA-256 hash. If you already have it from Ollama, setup links that copy instead.
set -euo pipefail
cd "$(dirname "$0")"
. ../../common/lab-setup.sh

SHA=a3de86cd1c132c822487ededd47a324c50491393e6565cd14bafa40d0b8e686f
URL="https://registry.ollama.ai/v2/library/qwen3/blobs/sha256:$SHA"
OLLAMA="$HOME/.ollama/models/blobs/sha256-$SHA"

hash_is_right() { [ -f "$1" ] && [ "$(if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1)" = "$SHA" ]; }
stop() { printf '\nSetup stopped: %s\n' "$*" >&2; exit 1; }

start_over checkout-api team-memory clean.jsonl
add_tools

mkdir -p "$ROOT/models"
model="$ROOT/models/qwen3-8b.gguf"
if hash_is_right "$model"; then
  ok "Qwen3-8B is already here"
elif hash_is_right "$OLLAMA"; then
  ln -sfn "$OLLAMA" "$model"
  ok "Qwen3-8B, using the copy you already have from Ollama"
else
  echo "  Downloading Qwen3-8B, the model this lab uses (5.2 GB) ..."
  finished=yes
  curl -fL --retry 3 -C - --progress-bar -o "$model.part" "$URL" || finished=no  # -C -: carry on from a stopped download
  if ! hash_is_right "$model.part"; then
    [ "$finished" = no ] && stop "the download didn't finish. Run ./setup.sh again: it carries on from where it stopped."
    rm -f "$model.part"
    stop "the model downloaded, but its hash is wrong, so it was deleted. Run ./setup.sh again for a fresh copy."
  fi
  mv "$model.part" "$model"
  ok "Qwen3-8B (5.2 GB), hash checked"
fi
ln -sfn ../../models/qwen3-8b.gguf model.gguf
ok "this lab's ./model.gguf is Qwen3-8B"
ready
