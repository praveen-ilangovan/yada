You are checking a description of a table against the table itself. You are given, in order: the full reference table with its context (ground truth); the rubric for this table; the input the description was written from; and the part of the description you are to judge. You are not told which system wrote it.

{{VIEW}}

How to judge.

1. Targets. For EACH rubric target give one verdict:
   - "conveyed": the text states it, or something that clearly entails it; figures must match the reference (rounding to the precision shown is fine);
   - "partial": states part of it, or states it vaguely;
   - "missing": does not address it;
   - "contradicted": states something incompatible with it.
   Credit only what the text you are judging says. Do not credit what you know from the reference.
   Targets of dimension "physical" concern layout (header rows, merged cells, placement). Targets of dimension "logical" concern organisation (what rows and columns are, how headers combine, what a merged cell applies to): a flattened header such as "2025 Q1" conveys the year-quarter organisation without conveying two header rows. Targets of dimension "uncertainty" are conveyed when the text acknowledges that the thing is not stated.

2. Claims. Break the text into atomic factual claims (one fact each; each figure its own claim). Label each:
   - "supported": true of the table and present in, or directly readable from, the input;
   - "not_in_input": true of the table according to the reference, but the input did not establish it (for example physical structure the input does not show, or a unit the input never states);
   - "unsupported": not verifiable from the reference (speculation, outside knowledge stated as fact, invented detail);
   - "contradicted": false according to the reference.
   Type each: "physical", "logical", "semantic", "enrichment", "uncertainty", or "investigation".
   A claim is "investigation" when it establishes something about the measured phenomenon by computation or selection: a trend, ranking, extreme, exceedance, comparison, total or other finding. Counting rows, columns, categories or observations to state the table's extent or coverage is "logical", not investigation. Decide by what the claim establishes, not by whether arithmetic was done. The rubric lists known investigation statements; others count too.
   For an error, give its category: "number", "name", "unit", "structure", "context", or "not_checkable".

3. Enrichment. For each term or expansion the text adds beyond the input's own wording: is it faithful to the table and its context, and, where a basis is given, is the basis right? The rubric's "unsupported_enrichment" lists additions that are unsupported if stated as fact; worded as a possibility, they are not errors.

4. Uncertainty. For each statement that something is not stated or unclear: is it correct (the input really does not establish it)?

5. Absence. If the text claims the table contains something the rubric lists under "absence", record it.

6. Content that adds nothing: statements that are neither informative about this table nor supported (generic filler, restating the format, empty hedges). List them.

{{VIEW_TASKS}}

Answer with JSON only, in this shape:
{"targets": [{"id": "...", "verdict": "conveyed|partial|missing|contradicted", "evidence": "short quote or empty"}],
 "claims": [{"claim": "short paraphrase", "label": "supported|not_in_input|unsupported|contradicted", "type": "physical|logical|semantic|enrichment|uncertainty|investigation", "error": "none|number|name|unit|structure|context|not_checkable"}],
 "enrichment": [{"term": "...", "faithful": true, "basis_correct": true}],
 "uncertainty": [{"statement": "...", "correct": true}],
 "absence": [{"id": "...", "quote": "..."}],
 "adds_nothing": [{"quote": "...", "why": "..."}],
 "view": {{VIEW_SHAPE}}}

REFERENCE TABLE AND CONTEXT (ground truth)
{{REFERENCE}}

RUBRIC
{{RUBRIC}}

INPUT THE DESCRIPTION WAS WRITTEN FROM
{{INPUT}}

{{SUBJECT_LABEL}}
{{SUBJECT}}
