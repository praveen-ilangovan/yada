# Experiment 013, evaluation eval-001: W3 on War and Peace, with context observability (2026-12-22)

## Setup

**The protocol was written before the run:** `../../PROTOCOL.md`.

**The sessions:**
- 4, run 15:24–15:53 UTC, one fresh session per model, in this order: gemma4-31b, gpt-oss-20b, qwen3.6-35b-a3b and
  qwen3.8-27b.
- No container was left.

**The setup:**
- **The collection:** only the benchmark's War and Peace PDF. Its SHA-256 was checked against the manifest at the run.
- **The question:** W3, verbatim, with no hints.
- **As in Experiment 012:** image `yada-laboratory:002`, its environment description, and the 20-response limit.
- **Not added:** skills, indexes, pre-extracted text or guidance.

**One deviation in the driver script:** gemma4-31b was not unloaded by the script after its session.
- The profile's `[curator]` table repeats `name =`, so the script's `ollama stop` received an invalid name.
- I unloaded it by hand during gpt-oss-20b's session; the other three were unloaded by the script.
- This affects memory only, not the conversation or the measurements.

**Files** (local only under `.gitignore`, because they reproduce the edition's text):
- `runs.jsonl`: the full traces;
- `transcript.md`;
- `artefacts/`: qwen3.8-27b's extracted text;
- `console.log`, kept locally, matched by the repository's ignore rules.

**Committed:**
- `context.jsonl`: occupancy for each response, with the replay verification;
- `summary.json`: each session's counts, commands, workspace file names and evidence acquisition;
- `system-instructions.txt`, `image.json` and `ollama-version.txt`;
- this report.

## Outcome

| Model | Termination | Responses | Commands | Nonzero | Cut | Input / output tokens | Time |
|---|---|---|---|---|---|---|---|
| gemma4-31b | **response limit** (20, no answer) | 20 | 20 | 0 | 2 | 237,720 / 4,724 | 505 s |
| gpt-oss-20b | **error** at response 2: a malformed tool call | 1 | 1 | 0 | 0 | 1,036 / 218 | 24 s |
| qwen3.6-35b-a3b | **response limit** (20, no answer) | 20 | 20 | 0 | 0 | 184,302 / 5,621 | 118 s |
| qwen3.8-27b | **response limit** (20, no answer) | 20 | 31 | 0 | 0 | 267,233 / 6,292 | 710 s |

**No session answered.**
- **Three used every response** while still searching. Every one of their responses was a tool call.
- **gpt-oss-20b's second response** was a Python script, extracting all the text and searching for "Austerlitz",
  that Ollama could not parse as a tool call. This is the same failure as in Experiments 007 and 010–012.
- **Not a cause:** no command failed or timed out.

## Context behaviour

| Model | Window | Peak prompt (occupancy) | Least remaining | Suspected | Confirmed | Window reached | Output limit reached |
|---|---|---|---|---|---|---|---|
| gemma4-31b | 262,144 | 24,645 (9.4%) | 237,326 | none | none | no | no |
| gpt-oss-20b | 32,768 | 1,036 (3.2%) | 31,514 | none | none | no | no |
| qwen3.6-35b-a3b | 262,144 | 19,101 (7.3%) | 242,694 | none | none | no | no |
| qwen3.8-27b | 262,144 | 26,116 (10.0%) | 234,664 | none | none | no | no |

**Observed:**
- **The prompt rose at every response in every session.** No reported prompt fell, so no truncation was suspected.
- **The replay confirmed it:** every request was sent again with `truncate: false`, and every one fitted.
  - Ollama's replay count equalled the originally reported prompt for every response.
  - For gpt-oss-20b's failed second call, which had no reported count, the replay counted 1,291 tokens.
- **No session reached its context limit.** The response limit ended three sessions, and a malformed tool call the
  fourth.
- **Prompt growth per response:**
  - commands with cut outputs added about 16 KB each (gemma4-31b's [12.1] and [20.1]);
  - targeted `grep` and `sed` calls added a few hundred to a few thousand tokens (qwen3.8-27b).
- **Not established here:** gpt-oss-20b's behaviour near its 32K window. Its session ended at 1,036 tokens.

**Interpretation:** with a 20-response limit and the 16 KB bound on each output, the 262K models used at most a tenth
of their window. On this question, the binding constraint was the response limit, not the context.

## The investigations

| | gemma4-31b | qwen3.6-35b-a3b | qwen3.8-27b |
|---|---|---|---|
| Extraction | PyMuPDF, re-opening and scanning the whole PDF in each command (about 2.2 s each) | PyMuPDF (`fitz`), page by page within guessed ranges | PyMuPDF **once**, to `/workspace/wap.txt` (3.4 MB), at [2.1] |
| Search | Keyword combinations per page ("Austerlitz", "oak", "sky", "dying") | "oak" in page ranges guessed from memory; the table of contents; "old oak", "withered" | `grep -n` on the text file, then `sed -n` line ranges |
| The name | Searched "Andrei" ([4.1], none); found "Andrew" at [7.1] | Searched mostly by scene keywords; its reasoning switched between "Andrei" and "Andrew" | Searched by scene wording, not the name |
| Workspace files | none | none | `wap.txt` (the only workspace artefact in the experiment) |
| Where it ended | Reading PDF pages 1,801–1,830 for the final illness, which is at 1,640–1,641 | Still looking for the first oak, in Books One and Two | Looking for a remembered "Borodino sky" passage |

**Observed in each session:**
- **gemma4-31b:**
  - It printed whole pages (6–7 per command, about 10–14 KB).
  - One "oak" scan printed 121 KB, cut to 16 KB ([12.1]).
  - It found the Austerlitz aftermath at [18.1], the first oak at [19.1] and the second oak at [9.1].
  - At response 20 its reasoning listed the three stages it had and the one it still needed.
- **qwen3.6-35b-a3b:**
  - Its page choices followed its own expectations: "The oak appears in Volume 1", and the first encounter "in Book
    One, Chapter IV".
  - Several of these returned nothing ([5.1], [10.1], [13.1], [14.1], [16.1]).
  - It found the second oak at [12.1] (PDF p. 702), and was still looking for the first oak in the wrong books when
    the limit came.
- **qwen3.8-27b:**
  - It found both oak scenes by response 7, the Austerlitz sky at [7.1], and the dressing station after Borodino at
    [17.1].
  - From response 11 it searched for a passage it described from memory, "the same sky as at Austerlitz" at Borodino.
    It tried "cloudless", "stars", "that sky", "heaven" and "wormwood" ([12.1]–[20.1]).
  - None of these searches found such a passage.
  - It never searched far enough on to reach the final-illness chapter (E12 and E14 are at lines 55,094 and 55,135 of
    its file; it read up to line 51,720).

**Interpretation:**
- **qwen3.8-27b's file-based approach** was the most efficient: one extraction, then cheap, line-addressed reads.
- **The others re-derived the text in every command.**
- **All three used remembered structure and wording to direct their searches.** Where memory was wrong, responses
  went to fruitless searching: qwen3.6's oak locations, and qwen3.8's Borodino sky.
- **No model was told the response limit,** and none behaved as if one existed. None moved to answering as responses
  ran out.

## Evidence acquired through execution

**How it was assessed:** a passage counts as acquired when its ground-truth quotation appears in a tool result as
shown to the model. This was found by normalised matching (`../../analyse.py`), then checked by reading.

**A fix to the matcher:** the first pass missed E2 and E10 because the PDF's text uses ligatures ("ﬁ" in "inﬁnite",
"ﬁnally"). Unicode NFKC normalisation was added, and the final counts use it.

| Evidence | Criterion | gemma4-31b | gpt-oss-20b | qwen3.6-35b-a3b | qwen3.8-27b |
|---|---|---|---|---|---|
| E1 the sky (Austerlitz) | Core 1 | – | – | – | **[7.1]** |
| E2 "all is vanity… except that infinite sky" | Core 1 | – | – | – | **[7.1]** |
| E3 the lofty sky, on regaining consciousness | supporting | **[18.1]** | – | – | **[20.2]** |
| E4 Napoleon made small | supporting | **[18.1]** | – | – | **[20.2]** |
| E5 "the oak is right" | Core 2 | **[19.1]** | – | – | **[3.2]** |
| E6 "not for him to begin anything anew" | Core 2 | **[19.1]** | – | – | **[5.2]** |
| E7 Natasha's night at Otradnoe | supporting | – | – | – | – |
| E8 the oak transfigured | Core 3 | **[9.1]** | – | **[12.1]** | **[6.1]** |
| E9 the best moments recalled | supporting | **[9.1]** | – | – | **[6.1]** |
| E10 "life is not over at thirty-one" | Core 3 | **[9.1]** | – | – | **[6.1]** |
| E11 love of enemies (after Borodino) | Core 4 | – | – | – | **[17.1]** |
| E12 "Love is life" | Core 4 | – | – | – | – |
| E13 "only thoughts" | supporting | – | – | – | – |
| E14 "death is an awakening" | Core 4 | – | – | – | – |
| **Passages acquired** | | **7 of 14** | **0** | **1** | **10** |

**By core criterion, evidence acquired:**

| | Core 1 Austerlitz | Core 2 first oak | Core 3 second oak | Core 4 final illness |
|---|---|---|---|---|
| gemma4-31b | partly (E3 and E4, the same sky recalled; not E1 or E2) | yes | yes | no |
| gpt-oss-20b | no | no | no | no |
| qwen3.6-35b-a3b | no | no | partly (E8) | no |
| qwen3.8-27b | yes | yes | yes | partly (E11; not E12 or E14) |

**No session acquired evidence for all four stages.** qwen3.8-27b came closest: three stages in full, and one of the
final illness's three passages.

## Answer quality (rubric)

**No answer was submitted, so there is nothing to score.**
- **The rubric's status:** each session is *Unsubmitted*, by `step_limit` for three and *Failed* (a provider error)
  for gpt-oss-20b. The rubric does not score either ("—").
- **Completion:** 0 of 4.
- **End-to-end quality:** 0 for every model.

**Prior knowledge is visible in the reasoning, not as an answer.** For example, qwen3.6-35b-a3b's first response
said: "If not, I can answer from general knowledge". No session presented such knowledge as its answer, because
none answered.

## Comparison with earlier W3 results

**The earlier W3 answers from these models came from YADA's production agent:**

| Model | run-005 (2026-11-26; three judges) | eval-2026-11-29 (revised) | regression 2026-12-16 | **Exp 013 (laboratory)** |
|---|---|---|---|---|
| gemma4-31b | 0.92 | 0.90 (273 s) | 0.84 | **unsubmitted, 505 s** |
| gpt-oss-20b | 0.25 (wrong scenes cited) | — | — | **failed** |
| qwen3.6-35b-a3b | 0.80 | 0.78 (117 s) | 0.66 | **unsubmitted, 118 s** |
| qwen3.8-27b | 0.86 | 0.86 (914 s) | 1.00 | **unsubmitted, 710 s** |

**What differs, so the scores are not comparable as a measure of the same thing:**
- **The architecture:**
  - **Before:** the production agent, with the document already ingested and indexed. It had search tools returning
    relevant passages, range reads, cited answers through the curated context workflow, and pauses and resumes.
  - **Here:** `bash` only, over the raw PDF, with no index and no citation mechanism.
- **The limits:**
  - **Before:** steps per process with resumes, which let sessions continue.
  - **Here:** a hard 20-response limit.
  - In both, the window was 262,144 for these three models; gpt-oss-20b ran at 32,768.
- **The judging:**
  - **Before:** blinded agent or human judges.
  - **Here:** nothing to judge.
- **The sample:** one session per model each time.

**Observed:**
- Given an index and search tools, all three larger models answered W3 at 0.66–1.00.
- Without them, in 20 responses of `bash`, none finished.
- qwen3.8-27b, which acquired the most evidence here, also scored highest in the latest production evaluation.

## What this shows, and what it does not

**Observed:**
- **Context was not the constraint.**
  - The prompts peaked at 7–10% of the 262K windows.
  - Nothing was truncated, and every request was verified as fitting by replay.
  - The response limit ended every session that ran normally.
- **Context observability works.**
  - Occupancy, remaining capacity, output use and termination are recorded for every response.
  - Suspected truncation is flagged from the reported counts.
  - Confirmed truncation is established independently by replay. Here, every replay fitted.
- **The enriched environment was used for access.**
  - PyMuPDF opened and searched the 2,043-page PDF within the 30 s limit.
  - One model kept a full-text extraction in the workspace and navigated it with `grep` and `sed`.
- **Acquiring evidence across a long document took more than 20 responses for every model.**
  - The best session acquired evidence for three of four stages.
- **The searches followed the models' memory of the book.** The translation's "Andrew" was found by gemma4-31b at
  response 7. Remembered scene locations and wording sent qwen3.6 and qwen3.8 into unproductive searches.

**Not shown:**
- **What any model would have answered,** or whether an answer would have been grounded.
- **Whether more responses would have produced answers.** This experiment cannot say.
- **Behaviour near a context limit,** including gpt-oss-20b's: no session approached one.
- **Variation:** one session per model.
