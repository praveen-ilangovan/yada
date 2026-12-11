# Experiment 02: methodological considerations (recorded 2026-12-11, before the run)

Recorded at the reviewers' request, before any search was run, to keep in mind when interpreting the results. They are
not reasons to change the approved descriptions, which are frozen (`FREEZE.json`).

1. **Combined effect.** The descriptions combine a natural-language representation of the table, expansions of its
   abbreviations and terminology, and relevant contextual enrichment. The experiment measures their combined retrieval
   value; it does not isolate the contribution of each.
2. **Statements about what is not stated.** Sentences saying that something is not stated (for example a metric, or
   what a duration refers to) may create semantic associations with concepts the table does not contain.
3. **Legitimate references to related concepts.** Some descriptions refer to related concepts because the table or its
   context does (for example SQuAD 1.1 in the description of SQuAD 2.0). This may affect how well retrieval tells
   near-miss tables apart.

Other recorded facts about the inputs:
- The descriptions were written by an independent agent that never saw the queries or gold labels, then revised by the
  same agent to apply the reviewers' decisions; the drafts (`descriptions/drafts/`), revisions (`descriptions/revised/`)
  and the coordinator's verification of added terms (`descriptions/VERIFICATION.md`) are kept.
- Descriptions, queries and gold labels are not to be changed in response to the results.
