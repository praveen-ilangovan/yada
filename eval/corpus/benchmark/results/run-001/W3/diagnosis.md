# W3 diagnosis: why the answer was incorrect

**Status: draft for review (2026-11-24).** Observations are facts from `session.json`, the ground truth and the PDF
text; hypotheses are explanations not yet established. Nothing was changed or rerun.

Question: "Trace Prince Andrei's changing view of life through the sky at Austerlitz, the two encounters with the
oak, and his final illness." Run-001 scored 0.10. Event numbers refer to `session.json`'s event log.

## Observations

### The investigation

- **O1. Four searches, no reading.** The agent made 4 `search_passages` calls and no `read_section` or
  `outline_document` call, then drafted at its 5th model call (8 allowed): it was not stopped by the limit.
- **O2. Compound queries in the question's vocabulary:** "Prince Andrei sky Austerlitz oak encounters", "Prince
  Andrei oak again", "oak Austerlitz Prince Andrei", "Prince Andrei illness". This translation never uses "Andrei"
  (0 occurrences; "Andrew" 1,124).
- **O3. The model knew it lacked evidence and drafted anyway.** Its last reasoning before the draft (event 13):
  "second encounter S? maybe S? we saw S3 describes oak again. ... Compose answer."

### What was retrieved (17 passages)

| Ground-truth evidence | Retrieved? |
|---|---|
| Austerlitz sky (pp. 466-467, Book Three ch. XVI; pp. 483-484, ch. XIX) | **no** |
| First oak (p. 697, Book Six ch. I) | yes: S6 (and S8, p. 696-697, the approach to the forest) |
| Natasha's night (p. 701, ch. II) | no |
| Second oak (p. 703, ch. III) | yes: S3 |
| "No, life is not over at thirty-one!" (p. 704, ch. III) | **yes: S7, never used** |
| Love for Anatole (p. 1362, Book Ten ch. XXXVII) | no (S15, p. 1360, the start of the same scene, retrieved, unused) |
| Love and death as awakening (pp. 1640-1641, Book Twelve ch. XVI) | **no** |

- **O4. The Austerlitz battle pages never use the word "Austerlitz"** (pp. 465-467, 483-484: 0 occurrences), while
  the ferry scene with Pierre (p. 642, Book Five) says "for the first time since Austerlitz saw that high,
  everlasting sky". Searches combining "Austerlitz" and "sky" ranked the ferry scene first. The final-illness pages
  (1640-1641) never use "illness".

### How the evidence was interpreted

| Finding | Cited | What the cited passage says | Verdict |
|---|---|---|---|
| 1. "The sky at Austerlitz awakens a sudden, joyful hope" | S1, p. 642 | Two years later, at the ferry, Andrew sees "that high, everlasting sky he had seen while lying on that battlefield" and something "joyful and youthful" awakes | Real text, wrong scene: a later recollection taken as Austerlitz itself (event 4: "We got passages about sky at Austerlitz (S1)") |
| 2. "The first encounter with the gnarled oak suggests... growth and renewal" | S3, p. 703 | The return in June to the oak "that had made so strange and memorable an impression on him": the **second** encounter | Content matches the passage; the encounter is mislabelled first |
| 3. "The second encounter... still sprouting leaves, reinforces... new growth" | S6, p. 697 | The **first** encounter: the oak says "There is no spring, no sun, no happiness!", "scowling, rigid, misshapen, and grim" | Wrong order and inverted content: no leaves are sprouting; the passage is about refusal of spring |
| 4. "Prince Andrei suffers a severe paralysis" | S13, p. 1194 | "the old prince lay stricken by paralysis in the new house Prince Andrew had built" | Wrong person: his father |
| 4. "...later is described as mortally wounded" | S14, p. 1443 | The maid says of Prince Bolkonski, "They say he is dying" | Correct |

- **O5. The oak order followed the ranking, not the page order.** In the second search S3 (p. 703) ranked first
  and S6 (p. 697) second; the agent called S3 the first encounter. Page numbers were shown for every passage.
- **O6. No passage label gives the book.** Every passage was labelled only "Chapter N" (for example S3 and S6 as
  "Chapter III" and "Chapter I"). YADA's parse of this PDF puts books and chapters at the same level (385 top-level
  sections, 17 of them named "Chapter III"), so books never contain their chapters.
- **O7. The draft made the errors; finalisation kept them.** The draft (event 13) already swaps the oaks,
  attributes the paralysis to the prince and embellishes S13 ("the doctor notes a physical decline with no hope of
  recovery"; the passage says the doctor thought the restlessness "did not mean anything"). The final answer
  (event 15) compresses the draft without new errors.
- **O8. Context.** As in U4, only the latest model message kept its reasoning at the draft; but the first
  misreading (S1 as Austerlitz, event 4) was made with the search results in front of the model.
- **O9. Citation validation passed:** every cited key had been shown.

## Hypotheses (not established)

- **H1. Shallow investigation is the main cause of the missing evidence.** The agent stopped once each part of the
  question had some passage, without reading around them; reading Book Three or Book Twelve would have found the
  Austerlitz and final-illness passages. (Consistent with O1, O3.)
- **H2. Retrieval depends on the question's words.** Semantic search ranked passages that mention "Austerlitz" and
  "sky" (the ferry recollection) above the battle scene, which never names the battle (O4). Compound queries may
  dilute each part. (Untested.)
- **H3. Missing book-level structure makes chronology hard.** Without "Book Six" in the labels, the two oak
  passages look alike ("Chapter I", "Chapter III"), and ranking order may have stood in for story order (O5, O6).
  Page numbers were available, so at most a contributing factor.
- **H4. The model fitted passages to an expected narrative.** It described the first oak with "sprouting leaves" and
  the old prince's paralysis as Andrew's: misreadings of text it had, in the direction of the story it expected
  (as in U4, where it began from an assumed answer). (O4-O7.)
- **H5. The name mismatch ("Andrei" in the question, "Andrew" in the text)** may reduce retrieval precision. Weak:
  most retrieved passages mention Andrew. (Untested.)
- **H6. Reasoning-context loss** (O8) may have weakened the draft, but its causal role is no more established here
  than in U4.

## Open questions

- Would the same model, made to read the sections around each hit, recover the missing evidence (H1)?
- Do search rankings change with "Andrew", or with one topic per query (H2, H5)?
- Should the parse nest chapters within books (O6), independently of this question?
