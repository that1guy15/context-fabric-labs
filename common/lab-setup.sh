# Shared by each lab's setup.sh, which sources it from the lab's own folder. It puts everything a lab's commands use in
# that folder, so the whole lab runs from one place, in every terminal.
ROOT="$(cd ../.. && pwd)"

ok() { printf '  ok   %s\n' "$*"; }

start_over() {  # start_over FILE...: delete what an earlier try at this lab left here, so step 1 works again
  rm -rf -- "$@"
}

add_tools() {  # ./llama-server, ./model.gguf and ./results, from what the repo's setup.sh downloaded
  if [ ! -x "$ROOT/tools/llama/llama-server" ] || [ ! -e "$ROOT/model.gguf" ]; then
    echo "The repo's own setup hasn't run yet, so that comes first."
    "$ROOT/setup.sh"
    echo
  fi
  rm -f llama-server
  printf '#!/bin/sh\n# Made by setup.sh: runs the llama-server the repo downloaded.\nexec "%s" "$@"\n' "$ROOT/tools/llama/llama-server" > llama-server
  chmod +x llama-server
  ln -sfn ../../model.gguf model.gguf
  ln -sfn ../../results results
  ok "./llama-server, and ./model.gguf ($(basename "$(readlink "$ROOT/model.gguf")"))"
}

ready() {
  printf '\nReady. Every command in this lab runs from this folder:\n  %s\n' "$PWD"
}
