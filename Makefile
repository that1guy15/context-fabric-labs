# Context Fabric labs. Run `make <target>` in this folder.
PY ?= python3  # standard library only
MODEL ?= qwen3:8b
MODELS ?= qwen3:8b qwen3:32b

.PHONY: k1 k2 k3 all clean

k1:
	$(PY) labs/k1_kv_size/run.py $(MODEL)

k2:
	$(PY) labs/k2_prefix_hits/run.py $(MODEL)

k3:
	$(PY) labs/k3_store_vs_recompute/run.py $(MODELS)

all: k1 k2 k3

clean:
	rm -rf results/kvslots results/*.log
