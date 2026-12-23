# Experiment 015 protocol: persistent Python and programmatic model invocation

Written before any W3 session (2026-12-23).

**Design:** `docs/research/investigator-laboratory/CAPABILITIES-PROPOSAL.md`. D1–D7 were approved with the proposed
limits, subject to validation.

**This is an RLM-inspired extension of the laboratory, not a reproduction of RLM** (`RLM-PROPOSAL.md` is preserved).

## Question

Does an investigator equipped with persistent computation and programmatic model invocation use them? What
strategies emerge, and do they improve the investigation?

This is a first look: one session per arm. Single runs cannot establish causal effects.

## Capabilities (built and validated before the runs)

- **Persistent Python:**
  - a `python` tool alongside `bash`;
  - one long-lived kernel per session (`laboratory/image-003/kernel.py`, image 003 = image 002 plus the kernel);
  - one namespace;
  - fd-level output capture;
  - a 16 KB bound per stream;
  - 7,200 s per call, interrupted with the namespace kept, or restarted if it does not stop;
  - 14,400 s per session;
  - the session's cleanup spares only the kernel.
- **`llm_query(prompt)`:**
  - over the kernel's stdio channel, answered by the host broker (`laboratory/llm_query.py`);
  - the same model and window as the investigator (qwen3.8-27b, 262,144 tokens, 16,384 output);
  - one user message;
  - `truncate: false`;
  - 3,600 s per call and 400 calls per session;
  - errors raised as exceptions.
- **Isolation unchanged:** no network, a read-only root and documents, the unprivileged user, 1 CPU, 1 GB and 128
  processes.
- **The skill:** `laboratory/skills/persistent-python/SKILL.md`, about 1,450 tokens. It covers mechanics, limits and
  generic examples, with no strategy or task content. It was reviewed independently for leakage and prescription,
  and the review's notes were applied.

**Validation:** `validation.json`, plus the laboratory tests (`test_kernel.py`, `test_llm_query.py`).

**Two limits changed on that evidence** (the limits were approved subject to validation).
- **What validation showed:** a 525,000-character prompt (about 83K tokens) timed out at the proposed 600 s.
- **The measurement** (`call-timing.json`, `measure_calls.py`, no limit), for qwen3.8-27b on this machine:
  - it reads prompts at about 190–230 tokens/s;
  - it writes replies, reasoning included, at about 12–15 tokens/s;
  - 83K tokens took 1,142 s: 442 s to read, and 700 s to write 5,902 tokens.
- **The changes:**
  - the per-call limit rose from 600 s to **3,600 s**, which covers a near-full-window prompt with the maximum
    reply;
  - the per-execution limit rose from 1,800 s to **7,200 s**, so one execution holds at least one maximal call;
  - the session total stays at 4 hours.
- **The measurement also showed** that replies can be empty when the model spends its output on reasoning. All
  three timing replies were empty. The skill states this as a fact.

## Arms

**Fixed:** qwen3.8-27b, W3 verbatim, the `exp013-war-and-peace` collection, and 100 responses.

| Arm | Session | Tools | System instructions |
|---|---|---|---|
| **A**, baseline | Experiment 014, condition C (reused, not re-run) | `bash` | `INSTRUCTIONS` and Experiment 012's environment description |
| **B** | new | `bash`, `python` with `llm_query` | `INSTRUCTIONS` and `environment.txt` (Experiment 012's, plus factual lines on the capabilities and their limits) |
| **C** | new | as B | as B, plus a one-entry skill catalogue; the skill mounted read-only at `/skills/persistent-python` |

**Only the image differs from A in arms B and C.** Image 003 is image 002 plus the kernel file, so the packages and
utilities are identical.

## Records and measures

- **Traces:**
  - every response;
  - every `bash` and `python` call;
  - every `llm_query`: prompt, reply, reasoning, tokens, time, outcome, and the response and execution that made it;
  - root occupancy, with replay verification;
  - kernel restarts.
- **Uptake:**
  - whether the skill was read, and when;
  - `python` calls, and reuse of the namespace;
  - `llm_query` calls: count, prompt sizes, and calls in loops.
- **Strategy:** coded by reading, under these headings:
  - access and holding the text;
  - locating passages;
  - what sub-models were asked;
  - the division of labour;
  - persistence with failing searches;
  - concluding.
- **Effectiveness:**
  - answered;
  - responses;
  - the first contact with each stage's evidence;
  - answer quality (the W3 rubric; one judge, unblinded, as in Experiment 014).
- **Evidence by reader:**
  - passages in tool results the investigator saw;
  - passages in `llm_query` prompts, read by the sub-model;
  - passages relayed in replies the investigator saw;
  - quotation accuracy.
- **Cost:** investigator tokens, sub-call tokens, and time.

**Kept locally only:** the raw traces, `llm_query` prompts and replies, and artefacts, as in Experiments 013 and 014.

## Limitations

- **One session per arm.**
- **The baseline was run on 2026-12-23,** in a separate sitting.
- **The judge:** one, and unblinded.
- **One model, one question.**
- **B and C differ only in the skill,** so C − B is the skill's contribution in one sample. Without a placebo it
  cannot be separated from "having any skill".
