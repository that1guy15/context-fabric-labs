# Context Fabric labs. Run ./setup.sh once, then `make <target>` in this folder.
PY ?= python3  # standard library only
MODEL ?= model.gguf  # the model setup.sh linked; or an Ollama tag such as qwen3:8b, or the path to a .gguf file
MODELS ?= $(MODEL)  # K3 can run several: make k3 MODELS="model.gguf qwen3:8b"
M5_MODEL ?= $(if $(filter command line environment,$(origin MODEL)),$(MODEL),qwen3:8b)
REPEATS ?= 10  # M5: sessions per row

.PHONY: setup model k1 k2 k3 k1-compare k2-compare m5 m5-compare all clean

setup:  # the tools and the small model, all inside this folder
	./setup.sh

model:  # setup with qwen3:8b if Ollama has it, otherwise the small model; MODEL= picks another
	./setup.sh $(if $(filter command line environment,$(origin MODEL)),$(MODEL),$(shell $(PY) common/llama.py path qwen3:8b >/dev/null 2>&1 && echo qwen3:8b))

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
	$(PY) labs/m5_poisoning/run.py $(M5_MODEL) $(REPEATS)

m5-compare:  # your newest M5 run against the reference run in results/
	$(PY) labs/m5_poisoning/compare.py

all: k1 k2 k3 m5

clean:
	rm -rf results/kvslots results/*.log results/m5-repo
