# Context Fabric labs. Run `make <target>` in this folder.
PY ?= python3  # standard library only
MODEL ?= qwen3:8b
MODELS ?= qwen3:8b qwen3:32b
REPEATS ?= 10  # M5: sessions per row

.PHONY: model k1 k2 k3 k1-compare k2-compare m5 m5-compare all clean

model:  # model.gguf in this folder links to MODEL's file, so the steps you type say -m ../../model.gguf
	ln -sf "$$($(PY) common/llama.py path $(MODEL))" model.gguf
	@ls -l model.gguf

k1:
	$(PY) labs/k1_kv_size/run.py $(MODEL)

k1-compare:  # your newest K1 run against the reference run in results/
	$(PY) labs/k1_kv_size/compare.py

k2:
	$(PY) labs/k2_prefix_hits/run.py $(MODEL)

k2-compare:  # your newest K2 run against the reference run in results/
	$(PY) labs/k2_prefix_hits/compare.py

k3:
	$(PY) labs/k3_store_vs_recompute/run.py $(MODELS)

m5:  # memory poisoning in a controlled repo: three ways in, and what stops each
	$(PY) labs/m5_poisoning/run.py $(MODEL) $(REPEATS)

m5-compare:  # your newest M5 run against the reference run in results/
	$(PY) labs/m5_poisoning/compare.py

all: k1 k2 k3 m5

clean:
	rm -rf results/kvslots results/*.log results/m5-repo
