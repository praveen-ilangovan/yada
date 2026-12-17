You are an independent judge for a small retrieval experiment. Work only from one file, and do not open any other file in the repository or elsewhere (in particular, do not look for keys, run folders, session logs, earlier verdicts or other answers' metadata).

Input: /Users/praveenilangovan/playground/yada/eval/experiments/table-raw-baseline/runs/bert/repeat-001/judging/packet.json

It contains:
- `tables_as_parsed`: the 8 tables of the BERT paper (Devlin et al.) exactly as a PDF parser extracted them (flat text; rows may run together on one line; the caption is the last line).
- `questions`: 24 questions, each with `expected` (the reference answer from the source) and `evidence` (where in the source it is). `gold` lists the tables that hold the answer. `need` is the kind of question.
- `answers`: 144 answers (six per question, from different systems or runs, shuffled; you are not told which is which and must not try to infer it).

Task, judge every answer. For each, decide `verdict`:
- `correct`: states the expected answer (or an equivalent, e.g. same numbers), with no material error;
- `partial`: some of the expected answer, or right with a material omission or a minor error;
- `wrong`: a materially wrong answer (wrong number, wrong table, wrong conclusion), including confidently answering with invented content;
- `not_found`: says it could not find the information.
Also record `evidence_ok`: true if the answer supports its claim with the right source content (it quotes or refers to the table or passage that holds the answer); false if it cites nothing relevant or the wrong place; null if you cannot tell. Give a one-sentence `reason` that quotes the decisive words of the answer (under 25 words of quotation).
Judge content, not style or length. Be strict about numbers. Judge each answer on its own merits against the question's `expected` and the parsed tables, consistently across all six answers of a question.

Write your result as JSON to /Users/praveenilangovan/playground/yada/eval/experiments/table-raw-baseline/runs/bert/repeat-001/judging/verdicts.json with this shape:
{"judge_notes": "<anything general you want to say, e.g. ambiguities in the reference answers>",
 "answers": {"X…": {"question_id": "...", "verdict": "...", "evidence_ok": true, "reason": "..."}, ...}}
Include all 144 answers. If you believe a reference answer (`expected`) is itself wrong according to the parsed tables, say so in judge_notes and judge against what the source supports, noting it in that answer's reason. You may work through the questions in order and write the file once at the end (or build it incrementally), but the final file must contain all 144.

Reply with a short summary: counts per verdict and any reference answers you disputed.
