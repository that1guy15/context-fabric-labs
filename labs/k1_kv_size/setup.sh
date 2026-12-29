#!/usr/bin/env bash
# Sets up lab K1 in this folder. Run it again to start the lab over.
set -euo pipefail
cd "$(dirname "$0")"
. ../../common/lab-setup.sh

start_over f16.log quiet.log q8.log k-only.log auto.log
add_tools
ready
