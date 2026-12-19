# Local agentic coding on 128 GB unified memory (DGX Spark class)

Seven large local LLMs, four realistic coding tasks, 86 hidden tests each, one
ASUS Ascent GX10 — **NVIDIA GB10, 128 GB unified memory**, the same chip and
memory configuration as the NVIDIA DGX Spark. Everything ran locally through
[opencode](https://opencode.ai), [Claude Code](https://claude.com/claude-code)
and [Oh My Pi](https://github.com/can1357/oh-my-pi) against endpoints on
`127.0.0.1` — no cloud API, no per-token cost. A fourth, purpose-built harness
was added later to test specific claims about the other three; see
[below](docs/harness.md#testing-that-theory-a-fourth-harness-written-to-check-one-claim).

Models: DeepSeek-V4-Flash, Laguna-S-2.1 (poolside), KAT-Coder-V2.5,
Qwen-AgentWorld-35B-A3B, Qwen3.6-27B, and — added later — NVIDIA
Nemotron-3.5-Lightning-30B-A3B and Qwen3.6-35B-A3B. Served with vLLM and a
llama.cpp-derived server.

This is the big-memory counterpart to
[local-agentic-coding-24gb](https://github.com/DG1001/local-agentic-coding-24gb),
which looked at seven small models on a 24 GB MacBook. The conclusions are
almost disjoint. On 24 GB the limiting factor was tooling — inference engines
breaking chat templates, KV cache blowing past the budget, system prompt size
pushing models off a cliff. On 128 GB almost none of that mattered: with
131,072-token context windows and millions of tokens of KV cache to spare, no
model here ran out of room, and four of the first five got at least 84 of 86
tests right. The two models added later scored markedly lower, and in both cases
the whole gap is one task graded all-or-nothing — worth reading before the
ranking is taken at face value.

What limits you here is **memory bandwidth**, and it decides which models are
worth running at all. And — the finding that surprised us most — **which agent
harness you point at the model changes not just how long it takes, but how many
tests pass.**

## The short version

### The original round: seven models, opencode, one run each

| Model | Type | Weights | Hidden tests | Wall clock | Tool calls | Own tests written |
|---|---|---|---|---|---|---|
| **DeepSeek-V4-Flash** | MoE | 88 GB | **86 / 86** | **25:49** | 57 | 73 |
| **Laguna-S-2.1** | MoE | 93 GB | **86 / 86** | 30:56 | 76 | 111 |
| **Qwen3.6-27B** | dense | 52 GB | **86 / 86** | **3:07:36** | 67 | 118 |
| KAT-Coder-V2.5-Dev | MoE | 65 GB | 84 / 86 | 25:59 | 169 | 79 |
| Qwen-AgentWorld-35B-A3B | MoE | 65 GB | 80 / 86 | 41:34 | 120 | 66 |
| **Qwen3.6-35B-A3B** (NVFP4) | MoE | 23 GB | **86 / 86** | **21:01** | 61 | 132 |
| **Qwen3.8-27B** (NVFP4 + MTP) | dense | 22 GB | **86 / 86** | >1:47 ‡ | 74 | 118 |
| Qwen3.6-35B-A3B (FP8) | MoE | 35 GB | 68 / 86 | 44:30 | 116 | 125 |
| Nemotron-3.5-Lightning-30B-A3B | MoE | 21 GB | 63–85 / 86 † | 36:29 | 220 | 54 |
| **Ornith-1.5-35B-A3B** (NVFP4) | MoE | 23 GB | **86 / 86** § | 1:09:00 | — | — |
| **Qwen3.8-Flash-Next** (Q3_K_XL) | MoE | 84 GB | **86 / 86** ¶ | **33:33** | — | 98 |
| GLM-5.3-Flash (IQ1_S) | MoE | 87 GB | 9 / 86 ‖ | 35:28 | 16 | — |
| **Ternary-Bonsai-2-27B** (PQ2_0) | dense | **7.2 GB** | **86 / 86** # | 2:51:23 | 184 | 113 |
| Kolibri-1 (FP8) | MoE | 79 GB | 85 / 86 ◊ | 33:07 | — | 70 |
| **Nemotron-3.5-Super-120B-A12B** (NVFP4 + DFlash) | MoE | 75 GB | **86 / 86** ※ | **15:59** | — | 68 |
| **Qwen4-35B-A3B** (FP8 + MTP) | MoE | 60 GB | **86 / 86** ◆ | 27:59 | — | 166 |
| **Mistral 5 Nano Preview** (MXFP4 + MTP) | MoE | 60 GB | **86 / 86** ◇ | 58:37 | — | 61 |
| **Muse Glimmer 1.5** (Q4_K_M + DFlash-2) | dense | 19 GB | **86 / 86** ✧ | **20:36** | — | 138 |

§ Added later, not part of the original round. Two opencode runs: 69/86 and
86/86. The 69 was `t2-refactor` scoring zero because the rewrite dropped one
function and the hidden suite could not import it — the model's own tests
passed. Tool-call and own-test columns are blank because opencode's transcript
markers changed since the earlier runs; counting them the old way would have
produced numbers that are not comparable.

‡ `t3-neubau` ran into the 90-minute cap with the work already finished — the
hidden suite passed 33/33 against what was on disk. That wall clock is a floor,
not a measurement, so the total is not comparable with the other rows.

¶ Added later. **The first model here to score 86/86 on two consecutive runs**
— 33:33 and 38:24, no task losing a point in either. It is also the first run
on llama.cpp rather than vLLM: `llama-server`, `-c 65536 -ngl 99 --parallel 1
--no-mmap --jinja`. Architecture support (`qwen4exp`) landed days before the
run; before that the checkpoint sat on disk unloadable.

‖ **All nine points are the untouched seed's own score.** Run the hidden suite
against `t1-debug` before any model touches it and it passes 9 of 15; the other
three seeds score zero. GLM-5.3-Flash's contribution across all four tasks is
therefore **nothing at all**, and the row is not a verdict on the model but a
record of a configuration that did not work. See the GLM section below.

# Added later, and the smallest model here to reach a full score — by a wide
margin. It is Qwen3.8-27B with every language weight stored as {−1, 0, +1} at
2.13 bits, so the row above it at 22 GB NVFP4 is **the same base model at a
different compression**, and both score 86/86. Needs a fork
([PrismML-Eng/llama.cpp](https://github.com/PrismML-Eng/llama.cpp), branch
`prism`): mainline knows `TQ1_0`/`TQ2_0` but not the `PTQ1_0`/`PQ2_0` packings.
184 tool calls, none malformed, which that fork's own known-issues page lists as
open. The wall clock is the catch — 171 minutes against Ornith's 28 at a
comparable 23.6 tok/s, because the time goes into reasoning between turns rather
than into writing. It also shows a limit of finding 1: 7.2 GB permits ~38 tok/s
at 273 GB/s and it reaches 62 % of that, because ternary weights must be
unpacked and rotated at runtime. **Smaller stops being faster once the format
costs enough to decode.**

◊ Added later: Aleph Alpha's German/English model, released 3 October 2026
under Apache 2.0. Two opencode runs, 85/86 and 84/86; every lost point is in
`t3-neubau` and no failing test repeats between the runs. Tool calls were
counted from opencode's session database rather than from transcript markers,
so they are in `results/measurements.json` but not in this column. See [Kolibri-1](#kolibri-1-a-german-open-weight-model)
below.

※ Added later: NVIDIA's 120B hybrid Mamba/attention mixture-of-experts model
with 12B active, released 12 October 2026. Two opencode runs, 69/86 and 86/86 —
the same pair Ornith produced, and again the zero is `t2-refactor`: the model
announced a fix for a circular import it had just introduced, then ended its
turn without making it. **15:59 is the fastest perfect run in this collection**,
at 20.6 end-to-end tokens per second, about a third of the previous holder's.
Tool calls were counted from opencode's session database, as for Kolibri-1. See
[Nemotron-3.5-Super](#nemotron-35-super-the-fastest-perfect-run-at-a-third-of-the-speed) below.

◆ Added later: Alibaba's multimodal mixture-of-experts, 3B active, released
4 December 2026 under Apache 2.0. Two opencode runs, 86/86 in 27:59 and 20:12,
reasoning off. Tool calls were counted from opencode's session database, as for
Kolibri-1. See [December 2026](#december-2026-three-more-models-all-perfect-twice) below.

◇ Added later: Mistral's 95B mixture-of-experts preview, 6.7B active, released
17 December 2026. Its reasoning cannot be switched off. Two runs, both 86/86:
58:37 on the published MXFP4 file, and 84:14 on a local Q8_0 requantisation
that decodes faster. The second run was slower because the model reviewed its
finished `t3-neubau` with two sub-agents it started by itself.

✧ Added later: Meta's **dense** 30B, released 18 December 2026 under Apache 2.0.
Two runs, 86/86 in 20:36 and 20:43, and 67/67 on t5-wiki in 8:29. Dense means
19 GB read per token and about 11.5 tok/s on its own. The 3 GB draft model Meta
ships roughly doubles that in the throughput test, and on the benchmark it is
as fast as the mixture-of-experts models.

† **Not a typo, and the most important number in this table.** Nemotron has
since been run **thirteen** times on the identical tasks, scoring anywhere from
47 to 85 — a 38-point spread, **wider than the whole field above**, every other
row of which is a single run. A second model repeated twice swung a full task
(16/17 to 0/17) between consecutive runs. Details in [one run is not a
measurement](docs/variance.md#one-run-is-not-a-measurement). Read the ranking accordingly: it
separates "solves this class of task" from "does not", and nothing finer.

Three models scored perfectly. The interesting column is wall clock: the dense
27B needed **7.3× longer than DeepSeek** for the exact same result. That gap is
not a software problem and it is not tunable. See below.

### The same model at two precisions

Qwen3.6-35B-A3B is the one model here measured twice at different precision
under the same harness, and the result is a warning rather than a finding:

| | Hidden tests | Wall clock | Generation |
|---|---|---|---|
| FP8 (35 GB) | 68 / 86 | 44:30 | 50.0 tok/s |
| **NVFP4 (23 GB)** | **86 / 86** | **21:01** | 78.3 tok/s |

The more aggressively quantized build scores *higher* and runs twice as fast.
That does not make 4 bits better than 8. **The entire difference is one task**,
`t2-refactor`, of which this model has now produced **0, 16, 0 and 17** across
four runs. The FP8 run drew a zero and this one a seventeen. Two single runs,
one confound removed, and the number still says nothing about precision — which
is the whole argument of [one run is not a
measurement](docs/variance.md#one-run-is-not-a-measurement) in one table.

What the pair does support is the throughput claim: 1.57× from halving the
bytes per weight, measured on identical hardware and software.

### What a score costs in speed

![Score against throughput](docs/charts/tradeoff.svg)

Everything above is in this one picture: score up, throughput right, and a
vertical bar wherever the same configuration was run more than once.

**Qwen3.6-35B-A3B at NVFP4 holds both ends: 86/86 in 21:01, at 57.9 end-to-end
tokens per second.** DeepSeek needs
25:49 at 16.5 tok/s, Laguna 30:56 at 19.5, and it is three times further right
than either. Nemotron-3.5-Super, added later, finished a perfect run sooner
still, in 15:59 at 20.6 tok/s, so it sits on the left of this chart with the
slow models. **Throughput and wall clock are different axes:** a model that
needs fewer tokens to finish can be slow per token and still be first. See
[Nemotron-3.5-Super](#nemotron-35-super-the-fastest-perfect-run-at-a-third-of-the-speed).

> **This replaces an earlier reading of the same chart.** Before that run, the
> four configurations at 86/86 all sat at 19.5 tok/s or below, and this section
> said nothing faster had ever reached full marks — that past some point the
> trade becomes speed against knowing what you will get. One run moved the
> frontier by a factor of three and the sentence did not survive it. A boundary
> drawn through the fastest point you happen to have measured is a statement
> about your sample, not about the machine.

What does survive is the shape of the bars. Nemotron with DSpark is the fastest
configuration on the chart and has scored anywhere from 47 to 85 across eleven
runs — that tall bar is not an error bar, it is eleven actual results. The same
Qwen3.6-35B-A3B that reached 86 also produced 64 and 67 on two earlier runs.
**Being fast does not cost you points; it does not buy you consistency
either.** The vertical extent of a bar, not its position, is what should decide
whether you would rely on a configuration.

Two models added later sit at the ends of this picture. Qwen3.8-Flash-Next is
the only point here whose repeated runs land on the same value — two runs, 86
both times, at 23.7 end-to-end tokens per second. **GLM-5.3-Flash is
deliberately not plotted:** its 9 is the score of the untouched seed, so
placing it on a score axis would assert something the measurement does not
support.

Two pairs added in December 2026 also sit on 86. Qwen4-35B-A3B at 30.1 tok/s
and Muse Glimmer 1.5 at 22.2 both finished t1–t4 in about twenty minutes
(27:59 and 20:12, 20:36 and 20:43), and Glimmer is a dense model sitting among
the slow ones on this axis. Mistral 5 Nano Preview is not plotted: its weights
were deleted before throughput.py was run on it, and a number from another
method does not belong on this axis. See [December 2026](#december-2026-three-more-models-all-perfect-twice).

## Hardware

- ASUS Ascent GX10 — NVIDIA GB10, 128 GB unified LPDDR5X (121 GiB usable),
  arm64, Ubuntu 24.04.4
- ~273 GB/s memory bandwidth (vendor spec, not measured here)
- vLLM 0.26.0 in Docker for six models, 0.27.1 for the DSpark measurement,
  0.29.0 with the `aleph-alpha-inference` plugin for Kolibri-1, a 0.32 nightly
  for Nemotron-3.5-Super;
  `ds4-server` (llama.cpp-derived,
  from [DeepSeek-v4-Flash-One-DGX-Spark](https://github.com/MiaAI-Lab/DeepSeek-v4-Flash-One-DGX-Spark))
  for DeepSeek
- opencode 1.18.14, Claude Code 2.1.226 and Oh My Pi 17.2.12 as agent harnesses,
  plus a purpose-built Java harness for one follow-up question

Comparable hardware: the NVIDIA DGX Spark uses the same GB10 superchip and the
same 128 GB unified LPDDR5X, so the bandwidth findings below transfer directly.
Nothing here depends on the ASUS badge.

Only one model runs at a time — DeepSeek alone occupies ~113 GiB. The
[`tools/model-switch`](tools/model-switch) script in this repo stops whatever
is running before starting the next one.

## The four findings

Each is a link to the evidence, not a summary that stands alone.

### 1. Bandwidth decides which models are worth running

A dense model streams every weight for every token; a mixture-of-experts streams
only the active ones. On this machine that is a 27× spread between the fastest
and slowest model measured, and **no software fixes it** — the dense 27B runs at
84% of what 273 GB/s physically allows.

Quantization is the second lever and it is nearly as large: among models that
activate ~3B parameters, NVFP4 reads 78.7 tok/s where BF16 reads 30.8.
Speculative decoding is the third, worth another 1.5×. A dense model with a
well-matched draft model is the one exception measured so far: Muse Glimmer
1.5 (30B dense, 19 GB) reads 11.5 tok/s alone and 21.8 with its draft model,
and matched the mixture-of-experts models on wall clock. See
[December 2026](#december-2026-three-more-models-all-perfect-twice).

![Throughput by model](docs/charts/throughput.svg)

→ [**Speed on this machine**](docs/speed.md) — the arithmetic, the
method, what quantization and speculative decoding are each worth, and a
correction to an earlier version of this table.

### 2. One run is not a measurement — and this is the big one

Every row of the summary table is a single run. Two models have since been run
repeatedly: Nemotron thirteen times, Qwen3.6-35B-A3B twice. **Nemotron's thirteen
runs span 38 points. The seven different models span 23.** Qwen's two runs
disagree by a whole task.

![Score spread across repeated runs](docs/charts/variance.svg)

The ranking above therefore separates "solves this class of task" from "does
not", and nothing finer. Three separate explanations were offered for one of
those low scores before repetition showed all three were wrong.

→ [**One run is not a measurement**](docs/variance.md) — the three explanations,
why each failed, and what in this repo is *not* affected by it.

### 3. The loop decides whether you get what the model can do

Same model, same tasks, same limits — swapping opencode for Oh My Pi recovers
seven points across three named defects. Claude Code scores 9/86 on a
65K-context model because its own baseline footprint will not fit, and every
task dies in compaction thrashing.

There is a popular version of this: that the fastest way to improve an agent is
a better loop rather than a better model. The measurements here support it and
then narrow it. **Every harness win in this repo is the removal of a total
failure** — a turn that ended without acting, a compaction that discarded
finished work, a turn budget that cut mid-task, a four-token answer accepted as
a completed run. None of them made a good run better; each stopped a good run
from being thrown away.

And the one deliberate attempt to *add* points with a better loop measured
nothing. Asking the model to walk the task statement before finishing produced
**no further tool call at all in four of six cases** — it confirmed its own
requirements in prose, once while a broken import sat in the file. A model that
believes it is finished will say so when asked; checking needs an observation,
not a question.

→ [**What the harness is actually worth**](docs/harness.md#what-the-harness-is-actually-worth)
— the four failures it removed, the one improvement it did not deliver, and a
purpose-built Java harness written to test a claim.

### 4. Green tests are not acceptance

Every model ran `pytest` in every task. It told us nothing. Three models failed
the same task in three different ways, each with a green self-written suite,
each by building something that works instead of what was specified. One wrote
125 passing tests and scored 68/86.

![Hidden tests passed per task](docs/charts/hidden-tests.svg)

→ [**The benchmark and what it found**](docs/benchmark.md) — task design, per-task
results, and the three defects in detail.

## Two GGUF models on llama.cpp

Everything above ran on vLLM. These two ran on `llama-server`, both at 65,536
context, `--parallel 1 --no-mmap --jinja`, both far larger on disk than
anything in the original round — and they landed at opposite ends of the
result.

| | Qwen3.8-Flash-Next | GLM-5.3-Flash |
|---|---|---|
| Architecture | MoE, 125B total / 6B active | MoE, 177B total |
| Quantisation | Unsloth UD-Q3_K_XL, 84 GB | Unsloth UD-IQ1_S, 87 GB |
| Generation | 29.0 tok/s | 18.8 tok/s |
| End-to-end (16.8k in) | 23.7 tok/s | 17.7 tok/s |
| Hidden tests | **86 / 86**, twice | 9 / 86 — the seed's own score |
| Wall clock | 33:33 and 38:24 | 35:28 |

### Qwen3.8-Flash-Next: the first model to repeat a perfect score

Two consecutive opencode runs, 86/86 both times. That has not happened before
in this collection. Ornith needed two attempts (69, then 86); Qwen3.6-35B-A3B
produced 64 and 67 before its 86; Nemotron has scored anywhere from 47 to 85
across thirteen runs. **The variation here is wall clock only** — and almost
all of it sits in one task, `t3-neubau`, at 779 s against 1319 s.

It is not the fastest perfect run: Qwen3.6-35B-A3B at NVFP4 did 21:01 at 57.9
end-to-end tokens per second, and Nemotron-3.5-Super, added later, 15:59. But at 29.0 tok/s it beats
Laguna's 30:56 while scoring the same, and it does it as a 6B-active model
read from a 3-bit GGUF.

**Two runs are not a distribution.** The model that looks most consistent here
is the one with the fewest runs behind it, which is exactly the trap
[one run is not a measurement](docs/variance.md#one-run-is-not-a-measurement)
describes. Read the pair as "did not fall over twice", not as "reliable".

### GLM-5.3-Flash: a model that does not drive the loop

Under opencode it scored 9/86, and the transcripts say why the number is not
about coding ability:

| Task | Wall clock | Hidden | Tool lines | Transcript |
|---|---|---|---|---|
| t1-debug | 504 s | 9/15 | 3 | 683 B |
| t2-refactor | 569 s | 0/17 | 6 | 1,137 B |
| t3-neubau | 513 s | 0/33 | 0 | 35 B — the banner, nothing else |
| t4-feature | 542 s | 0/21 | 7 | 505 B |

It reads a few files and stops. No edit, no test run, exit code 0 every time.

**The nine points are not its own.** The `t1-debug` seed passes 9 of its 15
hidden tests before any model touches it — the task is to find the remaining
bugs. The other three seeds score zero, two of them because the hidden suite
cannot even import what is there. So the row totals the seed and nothing else.

**What was ruled out.** No error in the opencode log during the window, none
in the llama.cpp log. A single tool-call request sent by hand against the same
server returns a well-formed `tool_calls` block after 43 tokens, so tool
calling works. One hypothesis fitted the suspiciously uniform 504–569 s
exactly — 8,192 output tokens at 18.8 tok/s is 436 s, so the model might have
been spending its whole output budget on reasoning — and that hand-sent
request refuted it: 43 completion tokens, 102 characters of reasoning.

Most of all: **the same engine, the same flags and the same harness produced
86/86 with Qwen3.8-Flash-Next an hour later.** That removes the loop, the
server and the machine from the list of suspects.

A second harness separates model from loop, so GLM was run again under the
Hermes agent, same tasks, `--max-turns 80`. It failed in the opposite manner:
instead of stopping after five minutes it ground on until the 90-minute cap cut
it off (exit 124), against 158 s for Qwen3.8-Flash on the same task. **And it
finished at 9/15 — the seed's score again.** Ninety minutes of work, nothing
the hidden suite can see. Two harnesses, two opposite failure modes, the same
zero contribution.

**So this row is a finding about a configuration, not a ranking of a model.**
Something about this build, this quantisation or this chat template does not
survive contact with an agent loop. IQ1_S is an aggressive quantisation and
the obvious suspect, but nothing here tests that — a run at a larger
quantisation would, and has not been done. Until then, 9/86 means "did not
work here", and that is all it means.

## Kolibri-1: a German open-weight model

Aleph Alpha released Kolibri-1 on 3 October 2026 under Apache 2.0: a
German/English mixture-of-experts model, 78.1B parameters of which 3.46B are
active per token, 384 experts per layer plus one shared, and four
sliding-window attention layers for every global one. It ships as FP8 and needs
a vendor plugin for vLLM.

| | Run 1 | Run 2 |
|---|---|---|
| Hidden tests, t1–t4 | 85 / 86 | 84 / 86 |
| Wall clock, t1–t4 | 33:07 | 32:28 |
| Points lost | `t3-neubau`: a raw `KeyError` for an unknown column | `t3-neubau`: `!=` and string comparisons in `WO` rejected |
| Tool calls, t1–t4 | 110, none malformed | 147, none malformed |
| t5-wiki (opencode) | 62 / 67 in 23:06 | 60 / 67 in 21:54 |
| t5-wiki (Java harness, 80 turns) | 30 / 67 — turn limit, `cli.py` never written | |

**Close to Qwen3.8-Flash-Next and not quite there.** Same size class on disk
(79 GB against 84), the same wall clock, one or two points short on t1–t4. The
points it loses do not repeat: no failing test appears in both runs, neither on
t1–t4 nor on t5. That reads as carelessness at the edges of a spec rather than
a gap in what the model can do, and two runs are too few to say more.

**It thinks a lot by default.** With nothing in the request, the chat template
selects reasoning effort `high`, and that is how it was measured, because that
is what a client gets that sends nothing. In run 1, 63 % of all generated tokens
across t1–t4 were reasoning (52,829 against 30,523 visible). The reasoning
parser separated them cleanly; nothing leaked into the answers.

**Slower than its active parameter count suggests.** 48.9 tok/s generating,
46.4 end-to-end at 16.8k input — the sliding-window layers make prefill nearly
free. But the ~3B-active models at NVFP4 here run at 78. vLLM picked its Triton
kernel for the FP8 experts; whether the kernel or the format accounts for the
gap was not tested.

**Running it.** The plugin (`aleph-alpha-inference` 1.0.0) is pure Python and
pins vLLM 0.29.x, so it went into the existing `vllm/vllm-openai:v0.29.0-aarch64`
image with `pip install --no-deps` instead of the vendor's container. Flags:
`--kv-cache-dtype fp8 --reasoning-parser kolibri1 --tool-call-parser kolibri1
--enable-auto-tool-choice --max-model-len 131072 --gpu-memory-utilization 0.85`.
Loading takes about nine minutes; 2.8 million tokens of KV cache remain at
131,072 context. At 79 GB of weights, nothing else fits beside it.

The vendor's own multi-turn function-calling score (BFCL v3) is 39.8, the
number that looked most worrying before the run. Across 257 tool calls in two
runs, not one was malformed.

Under the Java harness, t5-wiki ran into the 80-turn limit at 30/67 with the
markup module still being reworked; see [t5-wiki](docs/benchmark.md#t5-wiki-a-task-that-separates).

## Nemotron-3.5-Super: the fastest perfect run, at a third of the speed

NVIDIA released Nemotron-3.5-Super-VL-120B-A12B on 12 October 2026 under the
OpenMDW-1.1 licence. It is a hybrid of Mamba-2 and attention layers with
mixture-of-experts feed-forward blocks: 120B parameters, 12B of them active
per token, plus a vision encoder that was not tested here. The NVFP4 checkpoint
is 75 GB. NVIDIA also ships a 1.3 GB draft model for speculative decoding
(DFlash) and recommends it specifically for DGX Spark.

| | Run 1 | Run 2 |
|---|---|---|
| Hidden tests, t1–t4 | 69 / 86 | **86 / 86** |
| Wall clock, t1–t4 | 12:45 | **15:59** |
| Points lost | `t2-refactor`: turn ended mid-fix, package left with a circular import | none |
| Tool calls, t1–t4 | 84, none failed | 105, two failed edits, none malformed |
| Output tokens, t1–t4 | 24,318 | 26,806 |
| t5-wiki (opencode) | **67 / 67** in 8:51 | **67 / 67** in 10:39 |

**The zero is a stop, not a wrong answer.** In run 1 the model's rewrite for
`t2-refactor` introduced a circular import. Its own reply diagnosed the problem
correctly and ended with "Let me rewrite both files properly". Then the turn
ended. The package no longer imported, so the hidden suite failed at
collection, and the task scored 0 rather than losing a few tests. A separate
repeat of just that task on the same server scored 17/17 in 2:48.
`t2-refactor` has now zeroed four different models in this collection.

**Fastest perfect run, at a third of the speed.** Run 2 finished t1–t4 in
15:59, against 21:01 for Qwen3.6-35B-A3B at NVFP4. That model generates at
78.3 tok/s; this one at 25.4. The difference is how much it writes: 26,806
output tokens and 105 tool calls across the four tasks. On t5-wiki it scored
67/67 twice in about ten minutes, with 17,050 and 22,071 output tokens.
Kolibri-1 scored 62/67 there in 23:06 with 28,648 visible tokens plus 26,463
of reasoning.

That comparison is partly one of settings. Reasoning was off here, as for every
vLLM model in the original round (`--default-chat-template-kwargs
'{"enable_thinking": false}'`). Kolibri-1 was measured with its vendor default,
reasoning on. What the comparison does show is that this model finishes the
work without reasoning tokens and without losing points for it.

**Speculative decoding pays off more in agent work than in the throughput
test.**

| | Generation | End-to-end (16.8k in) |
|---|---|---|
| Without speculation | 18.2 tok/s | 18.1 tok/s |
| DFlash, 7 draft tokens | 25.4 tok/s | 20.6 tok/s |

On the prose prompt of the throughput test, the draft model's guesses were
accepted for 2.4 to 2.6 tokens on average out of 7. During the benchmark runs
the median was 5.7 and 6.1. Code edits repeat text the model has just read,
and a small draft model guesses that well. vLLM reported stretches of up to
71 tok/s. The table above therefore understates the speed in this kind of work.

**Running it.** The model card names a vLLM nightly build
(`nightly-3f1bcfd82bb2e93fcd364fc7a5491718453a77e2`, 0.32.0rc1), and that is
what ran. Flags: `--trust-remote-code --speculative-config
'{"method":"dflash","model":"<draft>","num_speculative_tokens":7}'
--mamba-backend flashinfer --mamba-cache-mode align --max-num-batched-tokens
8192 --enable-prefix-caching --reasoning-parser nemotron_v3 --tool-call-parser
qwen3_coder --kv-cache-dtype fp8 --max-model-len 131072`.

Loading takes about fifteen minutes: 88 weight shards, then CUDA graph capture
for both models and FlashInfer autotuning. Any watchdog that restarts a server
which does not answer within a few minutes will kill it mid-load. At
`--gpu-memory-utilization 0.85` (run 1), about 1 GB of system memory stayed
free and 8 GB sat in swap. At 0.75 (run 2), 389,000 tokens of KV cache remain
with the draft model loaded, enough for nearly three full 131,072-token contexts.

## December 2026: three more models, all perfect twice

Three models released within two weeks went through the same four tasks under
opencode 2.x, twice each. All six runs scored 86/86, so the suite cannot say
which of them is best at this kind of work (see the limitations below).
What separates them is wall clock, how many tokens they write, and how they
spend them.

| | Qwen4-35B-A3B | Mistral 5 Nano Preview | Muse Glimmer 1.5 |
|---|---|---|---|
| Released | 4 Dec, Alibaba, Apache 2.0 | 17 Dec, preview, Mistral's own licence | 18 Dec, Meta, Apache 2.0 |
| Type | MoE, 35B / 3B active | MoE, 95B / 6.7B active | **dense**, 30B |
| Weights | FP8, 60 GB | MXFP4 experts + BF16, 60 GB | Q4_K_M, 19 GB + 3 GB draft model |
| Engine | vLLM, MTP (3 tokens) | llama.cpp, MTP (2 tokens) | llama.cpp, DFlash-2 (15 tokens) |
| Reasoning | off | on, cannot be disabled | on, default `xhigh` |
| Run 1, t1–t4 | 86 / 86 in 27:59 | 86 / 86 in 58:37 | 86 / 86 in **20:36** |
| Run 2, t1–t4 | 86 / 86 in 20:12 | 86 / 86 in 84:14 (Q8_0, no MTP) | 86 / 86 in **20:43** |
| Output tokens, t1–t4 | 68,209 / 49,678 | 82,766 / 162,055 | **44,618 / 43,791** |
| Tool calls, t1–t4 | 164 / 150 | 116 / 207 | 89 / 79 |
| Generation / end-to-end | 30.8 / 30.1 tok/s | not measured | 21.8 / 22.2 tok/s |
| t5-wiki | not run | not run | **67 / 67** in 8:29 |

Output tokens and tool calls come from opencode's session database
(`tools/opencode-counts.py`), sub-agents included. llama.cpp reports reasoning
inside the output tokens, so the Mistral and Glimmer columns include it; Qwen4
did not reason.

### Muse Glimmer 1.5: a dense model as fast as the mixture-of-experts

[Finding 1](#1-bandwidth-decides-which-models-are-worth-running) says a dense
model loses on this machine, and without help Glimmer confirms it. At Q4_K_M it
reads 19 GB of weights for every token, which caps it near 14 tok/s at
273 GB/s. It reaches 11.5, about 80 % of that.

Meta ships a 2.8B draft model for it (DFlash-2), which proposes up to 15
tokens at a time for the large model to check in one pass. With it,
throughput.py reads 21.8 tok/s generating and 22.2 end-to-end. On a short code
prompt it reached 41 tok/s, against 17 on prose. Agent work is mostly code and
edits that repeat text the model has just read. In run 1, 80 % of all
generated tokens came from accepted drafts, and the server averaged 43 tok/s
while generating, twice the throughput.py figure.

The second half of the result is how little it writes. Glimmer used about
44,000 output tokens for t1–t4, reasoning at `xhigh` included. Qwen4-35B-A3B
used 50,000–68,000 without reasoning at all, and Mistral 5 Nano 83,000 and
162,000. The two runs finished seven seconds apart, 20:36 and 20:43, the
closest pair of repeated wall clocks in this collection. Per task they differ
more (t2 took 200 s and 344 s, t4 319 s and 229 s) and cancel out. On t5-wiki it
scored 67/67 in 8:29. Nemotron-3.5-Super needed 8:51 and 10:39 there, and
Kolibri-1 scored 62/67 in 23:06.

Two cautions. Meta's model card claims a third of Qwen4's tokens per task
(66K against 205K, both at `xhigh`, measured by Artificial Analysis). Here the
gap is 10–35 %, with Qwen4 not reasoning at all. And the weights tested are ggml-org's Q4_K_M
conversion from BF16, not Meta's own NVFP4 checkpoint, which was trained for
4-bit inference and targets vLLM. That path was not tried.

**Running it.** llama.cpp master from 18 December or later (support for the
1.5 vision encoder arrived in #35153), with the GGUF, draft model and projector
from `ggml-org/Muse-Glimmer-1.5-30B-GGUF`:

```bash
llama-server -m Muse-Glimmer-1.5-30B-Q4_K_M.gguf \
  --mmproj mmproj-Muse-Glimmer-1.5-30B-Q8_0.gguf \
  -c 131072 -ngl 99 --parallel 1 --load-mode none --jinja \
  --temp 1.0 --top-p 0.95 --top-k 64 \
  --spec-type draft-dflash2 -md dflash-Muse-Glimmer-1.5-30B-Q8_0.gguf \
  -ngld 99 --spec-draft-n-max 15
```

The draft model was trained on blocks of 16 tokens. llama.cpp caps
`--spec-draft-n-max` at 15 and says so in the log. About 25 GB stay resident
with a 131,072-token context. The same configuration is the `glimmer` profile
in `tools/model-switch`.

### Qwen4-35B-A3B: perfect twice, without thinking

Alibaba's multimodal mixture-of-experts ran on vLLM from a dedicated image tag
(`vllm/vllm-openai:qwen4`), because older releases do not know the
architecture. It thinks only when a request asks for a reasoning effort, and
opencode sends none, so both runs are reasoning-off. Both scored 86/86, in 27:59
and 20:12. As with Qwen3.8-Flash-Next the spread is all wall clock, and it runs
in both directions: t1 took 83 s and then 211 s, t3 889 s and then 669 s. It made
the most tool calls of the three, 164 and 150, and wrote 166 tests of its own
in each run.

Its throughput is lower than its size suggests: 30.8 tok/s generating, with
MTP, against 50.0 for Qwen3.6-35B-A3B at FP8 with a similar number of active
parameters. The cause was not investigated. The model is resident at about
70 GiB, including an n-gram embedding table, and needs
`--gpu-memory-utilization` of at least 0.59 before any KV cache. The profile is
`qwen4moe` in `tools/model-switch`.

### Mistral 5 Nano Preview: what the shared weights cost

Mistral's preview is the largest of the three: 95B parameters, 6.7B active,
512 experts of which ten run per token, plus a shared expert, sparse attention
and a built-in MTP head. ggml-org's GGUF keeps the experts in MXFP4, as Mistral
ships them, and everything else in BF16. That remainder of about 8 GB is read
in full for every token, while only 10 of 512 experts are. At 273 GB/s that
alone caps decoding near 30 tok/s, and the published file reached 22.2
without speculation.

Requantising only that remainder to Q8_0 helped. The experts were copied
unchanged, and a handful of small, precision-sensitive tensors kept their
original type. The result is 55 GB and decodes at 36.2 tok/s. Built-in MTP then
helped on code (39–42 tok/s) but cost more on prose (26–33).
All Mistral speeds here come from a simpler method than throughput.py: greedy
decoding, short prompts, reasoning effort low. The weights were deleted before throughput.py was run,
so the model is not on the throughput and trade-off charts.

Run 1 (published MXFP4 file, MTP 2) took 58:37. Run 2 (Q8_0, no MTP) was
20–30 % faster on t1, t2 and t4, matching the faster decoding, and still took
84:14 overall. On t3-neubau its own 39 tests passed after the first pytest. The
model then started two sub-agents on its own, one to check the work against
the task and one for a final review. The task took 56:32, 77 turns and 107,525
output tokens. The score did not change. **The faster configuration produced the slower
run, because the model chose to do more work.**

**Running it.** llama.cpp master from 18 December (model support and built-in
MTP landed that week). This build no longer accepts `--no-mmap`; it was
replaced by `--load-mode none`. Reasoning cannot be switched off; the effort
defaults to `high`.

### Also here

→ [**Running these models**](docs/operations.md) — vLLM flags that cost real
debugging time, and three configuration traps that all fail mid-task.

## Limitations

Read the numbers with these in mind:

- **One run per model per task — and that is now the headline limitation, not
  a footnote.** The only model run three times spread 22 points across those
  runs, wider than first-to-last in the summary table. See [one run is not a
  measurement](docs/variance.md#one-run-is-not-a-measurement). Treat "these solve this class of
  task, those do not" as the finding; treat every ordering finer than that as
  unsupported.
- **The suite is too easy at the top.** Three of seven models scored perfectly.
  A benchmark where the top is crowded measures nothing at the top. The two
  later models did produce spread — but almost all of it comes from one
  all-or-nothing import in one task, which is spread from grading mechanics, not
  from difficulty. By December 2026 twelve configurations had reached 86/86,
  and the three models added then scored it on all six of their runs.
- **Qwen3.6-35B-A3B ran once, under opencode only.** It and
  Nemotron-3.5-Lightning were added months after the original five, on the same
  tasks and the same 131,072-context configuration. Nemotron has since been run
  through the Java harness as well (64 / 86 against 63 / 86 — one point apart on
  the total, every task different underneath); Qwen3.6-35B-A3B has no second
  harness, so treat its 68 / 86 as a number about that pairing.
- **A one-run-per-pairing benchmark hides more movement than the totals show.**
  The first two Nemotron runs differ by a single point and disagree on all four
  tasks, including *which* five points `t4` loses; the third differs from both by
  21 points. Where this repo reports a gap, assume noise unless a named defect is
  attached to it.
- **Four tasks, one language, one domain.** All Python, all small self-contained
  repos, all with fully specified signatures. Nothing here says anything about
  large unfamiliar codebases, other languages, or ambiguous requirements.
- **The 5090 section is arithmetic**, not measurement.
- **Quantization differs across models** (GGUF IQ2_XXS-based mixed for
  DeepSeek, NVFP4 for Laguna, BF16 for the three Qwen-family models). This is
  a comparison of *usable local setups*, not of model weights under equal
  conditions. One model has since been measured at two precisions —
  Qwen3.6-35B-A3B at FP8 and NVFP4 — and scored in the same band while running
  1.57× faster. That is one data point on one model, not a general result.
- **Bandwidth figure is vendor spec**, not independently measured.
- **The harness comparison is one run per pairing.** Oh My Pi covers four
  models, Claude Code only Laguna (at 65K context — it never got far enough to
  be worth extending). Seven recovered points across three distinct defects is
  a pattern, not a proof; a second run per pairing could move any single number.
- **The Java harness ran once per model, on two of the original five.** It answers a
  single question — was the `t3` failure a harness behaviour — and answers it
  clearly, because the failure mode was specific and the fix targeted it
  directly. Both models reaching 86/86 makes the parity harder to dismiss as
  luck, but it is still two runs. It is not evidence that it would hold up on
  harder work, on the other three models, or on anything resembling a real
  codebase. It was written to test a claim, not to be used.
- **Qwen3.6-27B was deliberately skipped in the Oh My Pi round.** At 4.5 tok/s
  it took 187 minutes under opencode; at Oh My Pi's 2–3× that is over ten hours
  for a model already shown to be impractical here. An omission, not a gap in
  the data.

## Layout

```
README.md                 the four findings, with the charts
docs/                     also published at
                          dg1001.github.io/local-agentic-coding-128gb
  index.md                the four findings, with the charts
  speed.md                bandwidth, throughput method, quantization, DSpark
  variance.md             why one run per model is not enough
  benchmark.md            task design, per-task results, the named defects
  harness.md              opencode vs Oh My Pi vs Claude Code vs the Java
                          harness vs DeepSeek Harness
  operations.md           vLLM flags and configuration traps
  charts/                 four charts, regenerated by tools/charts.py from results/
bench/
  run.sh                  runs all four tasks for one model, then grades
  run-claude-code.sh      same four tasks, Claude Code as the harness
  run-omp.sh              same four tasks, Oh My Pi as the harness
  run-java.sh             same four tasks, the purpose-built Java harness
                          (github.com/DG1001/jaja)
  run-dsh.sh              same four tasks, DeepSeek Harness as the harness
  run-hermes.sh           same four tasks, Hermes Agent as the harness
  bereit.sh               engine liveness check, sourced by every runner:
                          vLLM wedges, and a wedged engine reads as a slow model
  tasks/<task>/
    task.md               the prompt handed to the agent, verbatim
    seed/                 starting repository (absent for t3-neubau)
    test_bench.py         hidden grading suite — never visible to the model
results/
  measurements.json       opencode runs, machine-readable
  omp-measurements.json   Oh My Pi runs, machine-readable
  throughput.json         tokens/s for every model, one method, with the method
  variance.json           every repeated run of the same model
  java-measurements.json  purpose-built-harness runs, machine-readable
  dsh-measurements.json   DeepSeek Harness runs, with the two discarded
                          attempts and why they were discarded
  logs/                   per-model, per-harness timeline of each run
                          (including all three Nemotron runs)
tools/
  model-switch            starts exactly one model, stops the others
  charts.py               regenerates docs/charts/*.svg from results/*.json
  throughput.py           the throughput method, previously prose only
  zuege.py                turn economy of a Java-harness run, from its log
  opencode-counts.py      tool calls, turns and tokens per task, read from
                          opencode 2.x's session database
  pruefe-seeds.sh         checks the published task seeds still match the
                          working copy the runs are measured from
  cc-local                launches Claude Code against a local model
configs/
  opencode.json           the seven providers as configured
  omp-models.yml          the models for Oh My Pi (the original five)
```

Reproducing a run:

```bash
./tools/model-switch kat   # ds4 | laguna | agentworld | qwen27b | nemotron |
                           # qwen36moe | nemotronspec (Nemotron + DSpark, vLLM 0.27.1)
./bench/run.sh kat kat/kat-coder-v2.5       # <label> <opencode provider/model>
```

Results land in `runs/<label>/`. Requires opencode, Docker, Python 3.12 and
the models on disk.

### One harness note

Long `opencode run` invocations must be detached with `setsid`, or a session
manager can reap them mid-flight and take the child process with it. Two early
runs died this way and looked like model failures until the logs said
otherwise. `run.sh` writes a completion file that an external watcher polls.

opencode 2.x dropped `--dir` and waits for standard input when it is not a
terminal. `run.sh` therefore changes into the task directory and gives it
`/dev/null`. For a model served on a port other than 8889, set `PROBE_URL`, or
the liveness check skips every task as hung within seconds.

## License

MIT — see [LICENSE](LICENSE). The seed repositories and task descriptions are
part of this repo and under the same license; the models themselves are not,
and each carries its own terms.
