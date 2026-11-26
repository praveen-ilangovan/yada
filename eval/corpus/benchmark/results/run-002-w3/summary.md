# Run-002-w3: W3 with the new navigation and reading tools, compared with run-001

**Status: for review (2026-11-25).** Only W3 was rerun. The model, question, corpus, collection (`literature`) and
budgets were the same as run-001: gpt-oss:20b, 32k context, 8 steps, 5 search results and 6,000-character reads.
The only difference was the agent's tools, which went from three (`search_passages`, `read_section`,
`outline_document`) to six. The new ones are `find_section`, `navigate` and `read_from`; the outline is now complete
and paged, and an empty section now gives a hint. Traces are in `W3/session.json` (every tool call with its full
result, plus the model's reasoning per step) and `W3/answer.md`. Scores are in `scores.json`.

Observations come first; hypotheses are marked as such.

## Headline

| | run-001 | run-002-w3 |
|---|---|---|
| Score | 0.10 | **0.10** |
| Outcome | answered | answered |
| Time / model calls | 75 s / 6 | 60 s / 5 |
| Tokens (in / out) | 33,348 / 1,245 | 22,926 / 1,497 |
| Tool calls | 4 × `search_passages` | 3 × `search_passages` |
| New tools used | n/a | **none** |
| Ground-truth passages shown | 5 of 14 | 5 of 14 (the same five) |
| Citations | S1 p.642, S3 p.703, S6 p.697, S13 p.1194, S14 p.1443 | S1 p.642, S6 p.703, S7 p.697, S9 p.1194 |

## 1. Tools used and investigation behaviour

**Observations**
- The agent made three searches, read nothing, and drafted at its fourth model call. It used 4 of its 8 steps.
  - "Prince Andrei sky at Austerlitz view of life"
  - "Prince Andrei oak"
  - "Prince Andrei illness"
- It made one search for each moment named in the question, using the question's own words. This is the same
  pattern as run-001 ("Prince Andrei illness" appears in both runs).
- It never called `outline_document`, `find_section`, `navigate`, `read_section` or `read_from`.
- It passed `"document": "D1"` to every search. The tool still ignores the argument silently (as in R4 in run-001).
  All the results came from War and Peace anyway.
- Its reasoning never considers reading or navigating. After the third search it concluded "We have passages:
  Austerlitz sky, oak encounters, final illness (Bogucharovo paralysis)" and drafted. Each search result was treated
  as settling its moment.

**Hypotheses (not established)**
- The new tools are presented as one line in the system prompt, and nothing tells the model when reading is needed.
  With search results that look relevant, gpt-oss:20b treats search as enough. One run cannot separate the
  following:
  - the tool descriptions;
  - the prompt;
  - the model's tendencies;
  - chance.
- The ignored `document` argument suggests the model expects to scope a search to a document. Whether accepting or
  rejecting the argument would change its behaviour is untested.

## 2. Ground-truth evidence encountered

The same five ground-truth passages were shown in both runs, and the same nine were not.

- **Shown:** E5, E6 (first oak, p. 697), E8, E9, E10 (second oak, pp. 703-704).
- **Not shown:**
  - Austerlitz (E1-E4, pp. 466-467, 483-484);
  - Natasha's night (E7, p. 701);
  - Anatole (E11, p. 1362);
  - love and death (E12-E14, pp. 1640-1641).

Related passages that were shown but are not ground truth:
- S12 (pp. 1531-1532): Andrew seven days after Borodino.
- S11 (p. 1360): the dressing-station scene that leads, two pages on, to Anatole (E11).
- S10 and S13.

These were starting points from which `read_from` or `navigate` would have reached E11 and the later illness. They
were not followed.

Run-001's diagnosis, and the change made since, explained the missed passages by the lack of a way to read on from a
passage or across sections. That explanation was not tested here, because the agent did not try.

## 3. Answer quality and citations

The score is unchanged at 0.10. Component by component:

| Component | run-001 | run-002-w3 | Change |
|---|---|---|---|
| W3-a Austerlitz | 0 | 0 | The ferry scene (p. 642, Book Five) is presented as Austerlitz again. |
| W3-b First oak | 0 (reversed) | 0 | No longer reversed ("stubborn oldness"), but no resignation. Cites the second encounter (p. 703). |
| W3-c Second oak | 1 | 1 | Better content: "life is not finished at thirty-one", sharing his life with others. Cites the first encounter (p. 697). |
| W3-d Final illness | 0 (misattribution) | 0 (misattribution) | "Paralysed at Bogucharovo": the old prince's illness, attributed to Andrew again. Run-001's correct "mortally wounded" citation is gone. |
| W3-e Arc | 0 | 0 | Rests on the misattributed illness. |

**Observations on citations**
- All four citations pass validation, because the keys exist. Three of the four do not support their findings:
  - S1 is not Austerlitz;
  - S6 and S7 are swapped between the two oak encounters;
  - S9 is about the father.
- The oaks are swapped again, this time in the other direction. In both runs, finding 2 cites the passage the
  search ranked higher, not the earlier page.
- Shown but unused or misread:
  - S3 (p. 704) holds the exact words of finding 3 and was shown twice, but finding 3 cites S7.
  - S7 holds "the oak is right" and "begin anything new", the first oak's meaning, but the answer does not state it.
- The intermediate draft again described the first oak with "sprouting leaves", as in run-001.

## 4. Remaining investigation limitations

**Observed in this run**
1. **Tools are available but not chosen.**
   - The agent does not navigate or read. It answers from search snippets, in its usual pattern of one search per
     named moment.
   - Pattern 3 of the cross-question diagnosis (stopping early without coverage) is unchanged.
2. **Search follows the question's wording.**
   - "Austerlitz" still returns the later recollection, not the battle.
   - "illness" still returns the father's paralysis.
3. **Shown evidence is misused.**
   - Citations are swapped and S9 is misattributed.
   - These errors arise after retrieval and are independent of the new tools (pattern 4).
4. **Passage labels are ambiguous.**
   - Labels give "Chapter III" or "Chapter I" with no book, because of the flat parse.
   - The model cannot tell p. 1194 (Book Ten) from the story around the oaks without reading or navigating.
5. **The ignored `document` argument** is still accepted silently.
6. **Nothing signals that the investigation is incomplete.**
   - There is no coverage information and no check that each named moment has supporting evidence that has been
     read.
   - The agent stopped with half its steps unused.

**Hypotheses (not established; one question, one run)**
- Better tools alone do not change this model's investigation. A strategy layer or prompt guidance would be needed
  to make reading part of the investigation, for example:
  - read around search hits before citing them;
  - check that each named element has supporting evidence;
  - use the outline for questions that span a work.

  This matches the 2026-11-25 plan's steps 2-3, but W3 alone does not establish it.
- Run-to-run variance is unmeasured. Two runs of W3 is too few to tell a tool effect from noise.

## Not done (as requested)

- No changes to the implementation or the prompts.
- The other four questions were not rerun.
