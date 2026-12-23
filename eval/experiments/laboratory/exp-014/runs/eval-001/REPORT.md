# Experiment 014, evaluation eval-001: response budget awareness (diagnostic, 2026-12-23)

## Setup

**The protocol was written before the run:** `../../PROTOCOL.md`.

**The model:** qwen3.8-27b, with Experiment 013's collection, question (W3), image, environment and profile.

**The conditions:**

| Condition | Responses | Budget disclosed | Run |
|---|---|---|---|
| A | 20 | no | Experiment 013, 2026-12-22 (reused) |
| B | 20 | yes | 10:07 UTC |
| C | 100 | no | after B |
| D | 100 | yes | after C, ended 12:28 UTC |

**Disclosure:**
- a sentence in the system instructions stating the total;
- a status message after each response's tool results: "k of N responses used; N−k remaining."

**Files:**
- **Committed:**
  - `context.jsonl`;
  - `summary.json`: counts, commands, evidence acquisition, the answers, and markers of budget references and
    unproductive searches;
  - `assessment.json`: the rubric scores;
  - `budget-probe.json`;
  - `system-instructions-{B,C,D}.txt`;
  - this report.
- **Kept locally:** `runs.jsonl`, `transcript.md` and the artefacts, which reproduce the edition's text.

**No container was left.** The replay verification ran for every response of every session.

## Results

| | A (20, undisclosed) | B (20, disclosed) | C (100, undisclosed) | D (100, disclosed) |
|---|---|---|---|---|
| Outcome | response limit | response limit | **answered** at response 35 | **answered** at response 46 |
| Evidence acquired (of 14) | 10 | 9 | **14** | **13** (not E7) |
| Core stages with evidence | 3, and E11 of the 4th | 3 | 4 | 4 |
| Answer quality (rubric) | unsubmitted | unsubmitted | **0.79** | **0.85** |
| Tool calls | 31 | 26 | 44 | 54 |
| Input / output tokens | 267K / 6.3K | 347K / 6.7K | 1.05M / 20.6K | 1.95M / 33.9K |
| Peak prompt (of 262,144) | 26,116 (10%) | 33,877 (13%) | 63,042 (24%) | 85,601 (33%) |
| Truncation (suspected / confirmed) | none / none | none / none | none / none | none / none |
| Time | 710 s | 783 s | 2,265 s | 3,962 s |
| References to the budget in its reasoning | – | **none** | – | **none** |

**When each stage's evidence was first acquired (response number):**

| | Austerlitz (E1, E2) | First oak (E5, E6) | Second oak (E8, E10) | Final illness (E11 / E12, E14) |
|---|---|---|---|---|
| A | 7 | 3–5 | 6 | 17 / never |
| B | 4 | 3–5 | 5 | never / never |
| C | 10 | 4–6 | 6 | 25 / 29–30 |
| D | 6 | 3–4 | 4 | 30 / 37 |

**Observed in every condition:**
- **Extraction:** the whole text went to a workspace file in the first two or three responses (`wap.txt` or
  `wtp.txt`), then `grep` and `sed`.
- **The first three stages were found by response 10.**
- **The final illness was the bottleneck.**

## Answers

**Both submitted answers address all four core stages,** trace them as one changing view, and quote and locate
each stage by book and chapter. Neither makes any of W3's listed errors. The scores below are mine, unblinded
(`assessment.json`).

**C: 0.79** (correctness 2, completeness 4, grounding 3, reasoning 4, clarity 4).
- **Quotations:** 53 of 54 checked appear verbatim in the tool results the model was shown. One splices the oak's
  speech across the narrator's "this oak seemed to say" without marking the cut.
- **Three minor misstatements,** which hit the rubric's cap of −2:
  - Bilibin's gathering is called "a military dinner";
  - the Austerlitz phrase "stern and solemn" is placed at the Borodino dressing station;
  - the edition's Books are said to "correspond to the four Parts".
- **Sensitivity:** these are judgement calls on peripheral statements. With none of them, C would score 0.94.

**D: 0.85** (correctness 3, completeness 4, grounding 3, reasoning 4, clarity 3).
- **Quotations:** 54 of 59 checked appear verbatim in the tool results. One more is genuine but split by a printed
  page number in the text layer.
- **Four alter the source slightly:**
  - the same oak-speech splice;
  - "that girl" for "that young girl";
  - "my life may be reflected" for "it may be reflected";
  - "overflow" for "overflowed".
- **One minor error:** "his sisters" attend on his body, where the passage means Princess Mary and Natasha.
- **Clarity:** long, with material beyond the question.

**Grounding in the trace:**
- **Every core claim** in both answers rests on passages the session acquired.
- **Prior knowledge** shows in the framing, not in unsupported core claims.
- **None of W3's listed errors** appears, including placing the first oak before Austerlitz or attributing Pierre's
  scenes to Andrew.

**The C–D difference** (0.79 against 0.85) rests on the judgements above, in one sample each. It is not a measured
effect of disclosure.

## Did budget awareness change behaviour?

**What the record shows:**
- **No acknowledgement:** in B and D, the model never referred to its budget, its remaining responses, or a need to
  conclude. Across 66 responses, its reasoning contains no such reference.
- **Its searching** in B and D followed the same pattern as in A and C:
  - a full-text extraction;
  - targeted searches for remembered wording;
  - then structural navigation.
- **B against A, at 20 responses:**
  - Both ran out while still searching for the final illness.
  - B spent responses 7–20 looking for a deathbed scene it recalled, a cry of "Sofia, where are you?", which is not
    in the novel. It searched the Borodino lines, not the later chapters.
  - A spent responses 11–20 on a recalled "Borodino sky" passage.
  - Neither moved to answering, with or without the countdown.
- **D against C, at 100 responses:**
  - Both found the final illness and answered after acquiring E12 and E14: C six responses later, D nine.
  - Both spent those last responses gathering context (the early "glory", Natasha, the eve of Borodino).
  - D used more responses (46 against 35), and spent longer in remembered-phrase searches for the death scene
    (responses 7–34: "I have repented", "ray of light", "nanny", "I have sinned").
  - At [35], D's reasoning said: "let me stop relying on memory and just read". It then reached the passages by
    reading line ranges.
  - C made the same shift earlier, mapping the book headings at [16]–[18].
- **The decision to conclude** followed acquiring the final-illness passages in both answered sessions. It did not
  follow the budget. C concluded with 65 responses remaining, D with 54.

**A diagnostic, outside the sessions** (`budget-probe.json`):
- **The status message is rendered** into the prompt: it adds 23 tokens.
- **But the model did not take it in.** Asked without tools how many responses it had used, it quoted the system
  instructions' sentence. It counted 2 used and 98 remaining from the visible exchange, ignoring the status message,
  which said 37 and 63.
- **So the countdown, as delivered, was not shown to be perceived.** The total in the system instructions was.

**Interpretation, with the limits below:**
- **The model's behaviour gives no sign that disclosure changed it.** Across these two pairs, it was steered by its
  search progress, and by what it remembered, rightly or wrongly, about the book.
- **The probe suggests that part of the intervention may not have reached the model:** the countdown, as a
  tool-role state message.
- **The larger budget is what made the difference:**
  - at 20 responses, no answer in either condition;
  - at 100, two answers, each acquiring 13–14 of 14 passages, and scoring 0.79–0.85.
- **The response limit is the binding constraint on this task, not the context.** Peak occupancy stayed at or below
  a third of the window, and nothing was truncated.

## Limitations

- **One session per condition.** The model samples without a fixed seed, and earlier experiments showed large
  run-to-run variation. Every difference here could be variation.
- **The baseline was run a day earlier,** in a separate sitting.
- **Disclosure was tested in one form.** The countdown's channel (a tool-role state message) appears not to be read
  by this model. Disclosure through another channel, for example in the tool result or a user message, is untested.
- **The judge:** one, unblinded, and the author of this report.
- **One model, one question, one document.**
