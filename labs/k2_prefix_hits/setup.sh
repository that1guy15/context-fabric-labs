#!/usr/bin/env bash
# Sets up lab K2 in this folder. Run it again to start the lab over.
set -euo pipefail
cd "$(dirname "$0")"
. ../../common/lab-setup.sh

start_over ctx.md req.json other.json server.log
add_tools
cp ../../data/team-context.md team-context.md
ok "team-context.md, the example team's context file"
ready
