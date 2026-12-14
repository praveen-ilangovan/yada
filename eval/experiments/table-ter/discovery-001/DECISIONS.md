# Discovery 001: caption and footnote decision for T03 (recorded before the run)

**Decision: T03's caption and footnote are both excluded, from D and from E.** The run uses `representations/T03/D.txt`
and `E.txt`, which hold the table's cells only, as PGS's and T05's do. The `captioned/` variants are kept for the
record and are not used.

## What was checked

The reviewers' condition: include a field only if YADA's ingestion can obtain it **and** associate it with this
table reliably, without information that exists only in a manually prepared experimental artefact.

1. **Which renderings.** The scope is Markdown and DOCX, so T03 was parsed in both of Experiment 01's renderings,
   `documents/md/t03_hierarchical_quarters.md` and `documents/docx/t03_hierarchical_quarters.docx`, with YADA's
   production parsers. The parsers were only read and run; nothing was changed or stored.
2. **What ingestion produces.** The two renderings give the same block sequence: one section (the heading
   "Installations by region") holding five blocks:

   | Block | DOCX source (paragraph style) | Markdown source | Content |
   |---|---|---|---|
   | body | `Normal` | plain paragraph | "Installers report every heat pump they commission…" |
   | body | `Caption` | `**Table 3. …**` | the caption |
   | table | `w:tbl` | pipe table | the table |
   | body | `TableNote` | plain paragraph | "[p] Provisional: Q4 2026 figures will be revised when late returns arrive." (DOCX: "p Provisional: …") |
   | body | `Normal` | plain paragraph | "The grant scheme … closed at the end of June 2026." |

   - **Available:** yes. Both texts are persisted, as body blocks with their text in units.
   - **Associated with the table:** no. YADA's DOCX parser reads a paragraph's style only to find headings, then drops
     it: "Caption" and "TableNote" are extracted, not persisted (see the PGS inventory, §6). The Markdown parser has no
     caption construct at all. Nothing in YADA links either block to the table.
   - **The footnote is not a footnote.** In both renderings it is an ordinary paragraph after the table. It is not a
     Word footnote (`w:footnote`; the DOCX has no footnotes part), so YADA's handling of footnotes as furniture blocks
     does not apply either.
3. **Association by position.** "The paragraph just before the table is its caption, the one just after is its note"
   would be a new rule, and the instruction was not to implement new caption or footnote extraction. It would also be
   a guess:
   - Nothing distinguishes a caption or note from neighbouring prose in what YADA keeps; T03's section has prose on
     both sides of the pair.
   - In validation 009, CB8's section held every caption of Appendix B (B-1 to B-10), and nothing marked which was its
     own. Block order (validation 010) happened to put "Table B-8 …" immediately before the table, but that is a
     property of that document, not something YADA records or checks.
4. **The approved descriptor assembly** (validation 010/011) does not associate captions either. It supplies the
   containing section's blocks in document order and marks only the target table ("Do not manually identify or
   associate captions"). The caption reaches the descriptor as surrounding section text, unlabelled. Here, surrounding
   prose is excluded as document-level context, so that route is closed too.
5. **Where the fields came from in the proposal.** `captioned/` used the `caption` and `footnotes` fields of Experiment
   01's inventory (`inventories/t03_hierarchical_quarters.json`). Those fields are constructed ground truth: a
   manually prepared artefact, which is exactly what the condition rules out.
6. **One related note, kept as is.** The table's own header cell "Q4" carries the note marker. Experiment 01's logical
   model (the approved source of T03's structure) writes it "Q4 [p]", which D and E keep. The DOCX writes it "Q4p" and
   the Markdown "2026 Q4 [p]". The marker is cell content in every rendering, so it stays, but its explanation does
   not.

## Questions affected by unavailable source information

The approved questions are unchanged. The results report these limitations separately from failures of D or E, as
**source limitations**: a failure of both representations on these questions says nothing about the representations.

| Question | What is missing | Effect |
|---|---|---|
| H1 "heat pump installations across different regions" | The topic: "heat pump" and "installation" appear only in the caption | Topical match through the cells is impossible; only "regions" can match |
| H5 "uptake of low-carbon home heating in the Capital District" | The topic, as in H1 | Only "Capital District" can match |
| H6 "late-2026 figures provisional or likely to be revised" | The footnote's text ("Provisional… will be revised") | Only the marker "[p]" on 2026 Q4 remains; its meaning is not in the table |
| H2, H3, H4 (by-year change; Q3 2026 by region; River Delta 2025) | The word "installations" | Partly affected: their structural targets (the change column, 2026 › Q3, River Delta 2025) are in the cells, but nothing says what is counted |

T05 has no caption or footnotes, so nothing is excluded for it under this decision. Its topic words ("Line 4
shuttle", the validity dates) are only in surrounding prose, which the approved design excludes. S1 ("a timetable for
getting to the airport by public transport") is the T05 question most exposed to that, and is flagged in the same way:
**context excluded by design**, not a representation failure.
