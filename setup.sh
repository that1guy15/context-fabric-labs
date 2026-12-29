#!/usr/bin/env bash
# Gets this computer ready for every lab. Run it once, from any folder:
#
#   ~/context-fabric-labs/setup.sh
#
# Then each lab has its own setup.sh, in its folder. What this one does, in order:
#   1. checks for the everyday tools the labs use; on Ubuntu and Debian it installs any you're missing with apt
#   2. downloads llama-server into tools/  (llama.cpp build b12774, 13 to 24 MB, the build the labs were checked with)
#   3. downloads the model into models/    (1.8 GB), and links it as model.gguf
#   4. starts llama-server with that model, sends it one request, and stops it
#
# Apart from those apt packages, everything goes in this folder: delete it and it's all gone. Every download is checked
# against a SHA-256 hash. Running it again is safe: it skips what's done and picks up a stopped download where it left off.
#
# For a different model, name one: an Ollama tag (setup.sh qwen3:8b) or a GGUF file (setup.sh ~/models/my.gguf).
set -euo pipefail
[ $# -gt 0 ] && [ -f "$1" ] && set -- "$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"  # a path from where you are
cd "$(dirname "$0")"

BUILD=b12774
MODEL_FILE=Qwen3-1.7B-Q8_0.gguf
MODEL_URL="https://huggingface.co/Qwen/Qwen3-1.7B-GGUF/resolve/90862c4b9d2787eaed51d12237eafdfe7c5f6077/$MODEL_FILE"
MODEL_SHA=061b54daade076b5d3362dac252678d17da8c68f07560be70818cace6590cb1a

ok()   { printf '  ok   %s\n' "$*"; }
stop() { printf '\nSetup stopped: %s\n' "$1" >&2; shift; for line in "$@"; do printf '  %s\n' "$line" >&2; done; exit 1; }

sha256() { if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1; }

download() {  # download URL FILE SHA256 WHAT
  if [ -f "$2" ] && [ "$(sha256 "$2")" = "$3" ]; then ok "$4 is already here"; return; fi
  mkdir -p "$(dirname "$2")"
  echo "  Downloading $4 ..."
  local finished=yes
  curl -fL --retry 3 -C - --progress-bar -o "$2.part" "$1" || finished=no  # -C -: carry on from a stopped download
  if [ -f "$2.part" ] && [ "$(sha256 "$2.part")" = "$3" ]; then mv "$2.part" "$2"; ok "$4, hash checked"; return; fi
  [ "$finished" = no ] && stop "the download of $4 didn't finish." "Check your connection, then run the same command again. It carries on from where it stopped."
  rm -f "$2.part"
  stop "$4 downloaded, but its hash is wrong, so it was deleted." "Run the same command again to download a fresh copy."
}

echo "1. Everyday tools"
OS="$(uname -s)"; ARCH="$(uname -m)"
case "$OS-$ARCH" in
  Darwin-arm64)               ASSET=macos-arm64;  SERVER_SHA=70311c4751ed3221e63f47769327dd088d7400f76dcfb81c66ec843db165814d ;;
  Darwin-x86_64)              ASSET=macos-x64;    SERVER_SHA=0368e3dbdae70065a928c130aa235efc84090bb7817c3267998f00df4e6ed862 ;;
  Linux-aarch64|Linux-arm64)  ASSET=ubuntu-arm64; SERVER_SHA=068e15b27cfaf2733855c313baad26fbce84952cbb770500e806073c41aa4214 ;;
  Linux-x86_64)               ASSET=ubuntu-x64;   SERVER_SHA=ab5837cca2317cfb7ecb5f85b550934e7355cd9df74cdde6e106581457034dbb ;;
  *) stop "these labs run on macOS and 64-bit Linux, and this is $OS on $ARCH." "On Windows, run them inside WSL2." ;;
esac
find_missing() {  # fills `missing` with the tools that aren't here
  missing=()
  for tool in git curl jq make perl; do
    # Run each one: a Mac without Apple's command line tools has a git that only offers to install them.
    "$tool" --version >/dev/null 2>&1 || missing+=("$tool")
  done
  python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1 || missing+=(python3)
  if [ "$OS" = Linux ] && command -v ldconfig >/dev/null && ! ldconfig -p | grep -q 'libgomp\.so\.1'; then missing+=(libgomp1); fi  # llama-server needs it
}
find_missing
if [ ${#missing[@]} -gt 0 ] && [ "$OS" = Linux ] && command -v apt-get >/dev/null; then
  echo "  Installing ${missing[*]} with apt. It may ask for your password ..."
  if [ "$(id -u)" -eq 0 ]; then as_root=(env); else as_root=(sudo); fi
  { "${as_root[@]}" apt-get update -qq && "${as_root[@]}" env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "${missing[@]}"; } > apt.log 2>&1 \
    || stop "apt couldn't install ${missing[*]}. The end of what it said:" "$(tail -5 apt.log)"
  rm -f apt.log
  find_missing
fi
if [ ${#missing[@]} -gt 0 ]; then
  if [ "$OS" = Linux ]; then
    stop "missing: ${missing[*]} (Python must be 3.9 or newer)." "Install them with your package manager, then run the same command again."
  elif [ "${missing[*]}" = jq ]; then
    stop "this Mac doesn't have jq (macOS 15 and newer include it). Install it, then run the same command again:" "brew install jq"
  fi
  stop "missing: ${missing[*]}. Apple's command line tools have them. Install those, then run the same command again:" "xcode-select --install"
fi
ok "git, curl, jq, make, perl and python3"

file=""
if [ $# -gt 0 ]; then  # a model you named: find it now, before downloading anything
  file="$(python3 common/llama.py path "$1")" || stop "there's no model to use for $1 (the reason is above)." "Name no model at all to get the labs' small one."
fi

echo "2. llama-server"
if [ ! -x tools/llama/llama-server ] || [ "$(cat tools/llama/.build 2>/dev/null)" != "$BUILD" ]; then
  tarball="tools/llama-$BUILD-bin-$ASSET.tar.gz"
  download "https://github.com/ggml-org/llama.cpp/releases/download/$BUILD/$(basename "$tarball")" "$tarball" "$SERVER_SHA" "llama.cpp build $BUILD"
  rm -rf tools/llama "tools/llama-$BUILD"
  tar -xzf "$tarball" -C tools
  mv "tools/llama-$BUILD" tools/llama
  echo "$BUILD" > tools/llama/.build
  rm -f "$tarball"
fi
version="$(tools/llama/llama-server --version 2>&1)" || stop "llama-server won't start on this computer. It said:" "$version"
ok "llama-server, $(printf '%s\n' "$version" | grep -m1 '^version')"

echo "3. The model"
if [ $# -eq 0 ]; then
  download "$MODEL_URL" "models/$MODEL_FILE" "$MODEL_SHA" "Qwen3-1.7B (1.8 GB)"
  ln -sfn "models/$MODEL_FILE" model.gguf
else
  case "$1" in
    */*|*.gguf) ln -sfn "$file" model.gguf ;;
    *) mkdir -p models; ln -sfn "$file" "models/${1//:/-}.gguf"; ln -sfn "models/${1//:/-}.gguf" model.gguf ;;  # keeps the model's name readable
  esac
fi
ok "model.gguf is $(readlink model.gguf)"

echo "4. A test request"
port="$(python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')"  # any free port
log="$(mktemp)"
tools/llama/llama-server -m model.gguf -c 512 -np 1 --port "$port" > "$log" 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true; wait "$server" 2>/dev/null || true; rm -f "$log"' EXIT
for _ in $(seq 240); do
  curl -sf "http://127.0.0.1:$port/health" >/dev/null && break
  kill -0 "$server" 2>/dev/null || stop "llama-server started and then quit. The end of its log:" "$(tail -5 "$log")"
  sleep 0.5
done
tokens="$(curl -sf "http://127.0.0.1:$port/completion" -d '{"prompt": "The capital of France is", "n_predict": 1}' | jq '.timings.prompt_n')" || stop "llama-server didn't answer a test request. The end of its log:" "$(tail -5 "$log")"
ok "llama-server loaded the model, read a $tokens-token prompt and answered"

printf '\nReady. Next is your lab'"'"'s own setup: the next two commands in its README.\n'
