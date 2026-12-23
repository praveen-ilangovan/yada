# Experiment 015, evaluation eval-001: persistent Python and programmatic model invocation (2026-12-23)

## Setup

**The protocol was written before the W3 sessions:** `../../PROTOCOL.md`. The design is in
`docs/research/investigator-laboratory/CAPABILITIES-PROPOSAL.md`.

**Model and task:** qwen3.8-27b on W3, with the War and Peace collection and 100 responses.

**The arms:**
- **A:** the baseline, Experiment 014's condition C, reused.
- **B:** the capabilities with the factual description.
- **C:** B plus the skill.

**Sessions:** B ran 14:28–14:47 UTC and C ran 14:47–15:29 UTC, each in a fresh session. No container was left, and
the model was unloaded at the end.

**Files:**
- **Committed:**
  - `context.jsonl`;
  - `summary.json`: counts, commands, tool and skill uptake, `llm_query` statistics, evidence by reader, and the
    answers;
  - `assessment.json`;
  - `system-instructions-{B,C}.txt`, `image.json` and `ollama-version.txt`;
  - this report.
- **Kept locally:** `runs.jsonl`, `subcalls.jsonl` (empty here), `transcript.md` and the artefacts.

## Implementation and validation (before the runs)

**Built:**
- **Image 003:** image 002 plus `kernel.py`.
- **In `laboratory/session.py`:**
  - kernel lifecycle;
  - `execute_python`;
  - skills mounted read-only;
  - a cleanup that exempts only the kernel.
- **`laboratory/llm_query.py`:** the broker.
- **`laboratory/python_tool.py`.**
- **The optional `python` tool in `laboratory/agent.py`.**
- **The skill.**
- **Tests:** 106 laboratory tests pass, 21 of them new (`test_kernel.py`, `test_llm_query.py`).

**Validated in real sessions** (`../../validation.json`):
- **Isolation:** uid 10001; a read-only root, documents and skills; no DNS and no network from `bash` or from the
  kernel; cgroup limits unchanged; the kernel not process 1.
- **Persistence:** a namespace kept across calls, and kept through an interrupt.
- **Cleanup:** processes from code and from `bash` were stopped, while the kernel lived.
- **`llm_query` with the real model:**
  - a round trip, and a loop of three;
  - a 330,010-token prompt refused with its size;
  - the call budget enforced;
  - a timeout, then the next call answered in 2 s.
- **End to end:** an investigation with the `python` tool offered, with occupancy recorded and every request
  verified as fitting by replay.

**One limit failed and was changed on evidence:**
- **The failure:** a 525,000-character prompt timed out at the proposed 600 s.
- **The measurement** (`../../call-timing.json`): qwen3.8-27b reads prompts at about 190–230 tokens/s and writes
  replies, reasoning included, at about 12–15 tokens/s. 83K tokens took 1,142 s.
- **The new limits:** 3,600 s per call and 7,200 s per execution.
- **The same measurement showed** that replies can be empty when the model reasons until it stops. The skill states
  both facts.

**The skill** (`laboratory/skills/persistent-python/SKILL.md`, about 1,450 tokens) was reviewed independently. It
passed on leakage, and passed with notes on prescription and mechanics; the notes were applied before the runs.

## Results

| | A (baseline) | B (capabilities) | C (capabilities and skill) |
|---|---|---|---|
| Outcome | answered at 35 | answered at **17** | answered at 31 |
| `bash` / `python` calls | 44 / – | 22 / **1** | 34 / **1** |
| `llm_query` calls | – | **0** | **0** |
| Skill read | – | – | **no** |
| Passages acquired (of 14) | 14 | 10 | 12 |
| Core stages with evidence | 4 | 4 | 4 |
| Answer quality (rubric) | 0.79 | 0.79 | 0.79 |
| Investigator tokens, in / out | 1.05M / 20.6K | 257K / 11.1K | 971K / 12.4K |
| Sub-model tokens | – | 0 | 0 |
| Peak prompt (of 262,144) | 63,042 (24%) | 30,325 (12%) | 67,678 (26%) |
| Truncation (suspected / confirmed) | none | none | none |
| Cut outputs | 2 | 0 | 3 |
| Time | 2,265 s | **1,143 s** | 1,755 s |

**When each stage's evidence was first acquired (response):**

| | Austerlitz (E1, E2) | First oak (E5, E6) | Second oak (E8, E10) | Final illness (E11 / E12, E14) |
|---|---|---|---|---|
| A | 10 | 4–6 | 6 | 25 / 29–30 |
| B | 10 | 4–5 | 6 | never / 13 |
| C | 10 | 3–11 | 11 | never / 25–28 |

## Did the investigator use the capabilities?

**Barely, and not as intended.**
- **`python`:** in each of B and C the tool was used exactly once, early (response 3 in B, response 2 in C). The call
  did what the baseline did with `bash` and a one-off `python3`: open the PDF with PyMuPDF and write the whole text to
  a file in `/workspace`, here with page markers. Every later step went through `bash`: `grep -n`, then `sed -n` line
  ranges.
- **Not used:**
  - the namespace was never reused;
  - no variable, function or object was kept across calls;
  - `llm_query` was never called.
- **The skill in C was never read.** No command touched `/skills`.
- **No mention:** neither arm's reasoning mentions `llm_query`, a sub-model, the namespace, the `python` tool or the
  skill, in any of 48 responses. The tool's description states `llm_query`, and so do the environment description in
  both arms and the catalogue in C.

**Interpretation:** the investigator treated `python` as one more way to run a script, and kept the strategy it
already had. Everything that would distinguish the new capabilities (state across calls, delegating reading to a
sub-model) went unused. The catalogue entry was not enough to prompt a read of the skill, so arm C tested the
catalogue's pull, not the skill's content.

## What strategies appeared?

**The baseline's, in all three arms:**
1. extract the text once to a file;
2. locate by `grep` for remembered wording;
3. read line ranges with `sed`;
4. answer once each stage has passages.

**Memory-led searching recurred:**
- **B** searched for "infinite slumber" and "it is not death, only sleep", which are not in the book. It then found
  the final illness by reading the end of the text (responses 12–14).
- **C** searched for a pine cone, "immortality", the oak at the deathbed, "I forgive you, Natasha" and "Bald Hills".
  It then read large ranges (14–28) until it found the death scene. Its answer places the final struggle "at Bald
  Hills": a remembered location, searched for, never found, and asserted anyway.

**The differences in speed have a plain source.**
- **B** was the quickest (17 responses, 19 minutes) because it went to the end of the book for the final illness
  early.
- **A and C** spent their middle responses on misremembered scenes.

**Interpretation:** this is the same variation seen between Experiment 014's C and D (35 against 46 responses), not
an effect of a capability that was not used.

## Did the investigation improve?

**Not through the capabilities, which were not used.**

**Observed:**
- **All three answers address all four core stages,** quote and locate them, and make none of W3's listed errors.
  Each scores 0.79 (one judge, unblinded).
- **Quotations:**
  - none in B or C is invented;
  - all but five of the 73 checked appear verbatim;
  - two in B are splices of the book's words;
  - three in C alter a word.
- **The deductions** are peripheral misstatements:
  - **B:** dates the second oak to 1810, and calls the Ryazan estates his wife's;
  - **C:** sets the final struggle at Bald Hills, and says eternal love was first glimpsed at Austerlitz.
- **Fewer passages acquired:** B and C acquired fewer passages than A (10 and 12, against 14). Neither saw E11 (the
  dressing station) or E7 (Natasha's night). Both still covered the final illness from E12–E14 and surrounding text.
- **B was faster and cheaper than A:** half the responses, half the time, a quarter of the input tokens. C was a
  little faster than A at about the same cost.

## What this shows, and what it does not

**Shown, in these single sessions:**
- **The capabilities work as designed and stay isolated.** Validation and 106 tests show this.
- **Offered to qwen3.8-27b on W3, with factual description, they were not taken up** beyond a one-off text
  extraction.
- **A skill offered through a one-line catalogue was not read.**
- **The investigation's strategy, and its failure mode (memory-led search), were unchanged.**

**Not shown:**
- **Whether the capabilities help when used.** No session used them.
- **Whether the skill's content helps.** It was never read.
- **Whether other questions would draw on them.** W3 was answerable here, in 17–35 responses, without them.
- **Whether other models would draw on them.**

**Interpretation, for the decision ahead:** on this task, the bottleneck to uptake looks like discovery and
motivation, not capability. Getting a measure of what the capabilities contribute would need one of:
- a session in which the skill is actually read: inline delivery, which the proposal kept as a diagnostic arm;
- a task where reading by `grep` and `sed` is not enough, so the extra capability matters;
- or both.

Those are choices for review; nothing here was changed in response to the results.

## Limitations

- **One session per arm.** Run-to-run variation at 100 responses was 35 against 46 responses in Experiment 014.
- **The baseline came from a separate sitting.**
- **The judge:** one, and unblinded.
- **One model, one question.**
- **No `llm_query` call happened in any evaluation session,** so the sub-call records, the evidence by sub-model
  reader, and the costs of sub-calls are untested in an investigation. They were exercised only in validation.
