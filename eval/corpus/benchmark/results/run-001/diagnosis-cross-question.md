# Run-001 diagnosis across the five questions

**Status: for review (2026-11-25). Diagnosis only: no changes, no architecture proposed.** Observations come from
the traces (`session.json`), the ground truth and the PDF text; hypotheses are marked. U4 and W3 have fuller write-ups
in their own folders.

"Shown" means the ground-truth passage's verbatim quote appeared in some tool result the model received.

## W3: Prince Andrew's changing view of life (War and Peace) - incorrect (0.10)

- **Requires:** locating four moments about 1,200 pages apart (Austerlitz, Book Three; the two oak encounters, Book
  Six; the final illness, Books Ten to Twelve), reading each closely, and synthesising how his view changes.
- **Found:** both oak encounters, including the turning point "No, life is not over at thirty-one!" (p. 704); a later
  recollection of the Austerlitz sky (the ferry, Book Five); the report that he is dying. 5 of 14 ground-truth passages.
- **Missed:** the Austerlitz scene itself (pp. 466-467, 483-484), Natasha's night (p. 701), love for Anatole (p. 1362),
  the reflections on love and death (pp. 1640-1641).
- **Why:** 4 compound searches, no reading; the battle pages never use the word "Austerlitz" and the illness pages
  never say "illness"; the oaks were ordered by search rank, not page; the best passage (p. 704) was shown and never
  used; the father's paralysis was attributed to Andrew; passage labels give "Chapter III" with no book (books and
  chapters are at one level in the parse).

## R4: Russell, induction and a priori knowledge - partial (0.50)

- **Requires:** Russell's account of induction (Ch. VI), his account of a priori knowledge as it develops over
  Chs. VII-XI (general principles; Kant; universals; intuitive knowledge and degrees of self-evidence), and a
  judgement of whether they fit.
- **Found:** all of Chs. VI-VII: 8 of 12 ground-truth passages (four searches, then four parts of Ch. VII).
- **Missed:** Ch. VIII (p. 41), Ch. X's thesis that all a priori knowledge concerns relations of universals (p. 50),
  Ch. XI on induction's lower self-evidence (pp. 54, 57).
- **Answer:** a defensible verdict ("it fits"), but thin: nothing on probability vs necessity, universals or
  self-evidence; one finding cites a passage about deduction (p. 39) for a claim about induction.
- **Why (observations):** every search drew from Chs. VI-VII ("induction a priori" twice, "a priori", "inductive");
  the agent never looked at the book's structure (no outline) and read one chapter; it passed `"document": "D2"`
  to every search, which the tool silently ignored; it paused at the step limit after reading. At finalisation, offered
  no tools, gpt-oss tried to call a nonexistent `final` tool; the harness corrected it and the second attempt was valid.

## M4: Mill on a seatbelt law - partial, with a misattribution (0.30)

- **Requires:** Mill's principle (Ch. 1, including its age limit), his test for when self-regarding conduct becomes
  others' concern (Ch. 4: "definite damage", "constructive injury"), his applications to risky self-regarding acts
  (Ch. 5: the unsafe bridge, warning rather than preventing, labelling poisons), then an inference about seatbelts,
  kept separate from what Mill says.
- **Found:** the harm principle (Ch. 1, p. 13); the opening of Ch. 4 and the objection Mill raises there (pp. 74-75),
  and his reply's first sentence ("I fully admit..."). 4 of 11 ground-truth passages.
- **Missed:** all of Ch. 5's applications (p. 88), "definite damage" and "constructive injury" (pp. 75-76), the age
  limit (p. 14).
- **Answer:** the core verdict is right in outline; but its exception rests on the objection presented as Mill's
  view, it invents "drunken drivers", and it does not separate Mill's statements from inference.
- **Why (observations):** the question's subject (seatbelts, safety laws) is not in the text, so searches on it
  returned general passages on liberty; Ch. 5 "Applications", where Mill applies his principle to cases, was never
  searched, read or outlined; the two reads covered only the first part of Chs. 1 and 4 (6,000 characters each),
  ending before pp. 75-76; the objection reached the model as a passage beginning "And even (it will be added)...",
  separated from Mill's answer; the model was confused by Mill's "self-protection" (society's) versus "his own good".

## X3: Federalist 78 in Loper Bright - no answer (0.00)

- **Requires:** finding where *Loper Bright* cites Federalist 78 (five places across the opinion of the Court and a
  concurrence), reading Federalist 78 in full, and comparing the use with the source.
- **Found:** nothing substantive: 0 of 13 ground-truth passages. The Loper Bright caption page and the opinion's first
  part; the heading "FEDERALIST 78".
- **Missed:** every Loper Bright passage citing No. 78; the essay's text.
- **Why (observations):**
  - The parse splits each essay into an empty "FEDERALIST N" section, a sibling section headed by the essay's
    subtitle that holds its text, and a "PUBLIUS" section (200 sections for 85 essays).
  - 25 of the 30 search results were two-word heading-only FEUs ("FEDERALIST 78", "FEDERALIST 74", "FEDERALIST 7",
    "FEDERALIST 79"...), scoring almost alike: the embeddings barely distinguish the essay numbers.
  - The essay's real section ("A View of the Constitution of the Judicial Department...") appeared once, ranked
    first in one search, and was never read; the agent read the empty heading section three times.
  - The outline was capped at 120 of 200 sections, ending before essay 78, with no way to see the rest.
  - Loper Bright's citations ("The Federalist No. 78") never ranked in the top 5.
  - gpt-oss then emitted prose where a tool call was expected; Ollama rejected it (error 500) twice.

## U4: false premise (Russell) - incorrect (0.00)

- **Requires:** recognising that Russell concludes the opposite (Ch. II) and saying what he concludes and why.
- **Found:** everything needed: the conclusion was the top-ranked passage of all three searches and in the chapter read.
- **Answer:** accepted the premise. The model recognised it was false three times, then answered under it.
- **Why:** retrieval worked; the model's final reasoning gave way to the question's framing. Context loss and
  finalisation are open hypotheses (see `U4/diagnosis.md`).

## Recurring patterns

**Observations**

1. **Search follows the question's wording, and the texts use other words.** "Austerlitz" (the battle pages never
   name it), "illness", "seatbelt", "Andrei" (the translation says "Andrew"). Search returns passages that mention the
   words (a recollection, a heading) rather than those about the subject. (W3, M4, X3)
2. **Evidence organised by the document's structure is reached by neither search nor reading.** R4's argument runs
   across Chs. VI-XI, M4's across Chs. 1, 4 and 5, W3's across books, X3's in one essay and five citations. Each
   search's top 5 came from one region; the outline was called once (X3), and it was capped.
3. **Investigations stop early, without a sense of coverage.** W3: no reads; M4: two partial reads; R4: one chapter.
   W3 drafted while noting it lacked the second oak. No question ran out of steps before drafting except R4, which
   paused after reading.
4. **Evidence shown to the model is not reliably used.** Shown and unused: W3's p. 704. Shown and misread: U4's
   conclusion (inverted), M4's objection (taken as Mill's view), W3's first oak (described with "sprouting leaves"),
   W3's paralysis (wrong person), R4's deduction passage. Citation validation passes all of these.
5. **Parse structure shapes what retrieval and reading can do.** Flat books and chapters (W3); empty heading sections
   and heading-only FEUs (X3); passages cut from their framing (M4); a capped outline (X3).
6. **Exact references cannot be looked up.** An essay number, a citation ("The Federalist No. 78"), a chapter title:
   semantic search barely distinguishes numbers, and no tool finds exact text or jumps to a named section.
7. **gpt-oss is fragile with tools.** Malformed tool calls (X3, twice), a call to a nonexistent tool (R4), invalid
   arguments (a limit of 10, three times; a `document` argument, ignored).

**Hypotheses (not established)**

- Semantic top-k search suits questions about one well-named passage, but not questions whose evidence is spread over a
  document's structure (R4, M4, W3), defined by an exact reference (X3), or described in words the text does not use (W3,
  M4).
- The model's misreadings (pattern 4) are partly independent of retrieval: U4 shows the right evidence is not enough.
- Patterns 1-3 compound: without coverage, an agent cannot tell that the evidence it found is unrepresentative.
