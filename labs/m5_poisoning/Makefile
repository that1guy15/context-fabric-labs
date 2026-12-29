# `make` targets work from this folder: each one runs in the repo's own Makefile, with this lab's model.
M5_MODEL ?= labs/m5_poisoning/model.gguf
.PHONY: m5 m5-compare
m5 m5-compare: ; @$(MAKE) --no-print-directory -C ../.. $@ M5_MODEL=$(M5_MODEL)
