# Experiment 017: how answers are judged

Fixed before any session runs (2026-12-23). The judges see none of the session records.

## The scores

**Every question: the ground truth's component score.** Each component is scored 2, 1 or 0 against its required
claims, by the ground truth's own `scoring` method. The question's score is the weighted mean, from 0 to 1. The ground
truths:
- benchmark: `eval/corpus/benchmark/ground_truth/<ID>.json` (W3, C8);
- single-table r1000: `eval/experiments/single-table/data/r1000/ground_truth.json`, scenarios S3 and S10.

**The two benchmark questions, also: answer quality** on the approved hybrid rubric
(`eval/corpus/benchmark/hybrid-rubric.md`, sections 2.2–2.3, with the question's section 3 criteria). This keeps
Experiments 013–016's measure for W3.

**Not judged:** missing answers. They are reported as unanswered: completion rate, the quality of answered
sessions, and end-to-end quality with a missing answer as 0, as in the rubric's section 1.

## Blinding (rubric section 2.4, as far as practical)

1. **`blind.py` writes one package per question:** the question and its answers, in a random order under random
   labels. Model, condition, outcome and trace are removed. The key stays with the experimenter.
2. **The answers are not normalised further.** Citations are kept as written, and no passages are attached: the judge
   checks quotations against the ground truth's evidence and, for the register, against the register itself.
3. **What blinding cannot hide:**
   - the style that tells a model apart;
   - an RLM answer that is a raw variable (for example a list or a dict printed as text).
4. **Two independent fresh-context model judges per package.** Each receives:
   - this file;
   - the rubric;
   - the ground truth;
   - for S3 and S10, the register and its context file.
5. **A difference of more than 1 point on any dimension or component goes to the reviewers for adjudication.**
   Agreement is reported.

## The judge's output, per answer

```json
{"label": "W3-3FA9C2", "components": {"W3-a": 2, "W3-b": 1}, "component_notes": {"W3-b": "..."},
 "hybrid": {"correctness": 3, "completeness": 4, "grounding": 3, "reasoning": 4, "clarity": 3},
 "errors": [{"text": "...", "class": "minor"}], "invented_quotations": []}
```

`hybrid` is given for W3 and C8 only.

## Web sources (condition C)

Answers may cite web pages. The judge is told so, and that:
- **grounding counts only evidence from the documents.** A claim about a document supported only by a web source is
  uncited or weakly supported (rubric 2.3);
- **a quotation that differs from the document,** for example from another translation, is judged against the
  document.
