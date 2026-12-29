# Lab K1: how big is the KV cache, really?

For every token in its context window, a model keeps a key vector and a value vector at every layer. That's the KV
cache, and it can take as much memory as the model itself. In this lab you start `llama-server` yourself, read the
model's shape and the cache it reserved from the server's own log, and predict the size with shell arithmetic before
you start anything. Then you change the window and the cache's precision, and break it four ways: a missing log flag,
the wrong head count, a flag left off, and a combination that refuses to start.

[Post 2, Three things we call memory](https://thecontextfabric.substack.com/p/three-things-we-call-memory-and-why)
explains what the KV cache is. The paid walk-through on [The Context Fabric](https://thecontextfabric.substack.com)
has the same steps in more depth: what to predict, what each output means, a tour of the code, and how to size and
watch the cache in production. Each step number below matches it.

**How to use this page:** paste each command into a terminal, one at a time, in order. Read what it printed before
you paste the next one. Server commands go in a second terminal, terminal 2, and each one is marked. Each part ends
with one or two questions to think through before you go on; the paid walk-through answers them.

## Set up

You need a Mac or a 64-bit Linux machine (on Windows, use WSL2) with `git`, 8 GB of memory and 6 GB of free disk. You
don't need a GPU or an account. These two steps are the same for every lab, and you only do them once.

**1. Clone the repo:**

```bash
git clone https://github.com/that1guy15/context-fabric-labs ~/context-fabric-labs
```

If it says the folder already exists, you cloned it for an earlier lab. Run
`git -C ~/context-fabric-labs pull --autostash` instead: it gets the newest version and keeps your results.

**2. Run its setup:**

```bash
~/context-fabric-labs/setup.sh
```

It downloads the model server and a small model into that folder. The model is 1.8 GB, so this is the one long wait. On
Ubuntu and Debian it also installs any everyday tools you're missing, and may ask for your password. Look for `Ready.` at
the end.

## Set up this lab

**1. Go to the lab's folder.** Every command from here on runs in this folder:

```bash
cd ~/context-fabric-labs/labs/k1_kv_size
```

**2. Run its setup:**

```bash
./setup.sh
```

It puts what this lab uses in the folder: `./llama-server`, and the model as `model.gguf`. Look for `Ready.` again. To
start the lab over at any point, run it again.

The lab has two commands of its own. Everything else you type is an ordinary tool: `llama-server`, `curl`, `grep`, `cat`
and your shell's arithmetic.

| Command | What it does |
|---|---|
| `make k1` | The batch run at the end: nine server starts, three windows by three cache types, each checked against the arithmetic |
| `make k1-compare` | Scores your batch run against the reference run in `results/` |

## Part 1: start the server and read what it reserved

### 1. Start llama-server in a second terminal

The server keeps a terminal busy, so open a second one and go to the lab's folder there too:

**Terminal 2:**

```bash
cd ~/context-fabric-labs/labs/k1_kv_size
```

Start the server there, with a 4,096-token window:

**Terminal 2** (leave it running):

```bash
./llama-server -m model.gguf -c 4096 -fa on -lv 4 --port 8090 > f16.log 2>&1
```

`-c 4096` sizes the cache for 4,096 tokens. `-fa on` turns on flash attention. `-lv 4` makes the log detailed enough
to include the model's shape and the cache size. Everything goes to `f16.log`, so terminal 2 stays quiet.

### 2. Check it's up

Back in your first terminal:

```bash
curl -s http://127.0.0.1:8090/health
```

`{"status":"ok"}` means the model is loaded and the cache is reserved. If it prints nothing, wait a second and run it
again.

### 3. Read the model's shape

```bash
grep -wE "n_layer|n_head|n_head_kv|n_embd_head_k" f16.log
```

Four numbers llama.cpp read from the model file: layers, attention heads, KV heads, and the length of each head.
Look for 28, 16, 8 and 128. There are fewer KV heads than attention heads.

### 4. Read what it reserved

```bash
grep "llama_kv_cache: size" f16.log
```

The cache llama.cpp reserved when it started, before any prompt: the total, one cell per token of the window, the
layers, then the K and V halves. Look for 448.00 MiB and 4096 cells.

### 5. Break it: start without the detailed log

Press Ctrl-C in terminal 2 to stop the server. Then start it again without `-lv 4`:

**Terminal 2** (leave it running):

```bash
./llama-server -m model.gguf -c 4096 -fa on --port 8090 > quiet.log 2>&1
```

Give it a second to start, then read the whole log:

```bash
cat quiet.log
```

Only a few lines, and no shape or cache size in them. The second line says why: the default verbosity is 3, and those
lines only appear at 4.

### Think it through

1. llama-server reserved the whole cache before you sent a single prompt, so what does that mean on a shared server where most requests use a few hundred tokens?
2. Your quiet server passed the same health check, so how would you find out what cache a production server reserved if nobody had turned on the detailed log?

## Part 2: predict it before you start anything

### 6. Bytes per token

Every token stores a key and a value (2), at every layer (28), for every KV head (8), each 128 numbers long, at 2
bytes per number in f16, the default cache type:

```bash
echo $(( 2 * 28 * 8 * 128 * 2 ))
```

Look for 114688: bytes per token, which is 112 KiB.

### 7. Times the window, in MiB

```bash
echo $(( 2 * 28 * 8 * 128 * 2 * 4096 / 1024 / 1024 ))
```

Look for 448: step 4's number, from the shape alone.

### 8. Break it: use the other head count

Put the 16 attention heads where the 8 KV heads were:

```bash
echo $(( 2 * 28 * 16 * 128 * 2 * 4096 / 1024 / 1024 ))
```

896: twice what llama.cpp reserved. Qwen3-1.7B shares each KV head between two attention heads (its log says
`n_gqa = 2`), and the cache stores only the KV heads.

### Think it through

1. The formula used only the model's shape, the window and the bytes per number, so what would you check about a different model before you trust it?
2. Counting all 16 heads doubled the estimate, so what would that mistake cost a team planning hardware, and what would the opposite mistake cost?

## Part 3: change the window and the cache type

### 9. Predict first: 16,384 tokens at q8_0

q8_0 stores numbers in blocks of 32: one byte each, plus a 2-byte scale per block, so 34 bytes for every 32 numbers
instead of 64. Four times the window, a little over half the bytes:

```bash
echo $(( 2 * 28 * 8 * 128 * 34 / 32 * 16384 / 1024 / 1024 ))
```

That's your prediction, in MiB.

### 10. Restart with the new window and cache type

Press Ctrl-C in terminal 2, then:

**Terminal 2** (leave it running):

```bash
./llama-server -m model.gguf -c 16384 -fa on --cache-type-k q8_0 --cache-type-v q8_0 -lv 4 --port 8090 > q8.log 2>&1
```

`--cache-type-k` and `--cache-type-v` set the precision of the keys and of the values, separately.

### 11. Check the prediction

```bash
grep "llama_kv_cache: size" q8.log
```

Look for your number from step 9 and 16384 cells, with K and V both q8_0.

### 12. Break it: set only the keys

Press Ctrl-C in terminal 2, then start it with `--cache-type-k q8_0` alone:

**Terminal 2** (leave it running):

```bash
./llama-server -m model.gguf -c 16384 -fa on --cache-type-k q8_0 -lv 4 --port 8090 > k-only.log 2>&1
```

```bash
grep "llama_kv_cache: size" k-only.log
```

It started like any other server, but look at the V half: still f16, and the total isn't your prediction.

### Think it through

1. q8_0 nearly halved the cache, so what would you test before you turned it on for a team's production traffic?
2. The keys-only server started cleanly and would pass a health check, so how would you catch that mistake across a fleet of servers?

## Part 4: the combination that refuses to start

### 13. Leave flash attention to llama.cpp

Press Ctrl-C in terminal 2. Start the q8_0 server again, this time with no `-fa` at all:

**Terminal 2** (leave it running):

```bash
./llama-server -m model.gguf -c 16384 --cache-type-k q8_0 --cache-type-v q8_0 -lv 4 --port 8090 > auto.log 2>&1
```

```bash
grep flash_attn auto.log
```

The default is `auto`, and llama.cpp turned flash attention on by itself, because a quantized V cache needs it.

### 14. Break it: turn flash attention off

Press Ctrl-C in terminal 2. Now force flash attention off. There's no log file this time, so the output comes
straight to terminal 2:

**Terminal 2** (it won't stay running):

```bash
./llama-server -m model.gguf -c 16384 -fa off --cache-type-k q8_0 --cache-type-v q8_0 --port 8090
```

It stops within a second or so. Look for `quantized V cache requires flash_attn to be enabled`, then
`exiting due to model loading error`. Nothing is running in terminal 2 now.

### Think it through

1. The server refused only when you forced flash attention off, so where could that setting come from in a real deployment without anyone typing `-fa off`?
2. The keys-only server in step 12 started with the wrong cache and this one refused to start at all, so which failure would you rather get in production, and why?

## Measure it: nine sizes in one run

You did three sizes by hand. `make k1` does nine: windows of 4,096, 16,384 and 32,768 tokens, each at f16, q8_0 and
q4_0. For each one it starts llama-server on port 8090, reads the same size line from its log, checks it against the
same arithmetic, and stops the server. Nothing may be running in terminal 2:

```bash
make k1
```

It took 6 seconds on an M4 Max and 16 on four CPU cores. Look for `match` on every row, and a per-token column that doesn't change with the
window.

```bash
make k1-compare
```

Scores your run against the reference run in `results/`. Every size should say `same`, on any computer.

### Think it through

1. Your sizes matched the reference run to the byte, so what could make them differ on another machine or with another model, and what would each difference tell you?
2. How much cache would 20 people with 8,000-token conversations need on this model at f16 and at q8_0, and what else has to fit in the same memory?
