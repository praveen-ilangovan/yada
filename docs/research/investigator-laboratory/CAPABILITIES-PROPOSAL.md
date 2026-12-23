# Persistent Python and programmatic model invocation: implementation and evaluation proposal

*2026-12-23. For review; nothing is implemented.*

**It supersedes, as the next step:** `RLM-PROPOSAL.md`, which is preserved for a possible later, faithful evaluation of
RLM.

**This is an RLM-inspired extension of the laboratory, not a reproduction of RLM.**

## 1. Aim and research question

**The aim:** to extend the existing investigator laboratory with two capabilities.
1. **Persistent Python:** an execution environment in which variables, functions, imports and intermediate results
   survive between executions.
2. **Programmatic model invocation:** `llm_query(prompt)`, callable from that Python, including inside loops.

**Kept:**
- the investigator loop;
- `bash`;
- the original documents at `/documents`;
- the workspace;
- the installed libraries;
- session isolation, with all model access mediated by the harness.

**A discoverable skill** explains the new capabilities.

**The research question:** does an investigator equipped with persistent computation and programmatic model
invocation independently develop more effective investigative strategies?

**The second question:** how much of any change comes from the capabilities themselves, and how much from the skill
that explains them?

## 2. Architecture

### 2.1 Overview

```
host (harness)                                   session container (--network none, read-only, lab user)
┌──────────────────────────────┐                 ┌─────────────────────────────────────────────────┐
│ investigator loop (agent.py) │── bash ──────▶  │ bash -c … (one shell per call, as today)        │
│   tools: bash, python        │                 │                                                 │
│                              │── python ────▶  │ kernel: one long-lived Python process           │
│ kernel channel (stdio)  ◀────┼── frames ─────▶ │   persistent namespace, cwd /workspace          │
│ llm_query broker ──▶ Ollama  │                 │   llm_query(prompt) ──▶ request frame ──▶ host  │
│   limits, records            │                 │                     ◀── reply frame ◀──         │
└──────────────────────────────┘                 │ /documents (ro)  /workspace  /tmp  /skills (ro) │
                                                 └─────────────────────────────────────────────────┘
```

### 2.2 Persistent Python

| Option | Persistence | Assessment |
|---|---|---|
| **A long-lived kernel process** (recommended) | A Python process started by the harness at session start, which runs every `python` execution in one namespace | The true semantics: imports, functions, open objects (an opened PyMuPDF document, a compiled regex, a generator) all survive. It needs a narrow change to the session's cleanup (below). |
| A state file around each execution (`dill`, as in RLM's `DockerREPL`) | The namespace is pickled to `/workspace` after each execution and reloaded before the next | No process change. But unpicklable objects (open documents, generators, locks) are lost or fail, and every execution reloads the whole state. It does not meet "imports and intermediate results survive" reliably. |

**The kernel:**
- **What it is:** a small stdlib-only script, baked into a new image 003 (image 002 plus the script).
- **How it starts:** the harness starts it at session start with a long-lived `docker exec -i`, as the `lab` user,
  in `/workspace`.
- **Lifetime:** it lives exactly as long as the session. If the harness disconnects, its stdin closes and it exits,
  as process 1 already does.
- **Limits:** the container's unchanged 1 CPU, 1 GB and 128 processes.

**The cleanup change:**
- **Today:** after every command, the session kills every process except process 1 (`kill -KILL -1`).
- **Proposed:** every process except process 1 *and the kernel*, by PID.
- **What still happens:** processes started by a `bash` call, or by Python code (`subprocess`), are still killed
  after each execution. Nothing else outlives a call.

**Semantics** (fixed, tested, and described to the model):
- **The namespace:** one namespace for the session.
- **What the investigator sees:** stdout and stderr of the execution, with the same 16 KB-per-stream bound and
  "cut" marker as `bash`.
- **Errors:** an uncaught exception shows as its traceback on stderr, and the namespace keeps whatever ran before
  the error.
- **Time limit:** each execution has a wall-time limit that includes time spent waiting in `llm_query` (D4).
  - On expiry, the kernel is interrupted (`KeyboardInterrupt`), and the namespace survives.
  - If it does not respond, the kernel is restarted with an empty namespace. That is reported in the result and
    recorded.
- **Restarts are recorded,** and the model is told when one happened.
- **Shared with `bash`:** `/workspace` and `/tmp` are shared; `/documents` stays read-only.

### 2.3 How the investigator reaches persistent Python

| Option | Assessment |
|---|---|
| **A second tool, `python`** (recommended), with argument `code` and a result formatted like `bash`'s | The loop already handles tools. It is cleanly recorded (every execution is a tool call), and robust: no quoting through heredocs. Its existence is visible from the tool list, and its description states only facts. |
| A command reached through `bash` (for example `pykernel < code.py`) | Keeps one tool, but code must be passed through shell quoting, and the capability is invisible without documentation, which would entangle it with the skill. |

**Recommendation:** a `python` tool, off by default in `investigate()`. Its description is factual and short:
- code runs in one persistent namespace for the session;
- the working directory is `/workspace`;
- the output bound;
- the time limit;
- `llm_query` is available.

### 2.4 Programmatic model invocation: `llm_query`

**The function:** `llm_query(prompt: str) -> str`, defined in the kernel's namespace (re-defined after a restart).

**The channel (the stdio bridge, adapted):**
- **Framing:** the kernel's stdin and stdout are the harness channel, carrying framed JSON.
- **User code's output is captured at the file-descriptor level.**
  - fds 1 and 2 are redirected during each execution, and the protocol uses a saved duplicate.
  - So prints, and subprocesses that write to fd 1 directly, cannot corrupt the channel.
- **During an execution, `llm_query`:**
  1. writes a request frame;
  2. blocks;
  3. the harness's broker answers with a reply frame;
  4. the function returns the reply's text.
- **Isolation is unchanged:**
  - the container has no network, no new socket and no new mount;
  - the only path to a model is the harness;
  - the harness can enforce and record every call.

**The broker (host side):**
- **The model:** the same as the investigator's: qwen3.8-27b, at the same `num_ctx` (262,144) and output limit
  (16,384), so Ollama never reloads the model.
- **The request:** a single user message containing `prompt`, with no system prompt, no tools and no memory between
  calls.
- **The reply:** the reply's content is returned. The model's reasoning is recorded, not returned.
- **No silent truncation:** each call is sent with Ollama's `truncate: false`.
  - An over-long prompt raises an exception in the caller, giving the prompt's size in tokens.
  - It is never shortened silently.
- **Errors raise exceptions** (`LLMQueryError` and subclasses), so a loop can catch them:
  - the prompt exceeds the window;
  - the call timed out;
  - the call budget is exhausted;
  - a model error.
- **Sequential:** sub-calls run one at a time (`OLLAMA_NUM_PARALLEL=1`).
- **Recorded for each call:**
  - the investigator response and `python` execution that issued it;
  - the prompt (its size and hash; the full text locally);
  - the reply and reasoning;
  - prompt and output tokens;
  - the time and the outcome.

**Limits** (enforced by the broker, recorded, and stated in the skill and the description):

| Limit | Proposed | Why |
|---|---|---|
| Per call | 600 s | A 125K-token prompt may take minutes on this machine (to be measured) |
| Per session | 400 calls | Generous against a book-sized pass; a guard, not a budget to tune |
| Per `python` execution | 30 minutes of wall time | Loops over several chunks |
| Per session (all execution) | 4 hours | A guard against runaway sessions |
| `bash` | 30 s, unchanged | – |
| Investigator responses | 100, unchanged | Sub-calls do not count as responses |

**Resource notes:**
- **Ollama has one slot.** A sub-call evicts the investigator's cached prompt, so its next response re-processes the
  whole conversation.
- **Effect:** this increases time, not outcome, and it is measured.
- **The investigator's context observability is unchanged:** occupancy, remaining capacity, and suspected and
  confirmed truncation.

### 2.5 The skill

**Where it lives:** `laboratory/skills/persistent-python/SKILL.md` (Agent Skills format), mounted read-only at
`/skills/persistent-python/`.

**How it is discovered:** a catalogue entry in the system instructions: the skill's name and its one-line
description, and the instruction that skills are read with `cat` (about 60 tokens). The model reads it with `bash`
when it chooses to.

**Content** (under about 2,000 tokens):
- **Access:** the `python` tool; one namespace per session; the working directory; sharing files with `bash`.
- **Semantics:**
  - what persists, and what a restart loses;
  - errors and partial execution;
  - output limits and printing;
  - time limits and interruption;
  - memory (1 GB shared with everything else).
- **`llm_query`:**
  - the signature and the model;
  - the capacity in tokens and roughly in characters;
  - no system prompt and no memory between calls;
  - it returns text;
  - its exceptions;
  - it is sequential;
  - the typical latency;
  - the call budget;
  - that replies are model output, not document text.
- **Generic examples, showing mechanics only:**
  - keeping a large text in a variable;
  - defining and reusing a helper function;
  - calling `llm_query` in a loop over a list of strings and collecting the results in a dict;
  - catching an `llm_query` error;
  - saving intermediate results to `/workspace`.

  Neutral data only: no documents, questions or strategies from the laboratory's tasks.

**Not in it:**
- an investigation workflow;
- when to use sub-models;
- chunking or search strategies;
- anything about War and Peace, W3 or the payments register.

**Review before use:** a leak check (no task-specific names, phrases or numbers) and a check for prescription (every
example shows a mechanism, not a method). Both are done by a reviewer other than its author.

### 2.6 The environment description

Experiment 012's `environment.txt` gains factual lines, used in every arm that has the capabilities:
- the `python` tool and its persistence;
- `llm_query` exists, with its model and window;
- the limits.

It states facts only, as in Experiment 011. The skill adds the depth: semantics, constraints and examples.

**This division is what lets the evaluation separate capability from skill:**
- the capabilities are always described factually;
- the skill is the only thing that varies.

## 3. Implementation (when approved)

| Part | Change |
|---|---|
| Image 003 | Image 002, plus the kernel script. Built at build time, pinned and validated like image 002. No new Python packages are needed. |
| `laboratory/session.py` | `Session(kernel=True, skills=[…])`. Starts and stops the kernel; mounts skills read-only; exempts the kernel from cleanup; adds `execute_python(code, on_request, timeout)`. The existing `execute` is unchanged. |
| `laboratory/kernel_channel.py` (host) | Frame protocol, interruption and restart |
| `laboratory/llm_query.py` (host) | The broker: Ollama call with `truncate: false`, limits, records |
| `laboratory/agent.py` | Optional `python` tool. Off by default, so every earlier path is unchanged. |
| `laboratory/skills/persistent-python/` | The skill, reviewed before use |
| Tests | Persistence across executions; fd-level capture (subprocess output); interruption and restart; `llm_query` round trip, exceptions and limits; cleanup still killing `bash` and child processes; no network; the skill mount read-only |
| Validation | A real session: kernel lifecycle, a timed `llm_query` of about 125K tokens (to set the per-call limit on evidence), memory under the 1 GB limit |

**Production YADA is unchanged.**

## 4. Evaluation

### 4.1 Arms

**The fixed part:** qwen3.8-27b at its profile, W3 verbatim, the War and Peace collection, image 003, 100 responses,
and context observability.

| Arm | Tools | Description | Skill | Sessions |
|---|---|---|---|---|
| **A**, baseline | `bash` | Experiment 012's | – | Experiment 014 C (reused), plus 2 new |
| **B**, capabilities | `bash`, `python` with `llm_query` | plus the factual lines | – | 3 |
| **C**, capabilities and skill | as B | as B | catalogued, at `/skills` | 3 |

**Contrasts:**
- **B − A:** what the capabilities contribute when only stated factually.
- **C − B:** what the skill adds.

**What is deliberately left out of this first evaluation, to keep it small:**
- **A placebo skill,** which would separate "having any skill" from this skill's content. Added later only if
  C differs from B.
- **A skill without capabilities:** meaningless, since it would describe features that do not exist.
- **Separate python-only and `llm_query`-only arms:** the reviewers asked for the two together. Their separate
  contributions can be read from use within B and C: whether and how `llm_query` was used.

**Size and order:**
- **8 new sessions,** after one smoke session (arm C, to validate the mechanics and measure time; not counted).
- **Interleaved:** A, B, C, B, C, A, C, B.
- **Estimated time:** A takes 40–60 minutes; B and C perhaps 1–2 hours each. About 10–14 hours in all, run
  unattended. The smoke session will firm up the estimate.

**Option to reduce:** 2 sessions per arm (6 new), with lower power.

### 4.2 Measures

| Area | Measure |
|---|---|
| **Uptake** | `python` executions; namespace reuse (an execution using names defined by an earlier one); `llm_query` calls (count, prompt sizes, calls inside loops); whether and when the skill was read (C) |
| **Strategy** (independently developed) | Coded from the traces against categories fixed before reading: how text was accessed and held; how passages were located (search, structure, model-assisted); what sub-models were asked (locating, summarising, extracting, verifying); division of labour between the investigator, code and sub-models; persistence with failing searches; when and why it concluded |
| **Effectiveness** | Answered; responses to the answer; time to first contact with each stage's evidence; answer quality (rubric, blind judging preferred) |
| **Evidence, by who read it** | Passages shown to the investigator (tool results); passages read by a sub-model (in a prompt); passages relayed by a sub-model (in a reply the investigator saw). For each core claim: grounded in a passage the investigator saw, only in a sub-model's relay, or neither. Quotation accuracy, since sub-models can paraphrase. |
| **Cost** | Investigator tokens; sub-call tokens; wall time; occupancy and truncation; sub-call fit |
| **Failures** | Kernel restarts, timeouts, `llm_query` errors, budget hits, malformed tool calls |

### 4.3 What it can and cannot show

**It can show:**
- whether the capabilities are taken up without guidance (B), and with it (C);
- how the strategies differ from the baseline's;
- large differences in effectiveness and cost.

**It cannot show:**
- small effects, with three sessions per arm;
- transfer beyond W3, which would need the held-out questions;
- the skill's *content* as distinct from having a skill, without the placebo arm.

**A risk to interpretation:** if B never calls `llm_query`, B − A measures persistent Python alone. C − B then
largely measures *discovery through the skill*. That is a meaningful result in itself, but a different one; it will
be reported as such.

## 5. Decisions for the reviewers

| # | Decision | Recommendation |
|---|---|---|
| D1 | Persistence: a long-lived kernel or a state file | A long-lived kernel, with the cleanup exemption |
| D2 | Access: a `python` tool or a command through `bash` | A `python` tool |
| D3 | Sub-call channel | The kernel's stdio, with fd-level capture of user output |
| D4 | Limits | 600 s per call, 400 calls, 30 minutes per execution, 4 hours per session, to be confirmed by the smoke measurement |
| D5 | Sub-model | qwen3.8-27b, the same as the investigator; no system prompt; `truncate: false` |
| D6 | Errors as exceptions, rather than error strings as in RLM | Exceptions |
| D7 | The factual description lines in B and C; the skill only in C | Yes |
| D8 | Arms and size | A, B, C with 3 sessions each (A reusing Exp 014 C plus 2 new), one smoke session first; option of 2 per arm |
| D9 | Judging | Blind judging for the answer scores, if available; otherwise one judge, as before, stated |
