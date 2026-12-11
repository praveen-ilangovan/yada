You are grading a description of a table against a ground-truth inventory. You are given the full table (with its caption, notes and surrounding text) as the reference, the inventory of facts, and the description.

For EACH inventory fact, decide one verdict:
- "conveyed": the description states the fact, or something that clearly entails it; figures must match the reference (rounding to the precision shown is fine).
- "partial": the description states part of the fact, or states it vaguely (for example the right extreme without its figure).
- "missing": the description does not address the fact.
- "contradicted": the description states something incompatible with the fact.
For facts with polarity "absent", the fact says what the table does NOT contain: the verdict is "contradicted" if the description claims the table contains it, otherwise "conveyed" (silence is fine).

Then list every OTHER factual claim the description makes that is not covered by an inventory fact, and classify each as:
- "supported": true according to the reference;
- "unsupported": not verifiable from the reference (speculation, outside knowledge, invented detail);
- "contradicted": false according to the reference.
Count each wrong figure as its own claim.

Answer with JSON only, matching this shape:
{"facts": [{"id": "<fact id>", "verdict": "conveyed|partial|missing|contradicted", "evidence": "<short quote from the description, or empty>"}],
 "other_claims": [{"claim": "<short paraphrase>", "verdict": "supported|unsupported|contradicted", "why": "<short reason>"}]}

REFERENCE TABLE
{{REFERENCE}}

INVENTORY
{{INVENTORY}}

DESCRIPTION
{{DESCRIPTION}}
