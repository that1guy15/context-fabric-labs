# Lab K2: when a prefix cache hits, and what one word costs

You'll start llama-server with one cache slot, send it an example team's context file with `curl`, and read from
the server's own counters how many tokens it reused and how many it computed again. Then you'll edit the file, one
word at the end, in the middle and at the start, and see what each edit costs. Last, you'll make two prompts share
one slot, find the second cache that hides what happens next, turn it off, and fix the misses the way a router
does.

[Post 2, Three things we call memory](https://thecontextfabric.substack.com/p/three-things-we-call-memory-and-why)
explains the ideas. The [paid walk-through](https://thecontextfabric.substack.com/p/lab-k2-when-a-prefix-cache-hits-and)
has the same steps in more depth: what to predict, what each output means, a tour of the code, and how to watch
cache hits in production. Each step number below matches it.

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
cd ~/context-fabric-labs/labs/k2_prefix_hits
```

**2. Run its setup:**

```bash
./setup.sh
```

It puts what this lab uses in the folder: `./llama-server`, the model as `model.gguf`, and an example team's context file.
Look for `Ready.` again. To start the lab over at any point, run it again.

The lab has two commands of its own. Everything else you type is an ordinary tool: `llama-server`, `curl`, `jq`,
`perl`, `grep`.

| Command | What it does |
|---|---|
| `make k2` | The batch at the end: the five cases at 8,000 tokens, measured in one run |
| `make k2-compare` | Scores your batch run against the reference run in `results/` |

## Part 1: a cache hit you can see

### 1. Start the server

The server keeps a terminal busy, so open a second one and go to the lab's folder there too:

**Terminal 2:**

```bash
cd ~/context-fabric-labs/labs/k2_prefix_hits
```

Start the server there:

**Terminal 2** (leave it running):

```bash
./llama-server -m model.gguf -c 16384 -np 1 -fa on -lv 4 --log-file server.log --port 8091
```

`-np 1` gives the server one slot, so every request shares one cache. `-c 16384` is the context window in tokens.
`-lv 4 --log-file server.log` keeps a detailed log in this folder, which you'll search later. Wait for
`listening on http://127.0.0.1:8091`.

Back in your first terminal:

```bash
curl -s localhost:8091/health
```

Look for: `{"status":"ok"}`.

### 2. Build a request from the team's context file

Make a working copy of the context file, so you can edit it:

```bash
cp team-context.md ctx.md
```

Wrap it in a request:

```bash
jq -n --rawfile ctx ctx.md '{prompt: $ctx, n_predict: 1, cache_prompt: true}' > req.json
```

```bash
jq '{n_predict, cache_prompt, prompt_chars: (.prompt | length)}' req.json
```

`n_predict: 1` asks for one output token, so the time is almost all reading the prompt. `cache_prompt: true` lets the
server reuse what it cached from the last request.

### 3. Send it

```bash
curl -s localhost:8091/completion -d @req.json | jq '.timings | {cache_n, prompt_n, prompt_ms}'
```

`cache_n` is tokens reused from the cache, `prompt_n` is tokens computed, and `prompt_ms` is the server's own timer
for reading the prompt. Look for: `cache_n` 0. Nothing was cached yet.

### 4. Send exactly the same request again

```bash
curl -s localhost:8091/completion -d @req.json | jq '.timings | {cache_n, prompt_n, prompt_ms}'
```

Look for: almost every token from the cache, one computed, and a time in milliseconds instead of seconds.

Why one? The server says so in its log:

```bash
grep "at least 1 token" server.log
```

### Think it through

1. The repeat reused every token but one because it matched what the slot already held, so what would have to
   change between two requests for that reuse to drop to zero?
2. Why does a cache hit make reading the prompt cheaper but not writing the answer?

## Part 2: one edit, three places

### 5. Add a question at the end

```bash
printf '\nQuestion: when are the change windows?\n' >> ctx.md
```

Break it first: send the request before you rebuild it.

```bash
curl -s localhost:8091/completion -d @req.json | jq '.timings | {cache_n, prompt_n, prompt_ms}'
```

Look for: a perfect hit, and one token computed. `req.json` still holds the old prompt, so the server never got your
question. The counters report what the server received, not what you meant to send.

Now rebuild the request and send it:

```bash
jq -n --rawfile ctx ctx.md '{prompt: $ctx, n_predict: 1, cache_prompt: true}' > req.json
```

```bash
curl -s localhost:8091/completion -d @req.json | jq '.timings | {cache_n, prompt_n, prompt_ms}'
```

Look for: the cache still covers the context, and only the new question is computed.

### 6. Change one word about a third of the way down

The team moves its change window. Find the word first:

```bash
grep -n Tuesday ctx.md
```

```bash
grep -o -b Tuesday ctx.md
```

That's its offset in bytes. Compare it with the file's size:

```bash
wc -c ctx.md
```

The word sits about 30% of the way in. Predict how many tokens the server will reuse, then make the edit:

```bash
perl -pi -e 's/Tuesday and Thursday/Wednesday and Thursday/' ctx.md
```

```bash
jq -n --rawfile ctx ctx.md '{prompt: $ctx, n_predict: 1, cache_prompt: true}' > req.json
```

```bash
curl -s localhost:8091/completion -d @req.json | jq '.timings | {cache_n, prompt_n, prompt_ms}'
```

Look for: the tokens before `Wednesday` reused, and everything after it computed again, though that text didn't
change.

### 7. Add one word at the start

```bash
perl -pi -e 's/^/Note: / if $. == 1' ctx.md
```

```bash
head -1 ctx.md
```

```bash
jq -n --rawfile ctx ctx.md '{prompt: $ctx, n_predict: 1, cache_prompt: true}' > req.json
```

```bash
curl -s localhost:8091/completion -d @req.json | jq '.timings | {cache_n, prompt_n, prompt_ms}'
```

Look for: `cache_n` 0. One word, and the whole file is computed again.

### Think it through

1. The text after `Wednesday` didn't change, so why did the server compute all of it again instead of reusing it?
2. Your agent framework writes today's date and the user's name on the first line of every prompt, so what does
   that do to your cache hits, and where would you move them?

## Part 3: two prompts, one slot

### 8. A second team sends its request

Build a request from the original file, unedited:

```bash
jq -n --rawfile ctx team-context.md '{prompt: $ctx, n_predict: 1, cache_prompt: true}' > other.json
```

The one slot holds your edited `Note:` prompt. Predict `cache_n` for the other team's request, then send it:

```bash
curl -s localhost:8091/completion -d @other.json | jq '.timings | {cache_n, prompt_n, prompt_ms}'
```

And your own request again:

```bash
curl -s localhost:8091/completion -d @req.json | jq '.timings | {cache_n, prompt_n, prompt_ms}'
```

Look for: both came back from a cache, though one slot holds one prompt.

### 9. Find the second cache in the log

```bash
grep -E "prompt cache is enabled|saving prompt|restore took" server.log
```

Look for: a prompt cache in host memory, on by default. Each time the slot moved on to a new prompt, the server saved
the old one there, and it restored your two prompts from it.

### 10. Turn the second cache off, and watch them evict each other

In terminal 2, press Ctrl-C to stop the server, then start it again with the host-memory cache off.

**Terminal 2** (leave it running):

```bash
./llama-server -m model.gguf -c 16384 -np 1 -fa on -lv 4 --log-file server.log --port 8091 --cache-ram 0
```

Send your request, the other team's, then yours again:

```bash
curl -s localhost:8091/completion -d @req.json | jq '.timings | {cache_n, prompt_n, prompt_ms}'
```

```bash
curl -s localhost:8091/completion -d @other.json | jq '.timings | {cache_n, prompt_n, prompt_ms}'
```

```bash
curl -s localhost:8091/completion -d @req.json | jq '.timings | {cache_n, prompt_n, prompt_ms}'
```

Look for: `cache_n` 0 every time. The other team's prompt pushed yours out of the slot.

### 11. Give each prompt its own slot

In terminal 2, press Ctrl-C, then start the server with two slots.

**Terminal 2** (leave it running):

```bash
./llama-server -m model.gguf -c 16384 -np 2 -fa on -lv 4 --log-file server.log --port 8091 --cache-ram 0
```

Send the two requests in turns, twice. `id_slot` says which slot took each one:

```bash
curl -s localhost:8091/completion -d @req.json | jq '{id_slot, cache_n: .timings.cache_n, prompt_n: .timings.prompt_n}'
```

```bash
curl -s localhost:8091/completion -d @other.json | jq '{id_slot, cache_n: .timings.cache_n, prompt_n: .timings.prompt_n}'
```

```bash
curl -s localhost:8091/completion -d @req.json | jq '{id_slot, cache_n: .timings.cache_n, prompt_n: .timings.prompt_n}'
```

```bash
curl -s localhost:8091/completion -d @other.json | jq '{id_slot, cache_n: .timings.cache_n, prompt_n: .timings.prompt_n}'
```

Look for: each prompt goes back to its own slot and hits. How did the server choose?

```bash
grep "selected slot" server.log
```

Look for: `LCP similarity`, the longest common prefix. The server sends a request to the slot that already holds
the most of its prompt.

### Think it through

1. With the host-memory cache on, two prompts sharing one slot never missed, so what could that hide in a load
   test, and when would it stop hiding it?
2. Two slots worked because the server sent each prompt to the slot holding its prefix, so what would a load
   balancer in front of ten servers need to know to do the same?

## Measure it: five cases at 8,000 tokens

You did each case once, by hand, on a 1,200-token file. `make k2` sends the five cases to a fresh server with the
file repeated to 8,000 tokens: cold, the same again, a new question at the end, a word added at the start, and a
word changed halfway. First press Ctrl-C in terminal 2: the batch starts its own server, and two copies of the model
need twice the memory.

```bash
make k2
```

Then check your run against the reference run in `results/`:

```bash
make k2-compare
```

Look for: `same` on every token count, `yes` on every line of the pattern, and milliseconds that are
your machine's own.

The batch's server keeps the host-memory cache on, as llama-server does by default. When case 5 arrived, the slot
held case 4's prompt, which starts with `Note:`. Search the batch's log for where case 5's reuse came from:

```bash
grep -E "found better prompt|restore took" results/k2-server.log
```

Look for: one restore from the host-memory cache, just before case 5.

### Think it through

1. What would case 5 have reused if the batch's server had run with `--cache-ram 0`, and what does that tell you
   about reading a cache hit rate?
2. The token counts should match the reference exactly but the milliseconds won't, so which would you check after
   upgrading llama.cpp to make sure caching still works, and why?
