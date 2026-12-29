# Lab K3: store or recompute?

A saved KV cache lets a server skip reading a prompt again, but the file is big, and moving it takes time. You'll
start llama-server, send an example team's context file with `curl`, save the cache the server built to a file,
and predict the file's size from the model's shape. Then you'll erase the cache, restore it from the file, and work
out the link speed above which fetching the file beats computing the prompt again. Along the way you'll restore a
file that can't be used, shrink the cache to 8 bits, and make a save that succeeds and stores nothing.

[Post 2, Three things we call memory](https://thecontextfabric.substack.com/p/three-things-we-call-memory-and-why)
explains the ideas. The paid walk-through on [The Context Fabric](https://thecontextfabric.substack.com) has the same
steps in more depth: what to predict, what each output means, a tour of the code, what the same arithmetic says about
a datacenter, and the tools that store caches in production. Each step number below matches it.

**How to use this page:** paste each command into a terminal, one at a time, in order. Read what it printed before
you paste the next one. Each part ends with one or two questions to think through before you go on; the paid
walk-through answers them.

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
cd ~/context-fabric-labs/labs/k3_store_vs_recompute
```

**2. Run its setup:**

```bash
./setup.sh
```

It puts what this lab uses in the folder: `./llama-server`, the model as `model.gguf`, and an example team's context file.
Look for `Ready.` again. To start the lab over at any point, run it again.

Your times will differ from anyone else's, but your token counts and file sizes should match the walk-through exactly. The
lab has one command of its own, `make k3`, the batch at the end. Everything else you type is an ordinary tool:
`llama-server`, `curl`, `jq`, `perl`, `grep`, `ls`.

## Part 1: save a cache, and size it

### 1. Start the server, with a folder for cache files

The server only saves cache files into a folder you name, and the folder has to exist:

```bash
mkdir slots
```

The server keeps a terminal busy, so open a second one and go to the lab's folder there too:

**Terminal 2:**

```bash
cd ~/context-fabric-labs/labs/k3_store_vs_recompute
```

Start the server there:

**Terminal 2** (leave it running):

```bash
./llama-server -m model.gguf -c 16384 -np 1 -fa on -lv 4 --log-file server.log --port 8091 --cache-ram 0 --slot-save-path slots
```

`-np 1` gives the server one slot, so there's one cache, slot 0. `--slot-save-path slots` turns on saving and
restoring cache files, in `slots/` only. `--cache-ram 0` turns off a second cache llama-server keeps in memory (lab
K2 finds it), so the only copies of the cache are the slot and your files. `-lv 4 --log-file server.log` keeps a
detailed log you'll search. Wait for `listening on http://127.0.0.1:8091`.

Back in your first terminal:

```bash
curl -s localhost:8091/health
```

### 2. Build a request from the team's context file

Make a working copy of the example team's context file:

```bash
cp team-context.md ctx.md
```

Wrap it in a request. `n_predict: 1` asks for one output token, so the time is almost all reading the prompt, and
`cache_prompt: true` lets the server reuse a cache it already holds:

```bash
jq -n --rawfile ctx ctx.md '{prompt: $ctx, n_predict: 1, cache_prompt: true}' > req.json
```

### 3. Send it, and keep the reply

```bash
curl -s localhost:8091/completion -d @req.json | tee cold.json | jq '.timings | {cache_n, prompt_n, prompt_ms}'
```

`tee` keeps the whole reply in `cold.json` for later. `cache_n` is tokens reused, `prompt_n` tokens computed,
`prompt_ms` the server's time to read the prompt. Look for: `cache_n` 0. This is the cost to recompute.

### 4. Save the cache to a file

```bash
curl -s -X POST 'localhost:8091/slots/0?action=save' -d '{"filename": "ctx.bin"}' | tee saved.json | jq
```

Look for: `n_saved`, the tokens saved, the same as `prompt_n` in step 3. `n_written` is the file's size in bytes.

```bash
ls -l slots/
```

Break it: ask the server to write outside its folder.

```bash
curl -s -X POST 'localhost:8091/slots/0?action=save' -d '{"filename": "../ctx.bin"}' | jq
```

Look for: an error. The server writes only bare file names, inside `slots/`.

### 5. Predict the file's size from the model's shape

The cache holds a key and a value for every token, in every layer, for every KV head. The log has the shape:

```bash
grep -E "print_info: (n_layer|n_head_kv|n_embd_head_k|n_embd_head_v) " server.log
```

Each token takes layers × KV heads × (key size + value size) × 2 bytes, at 16 bits a number. Multiply by the
tokens you saved and put it next to the file's size:

```bash
jq '{predicted: (.n_saved * 28 * 8 * (128 + 128) * 2), written: .n_written}' saved.json
```

Look for: the two within a few tens of kilobytes of each other.

### Think it through

1. Why does the server refuse a file name with a path in it, and what could a client do if it didn't?
2. The saved cache is tens of thousands of times bigger than the text it came from, so when is it worth keeping the
   cache instead of the text?

## Part 2: store or recompute

### 6. Erase the slot, and pay for the prompt again

```bash
curl -s -X POST 'localhost:8091/slots/0?action=erase' | jq
```

```bash
curl -s localhost:8091/completion -d @req.json | jq '.timings | {cache_n, prompt_n, prompt_ms}'
```

Look for: `cache_n` 0, and about the same time as step 3. Nothing was kept.

### 7. Erase it, restore it from the file, and send again

```bash
curl -s -X POST 'localhost:8091/slots/0?action=erase' | jq
```

```bash
curl -s -X POST 'localhost:8091/slots/0?action=restore' -d '{"filename": "ctx.bin"}' | tee restored.json | jq
```

Look for: `restore_ms`, the time to load the file back into the slot.

```bash
curl -s localhost:8091/completion -d @req.json | jq '.timings | {cache_n, prompt_n, prompt_ms}'
```

Look for: every token but one from the cache. The restored cache works as if the server had read the prompt.

### 8. Work out where fetching beats recomputing

Moving the file over a network takes its size in bits divided by the link speed. Recomputing takes `prompt_ms`. The
link speed where the two are equal is the file's bits divided by the recompute time. From your own two files, in
Gbit/s:

```bash
jq -n --slurpfile c cold.json --slurpfile s saved.json '$s[0].n_written * 8 / ($c[0].timings.prompt_ms / 1000) / 1e9'
```

Faster than that, fetching the file wins. Slower, computing the prompt again wins. And the speed the restore in step
7 read the file at:

```bash
jq -n --slurpfile r restored.json --slurpfile s saved.json '$s[0].n_written * 8 / ($r[0].timings.restore_ms / 1000) / 1e9'
```

### 9. Break it: restore the right file for the wrong prompt

Add one word at the start of the context, and rebuild the request:

```bash
perl -pi -e 's/^/Note: / if $. == 1' ctx.md
```

```bash
jq -n --rawfile ctx ctx.md '{prompt: $ctx, n_predict: 1, cache_prompt: true}' > req.json
```

Erase, restore the saved file, and send:

```bash
curl -s -X POST 'localhost:8091/slots/0?action=erase' | jq
```

```bash
curl -s -X POST 'localhost:8091/slots/0?action=restore' -d '{"filename": "ctx.bin"}' | jq
```

```bash
curl -s localhost:8091/completion -d @req.json | jq '.timings | {cache_n, prompt_n, prompt_ms}'
```

Look for: the restore succeeded, and `cache_n` is 0. The file was fine; the prompt no longer starts the way it did.

### Think it through

1. On a GPU that reads prompts ten times faster than your machine, what happens to the link speed where fetching
   wins, and why?
2. Step 9 restored a good file and the server reused none of it, so what must a shared store of saved caches use as
   each file's key?

## Part 3: an 8-bit cache

### 10. Restart with an 8-bit cache, and restore the 16-bit file

In terminal 2, press Ctrl-C to stop the server, then start it with the cache stored at 8 bits a number.

**Terminal 2** (leave it running):

```bash
./llama-server -m model.gguf -c 16384 -np 1 -fa on -lv 4 --log-file server.log --port 8091 --cache-ram 0 --slot-save-path slots --cache-type-k q8_0 --cache-type-v q8_0
```

Same model, same prompt. Restore the file you saved in step 4:

```bash
curl -s -X POST 'localhost:8091/slots/0?action=restore' -d '{"filename": "ctx.bin"}' | jq
```

Look for: an error. The file holds 16-bit numbers, and this cache holds 8-bit ones.

### 11. Save an 8-bit cache, and size it

```bash
curl -s localhost:8091/completion -d @req.json | tee cold-q8.json | jq '.timings | {cache_n, prompt_n, prompt_ms}'
```

```bash
curl -s -X POST 'localhost:8091/slots/0?action=save' -d '{"filename": "ctx-q8.bin"}' | tee saved-q8.json | jq
```

```bash
ls -l slots/
```

`q8_0` stores 32 numbers in 34 bytes. Predict the file from the same shape:

```bash
jq '{predicted: (.n_saved * 28 * 8 * (128 + 128) * 34 / 32), written: .n_written}' saved-q8.json
```

And the new crossover:

```bash
jq -n --slurpfile c cold-q8.json --slurpfile s saved-q8.json '$s[0].n_written * 8 / ($c[0].timings.prompt_ms / 1000) / 1e9'
```

Look for: about half the file, and a lower link speed. Then compare `prompt_ms` with step 9's. On a GPU it barely
changes, so the link speed about halves. On a CPU, working with an 8-bit cache can take much longer, and the link speed
falls further.

### Think it through

1. The 8-bit file is about half the size, so what does that do to the case for fetching, and what might it cost you?
2. The server refused to load the 16-bit file into an 8-bit cache, so what else must match between the server that
   saves a cache and the one that restores it?

## Part 4: a save that says nothing

### 12. Restart with llama-server's defaults

In terminal 2, press Ctrl-C, then start the server without `-np 1`, `--cache-ram 0` or the 8-bit cache, the way
it runs if you don't set them.

**Terminal 2** (leave it running):

```bash
./llama-server -m model.gguf -c 16384 -fa on -lv 4 --log-file server.log --port 8091 --slot-save-path slots
```

Look for: four `new slot` lines, `prompt cache is enabled`, and `idle slots will be saved to prompt cache and
cleared upon starting a new task`. That's this llama.cpp on a Mac; the number of slots can differ on yours.

### 13. Another team's request comes first, then yours, then you save

The other team sends the original context:

```bash
jq -n --rawfile ctx team-context.md '{prompt: $ctx, n_predict: 1, cache_prompt: true}' > other.json
```

```bash
curl -s localhost:8091/completion -d @other.json | jq '.timings | {cache_n, prompt_n, prompt_ms}'
```

Then you send yours, and save slot 0 as you did in step 4:

```bash
curl -s localhost:8091/completion -d @req.json | jq '.timings | {cache_n, prompt_n, prompt_ms}'
```

```bash
curl -s -X POST 'localhost:8091/slots/0?action=save' -d '{"filename": "mine.bin"}' | jq
```

Look for: no error, and `n_saved` 0.

```bash
ls -l slots/
```

Look for: `mine.bin`, 36 bytes. You saved nothing, and nothing failed.

### 14. Find where your cache went

```bash
curl -s localhost:8091/slots | jq -c '.[] | {id, n_prompt_tokens}'
```

Look for: the slot holding your 1,225 tokens; here it's slot 1. Save that one:

```bash
curl -s -X POST 'localhost:8091/slots/1?action=save' -d '{"filename": "mine.bin"}' | jq
```

### Think it through

1. The save answered without an error and wrote a file, so what would you check before trusting a saved cache, and
   where would that check run?
2. Your request landed on another slot because a different team's came first, so what does a system that saves and
   restores caches need to record besides the file?

## Measure it: three lengths, three models

You did one prompt, by hand, at 1,223 tokens. `make k3` runs the same cycle (compute, save, erase, restore, send)
at 2,000, 8,000 and 24,000 tokens, and works out the crossover for each. First press Ctrl-C in terminal 2: the
batch starts its own server, and two copies of a model need twice the memory.

```bash
make k3
```

It took 20 seconds on an M4 Max and 6 minutes on 4 CPU cores with no GPU. Each line prints when its length is done, and
the last one takes most of the time. Look for: one token recomputed after every restore, the KV size growing in step
with the tokens, and the crossover falling as prompts get longer.

Then put yours next to the reference run in the repo, two bigger models on an Apple M4 Max:

```bash
cat results/k3-store-vs-recompute-2026-12-02T1019.md
```

Look for: the last column, down the 8B rows and then the 32B rows.

When you're done with the lab, `labs/k3_store_vs_recompute/slots/` holds about 356 MB of cache files from your hand
steps: delete that folder. The batch deletes its own files as it goes. To remove everything, delete
`context-fabric-labs`.

### Think it through

1. The 32B model's cache per token is under twice the 8B model's, but it reads a prompt about four times slower, so
   which way does that move the crossover, and why?
2. The batch restores each file straight after saving it, so what does its restore time leave out that a fetch from
   another machine would pay?
