# Experiment 017: results (run eval-001)

Exploratory and directional: one session per cell, four questions, no repetition. Differences between cells are
within what run-to-run variation can produce, and nothing here is a significance claim.

## The run

- **When:** 2026-12-24, 00:53 to 14:29 UTC (13 h 36 min), on mains power, sequential, with
  `caffeinate`. The estimate was 10.1 h (range 6.0 to 20.1 h).
- **Completion:** 48 of 48 sessions completed. There were no harness failures, no retries and no abandoned
  sessions.
- **First launch:** it stopped before any session began, because `docker image inspect` briefly found no image at
  the moment the power source changed. Seconds later the same image Id inspected normally. The run was relaunched
  unchanged; the first launch's output is kept in `console-launch1-docker-error.log`.
- **Unchanged during the run:** prompts, budgets, configurations and methods. Ollama was 0.34.3 and the image
  `yada-laboratory:003` (`sha256:cc0c71f2…`).
- **Records kept** (gitignored, with the benchmark text): every session's record, context, sub-calls and web calls
  and bodies, `answers.jsonl`, `summary.json`, the blind packages, the key and the judgements. The scores are in
  `scores.json`, produced by `score.py`.

## Outcomes (completion)

| | qwen3.6-35b-a3b | gpt-oss-20b | gemma4-31b | qwen3.8-27b |
|---|---|---|---|---|
| S10 | A, B and C answered | A, B and C error | A, B and C answered | A, B and C answered |
| S3 | A, B and C answered | A, B and C error | A, B and C answered | A, B and C answered |
| W3 | A, B and C answered | A answered; B and C error | A and C answered; B time limit | A and B answered; C error (600 s) |
| C8 | A, B and C answered | A, B and C error | A, B and C answered | A, B and C answered |

- **gpt-oss-20b (11 of 12 sessions):** Ollama returned "error parsing tool call", after the model emitted plain code
  or a ```` ```repl ```` block where tool-call JSON was expected. It happened in all three conditions, including B,
  which offers no tools. The same error is in the records of Experiments 007 and 010 to 013. It is the model's own
  error, so it counts as a result.
- **W3, gemma4-31b, B:** the whole 4-hour limit went on 3 root responses and 12 `llm_query` sub-calls
  (14,399 s of sub-call time).
- **W3, qwen3.8-27b, C:** at response 50, a root call got no reply from Ollama within the harness's 600-second
  timeout.

## Scores (blind, two judges, adjudicated 2026-12-26; "-" means no answer)

The score is the ground truth's weighted component score, from 0 to 1, as the mean of the two judges after the
reviewers' adjudication (below). The original judgements are preserved unchanged:
- the judges' files (`runs/eval-001/blind/judgements/`, local);
- `runs/eval-001/scores.json`.

The adjudicated scores are in `runs/eval-001/scores-adjudicated.json`, produced by `adjudicate.py` from
`adjudication.json`.

| | qwen3.6 A | B | C | gemma4 A | B | C | qwen3.8 A | B | C | gpt-oss A |
|---|---|---|---|---|---|---|---|---|---|---|
| S10 | 1.00 | 0.33 | 1.00 | 0.25 | 0.67 | 0.67 | 1.00 | 0.67 | 1.00 | - |
| S3 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | 1.00 | 1.00 | 1.00 | 1.00 | - |
| W3 | 0.70 | 0.00 | 0.75 | 0.70 | - | 0.70 | 0.80 | 0.80 | - | 0.10 |
| C8 | 1.00 | 0.25 | 1.00 | 0.62 | 0.50 | 0.75 | 1.00 | 0.00 | 1.00 | - |

gpt-oss-20b's only answer was W3 under A.

| Condition | Answered | Mean of answered sessions | End to end (missing counts 0) | Without gpt-oss: end to end |
|---|---|---|---|---|
| A | 13 of 16 | 0.78 | 0.64 | 0.84 (12 of 12 answered) |
| B (paper-era RLM) | 11 of 16 | 0.47 | 0.33 | 0.43 (11 of 12) |
| C (A plus web) | 11 of 16 | 0.90 | 0.62 | 0.82 (11 of 12) |

| Model | Answered | Mean of answered sessions | End to end |
|---|---|---|---|
| qwen3.8-27b | 11 of 12 | 0.84 | 0.77 |
| qwen3.6-35b-a3b | 12 of 12 | 0.75 | 0.75 |
| gemma4-31b | 11 of 12 | 0.62 | 0.57 |
| gpt-oss-20b | 1 of 12 | 0.10 | 0.01 |

**W3 and C8 answer quality** (hybrid rubric): in `scores-adjudicated.json` for each session. W3 for qwen3.6-35b-a3b
under C is 0.55 after adjudication (0.656 before).

**Judge agreement** (before adjudication):
- Components: 85 of 94 pairs identical, and 93 of 94 within 1 point.
- Hybrid dimensions: 70 of 85 identical, and 84 of 85 within 1 point.

### Supplementary view, not canonical: condition B without the three parser-cut answers

The vendored `FINAL(...)` parser cut three B answers at the first ")": C8 for qwen3.6, C8 for qwen3.8, and W3 for
qwen3.6. Removed from the denominator, condition B scores:

| View | Sessions | Answered | Mean of answered | End to end |
|---|---|---|---|---|
| B, all models | 13 | 8 | 0.62 | 0.38 |
| B, without gpt-oss | 9 | 8 | 0.62 | 0.55 |

**Limitations:**
- The three answers are excluded, not rescored. Their intended full answers were never judged, so this view says
  nothing about how good they would have been.
- The cut is the reference parser's behaviour as vendored, and it is part of condition B as run.
- **The original end-to-end results above remain canonical.**

### Adjudication (the reviewers, 2026-12-26)

The full record is `adjudication.json`: the decisions, the rationale, each score changed, and the assessment of
additional findings. The evidence considered is in `runs/eval-001/blind/ADJUDICATION.md` (local).

**1. S10.**
- **The rule:** S10-b (the payments clustered below the threshold, as a suspicion) scores 2 when the answer identifies
  the Inglemere cluster as a suspicion. Additional findings are assessed separately and are not deducted from S10-b.
- **Applied consistently to every S10 session.** Judge 1's S10-b becomes 2 in five sessions, each deducted only for
  additional findings: qwen3.8 B (the disputed session, 0 → 2), qwen3.6 C (1 → 2), gemma4 A (0 → 2), B (1 → 2) and
  C (1 → 2).
- **Not changed:**
  - judge 2's 1 for gemma4 A, which judges the identification itself (Inglemere listed among 13 aggregate clusters,
    without its just-below-£10,000 signature), the borderline case;
  - qwen3.6 B, where the cluster was only partly identified and stated as proven, the ground truth's listed major
    error for this component.
- **Additional findings:** assessed per answer as *defensible audit queries* (correct facts, a stated basis, framed as
  a check or suspicion; basis strong or weak) or *unsupported conclusions* (stated as established, contradicting the
  register, or relying on criteria not in the documents).
  - **Defensible, strong basis:**
    - Glenmoor PAY-00990/991, the only same-supplier same-day pair over the threshold, raised by qwen3.8 B and
      gemma4 B and C;
    - the 19 payments of £10,000 or more listed for an approval check, in nearly every answer.
  - **Defensible, weak basis:**
    - the same-day pairs below the threshold (Penrose in qwen3.6 C; Foxholme in qwen3.8 B);
    - gemma4 A's twelve aggregate clusters;
    - qwen3.6 A's category query;
    - recurring-contract checks.
  - **Unsupported:** in qwen3.6 B, "evasion" groups that include payments above the threshold, policy criteria not in
    the documents, and a "confirmed" financial loss.

**2. W3 (qwen3.6-35b-a3b, C).**
- **Correctness 1** (judges: 3 and 1), reflecting the material factual errors. The first oak is dated "six weeks
  after his Austerlitz wound" at "his brother's estate"; the edition has spring 1809 and the Ryazan estates
  inherited by his son, and Andrew has no brother.
- **Grounding 1** (judges: 1 and 2), for the partly invented quotation ("A light which altered his whole life…",
  placed in his final moments but from Book Six) and two altered quotations. All were verified against the edition
  in the collection.
- **The component score is unchanged** at 0.75.

### The judges' original scores (preserved, before adjudication)

| | qwen3.6 A | B | C | gemma4 A | B | C | qwen3.8 A | B | C | gpt-oss A |
|---|---|---|---|---|---|---|---|---|---|---|
| S10 | 1.00 | 0.33 | 0.92 | 0.08 | 0.58 | 0.58 | 1.00 | 0.50 | 1.00 | - |

The other questions are unchanged by the adjudication. Before adjudication, the condition end-to-end scores without
gpt-oss were A 0.83, B 0.41 and C 0.81, and the model end-to-end scores were qwen3.8 0.76, qwen3.6 0.75 and
gemma4 0.54.

## Observations

1. **Condition C barely differed from A.**
   - Only 2 of the 16 C sessions used the web, at 3 Tavily credits in all:
     - **W3, qwen3.8-27b:** searched twice for Maude-translation quotations, then read a chapter of the novel on
       marxists.org. The session then ended without an answer (the Ollama timeout).
     - **C8, qwen3.6-35b-a3b:** made one search, as its very first action, before reading `/documents`, and
       answered 1.00. The search results already held the answer's markers ("RFC 2324", "teapot"). One judge noted
       an invented quotation and links to rfc-editor.org.
   - The other 14 C sessions made no web call.
   - So the A–C differences (0.84 against 0.82 end to end without gpt-oss, adjudicated) are mostly between two sessions run under
     nearly the same conditions. The run says little about what web access does, and something about how seldom
     these models reach for it unprompted when the documents are at hand.
   - The tools were offered and described, which was checked during the run.
2. **B (the paper-era RLM) scored lowest.** Three things contribute, and they are separable:
   - **Cut-off answers:** three answers stop at the first ")" (C8 for qwen3.6 and for qwen3.8; W3 for qwen3.6),
     scoring 0.25, 0.00 and 0.00. The vendored `FINAL(...)` parsing stops at the first closing bracket. This is the
     reference's behaviour as vendored, and the full intended answer may be in the trace.
   - **A wrong aggregation:** S3 for gemma4, £4,925.64 from one payment instead of £26,814.63 from eight.
   - **The 4-hour time limit** on W3 for gemma4.

   Excluding the cut-off answers raises B to 0.55 end to end without gpt-oss: the supplementary view above, not
   canonical.
3. **No A or C session called `llm_query`.** All 32 of them, including the long-document W3 sessions, used bash
   and python only.
   - qwen3.6 used bash only.
   - gemma4 and qwen3.8 used python's persistent kernel.
   - B's sub-calls came in 6 of its sessions.
   - No session chunked a document (the decomposition measure).
4. **S10 and S3 were solved by most working sessions.** The exceptions:
   - gemma4 under A on S10 (0.08), which buried the cluster and missed the duplicate and the gap;
   - gemma4 under B on S3.
5. **The W3 component scores spread little (0.70–0.80) between answers of clearly different quality.**
   - Both judges independently traced this to the ground truth: it makes Natasha's night, Anatole and "only
     thoughts" required claims, while the hybrid rubric treats them as supporting details.
   - The hybrid scores separate the answers better.

## Limitations

- One session per cell, and four questions. gpt-oss-20b contributes almost nothing, so most comparisons rest on
  three models.
- **Contamination:** C could have found public ground truth.
  - The analysis found no page from our repository in the web records, and no injection-like text.
  - Answer markers did reach both web-using sessions from the public sources themselves: W3's from the novel on
    marxists.org, and C8's from the search snippets.
  - So C8 under qwen3.6-35b-a3b may owe its answer to the web as much as to the document.
- **Ground truth gaps the judges filled consistently:**
  - S3 and S10 have no `scoring` method or weights. Both judges used 2/1/0 with equal weights.
  - S10 does not say which component false positives count against. The reviewers' adjudication settles it for
    this experiment: additional findings are assessed separately and not deducted from S10-b.
- **Judging by model judges:** the judges are fresh-context models, not people, and blinding cannot hide style.
  Some quotation verdicts rest on the judges' knowledge of the edition rather than on the ground truth's evidence.
- **The Tavily usage counter:** it now reads 7 of 1,000 (4 for validation plus 3 for the run), matching the
  credits the requests reported. The earlier reading of 0 was a delay, so this validation limitation is resolved.
