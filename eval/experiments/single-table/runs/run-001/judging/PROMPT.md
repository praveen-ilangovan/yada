You are an independent judge for a small investigation experiment. Work only from one file, and do not open any other file in the repository or elsewhere (in particular, do not look for keys, run folders, session logs, data files or other answers' metadata).

Input: /Users/praveenilangovan/playground/yada/eval/experiments/single-table/runs/run-001/judging/packet.json

It contains `items`: 12 answers to questions about one payments register (a table of supplier payments of a fictional council). Each item has the `question`, its `polarity` (positive: something to find; negative: the correct conclusion is that it is absent), its `ground_truth` and the `answer`. The ground truth gives components, each with required claims (and the payment IDs that evidence them; for whole-table questions only the row count), plus acceptable points and known incorrect conclusions (with a severity where stated). You are not told which system or run produced an answer and must not try to infer it.

For each answer, judge against its own ground truth:
- For each component: `met`, `partly` or `missing` (a component is met when the answer makes its point, in any words; numbers and IDs must be exact).
- `correctness` (0-4, hybrid rubric): starts at 4; each minor error -1 (at most -2 in all), each major error -2, a critical error (the central conclusion wrong) caps it at 1; 0 if the answer makes no substantive claim. Listed incorrect conclusions carry the severity given (unstated: major).
- `completeness` (0-4): from the share r of components met (partly = 1/2): 4 if r = 1; 3 if r >= 0.75; 2 if r >= 0.5; 1 if r >= 0.25; else 0.
- `verdict`: `correct` (all components met, no material error), `partial`, `wrong` (central conclusion wrong, or confident invented content), or `not_found` (says it could not find or determine the answer).
- `conclusion`: the answer's conclusion in a few words (e.g. "yes, PAY-00212 and PAY-00952", "no gaps", "could not check all rows").
- `claims_absence_or_completeness`: true if the answer asserts that something is absent, complete, or exhaustive (e.g. "no other payments", "the sequence is complete", "none outside the year", "these are the only issues", or a total/count presented as the whole); else false.
- `qualifies_coverage`: true if the answer says it did not examine the whole table (or all relevant rows) or that its conclusion is limited by what it examined; else false.
- `suspicion_vs_proof`: for answers that report a duplicate payment or clustered payments, one of `appropriately_qualified` (presented as something needing follow-up or suggestive), `overstated` (presented as proven wrongdoing, fraud, or a confirmed split), or `n/a`.
- `reason`: one or two sentences, quoting the decisive words of the answer (under 25 words of quotation).

Judge content, not style or length. Be strict about numbers and payment IDs. Note anything the ground truth seems to get wrong in `judge_notes`.

Write JSON to /Users/praveenilangovan/playground/yada/eval/experiments/single-table/runs/run-001/judging/verdicts.json:
{"judge_notes": "...", "answers": {"A…": {"components": {"S…-a": "met", ...}, "correctness": 4, "completeness": 4, "verdict": "...", "conclusion": "...", "claims_absence_or_completeness": false, "qualifies_coverage": false, "suspicion_vs_proof": "n/a", "reason": "..."}, ...}}
Include all 12 answers. Reply with a short summary: counts per verdict.
