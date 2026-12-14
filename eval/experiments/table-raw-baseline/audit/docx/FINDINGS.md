# DOCX Raw representation: what is embedded, and why there are so many units

Status: **investigation only, for joint review.**
- **Unchanged:** the representation, the parser and the unit builder. Nothing was stored or embedded for this
  report.
- **Numbers.** From `analyse.py`, written to `analysis.json`. It uses YADA's DOCX parser and content reader read-only,
  and YADA's unit builder exactly as `run.py` uses it.
- **Earlier counts.** Ollama token counts per unit come from the earlier split probe (`../split_probe.json`).
- **Artefacts.** The sample tables' complete blocks and every unit are in `units/<sample>/` (`block.xml`,
  `unit-NNN.txt`).

## 1. From canonical block to Raw unit: the exact transformation

1. **Canonical content.** YADA's DOCX content reader returns a table block as "its `w:tbl`, nested tables included".
   These are the bytes of the element, "cut from its part unchanged: nothing is interpreted, joined or reformatted"
   (`src/yada/providers/parsers/docx/content.py`, module docstring).
   - Every cell's properties, every paragraph's and run's formatting, and Word's revision-session and paragraph
     identifiers (`w:rsid…`, `w14:paraId`, `w14:textId`) are kept.
   - There are no line breaks. Each table block is a single line of XML.
2. **Raw text.** These bytes, decoded as UTF-8. Nothing is added, removed or reordered.
3. **Units.** YADA's unit builder (`units.build_units`), with the configured 512-token budget and `approximate_tokens`,
   which is `ceil(characters / 4)`.
   - A unit may therefore hold at most **2,048 characters**.
   - The builder cuts at the most natural boundary that fits: blank lines, then line breaks, then sentences, then any
     whitespace, then characters. One-line XML has no blank lines or line breaks and almost no sentence ends, so cuts
     fall at the last space before the limit. That space is usually between two attributes inside a tag.
   - Only the whitespace at each cut is lost (checked for every table).
4. **Embedding.** Each unit's text, after YADA's document instruction (empty by default), with `num_ctx` 2,048. Ollama
   counts 153–1,481 tokens per unit for these documents, so no unit reaches the limit. XML tokenises at about 1.4–2
   characters per token, so the counter's 512 corresponds to roughly 1,000–1,500 real tokens.

## 2. Why 22 blocks make 1,171 units

**Units are a function of XML characters.** For a table of L characters the builder makes about L / 2,048 units.

| Document | Tables | XML characters | Units | Of which |
|---|---|---|---|---|
| Privacy Act | 10 | 1,537,549 | 761 | three endnote history tables (T8–T10): 1,418,740 characters, **700 units**; the seven substantive tables: 118,809 characters, 61 units |
| Concrete appendices | 12 | 824,822 | 410 | three mix-design tables (T1–T3): 420,388 characters, 209 units; nine result tables (B-2 to B-10): 404,434 characters, 201 units |

The unit count does not reflect how much the tables say. It reflects how much markup Word wrote around it.
- **Privacy Act T10** (amendment history) holds 1,718 cells of short text such as "am No 70, 2009". Its cell text is
  about 19,800 characters, but its XML is 900,234 characters.
- **A concrete result table** holds 100 cells, about 450 characters of cell text, in 42,000 characters of XML.

## 3. What the characters are

Share of each table's characters, by kind:
- **Cell text** is the content of `w:t`.
- **Formatting** is `w:rPr`, `w:pPr`, `w:tcPr`, `w:trPr`, `w:tblPr` and `w:tblGrid`: fonts, sizes, spacing, borders,
  widths, shading, styles.
- **Revision and identity** is `w:rsid…`, `w14:paraId` and `w14:textId`.
- **Structure** is the remaining tags of tables, rows, cells, paragraphs and runs.

| Tables | Cell text | Formatting | Revision and identity | Structure |
|---|---|---|---|---|
| Privacy Act, substantive (7) | 4.3–11.8% | 32–40% | 38–41% | 11–16% |
| Privacy Act, history (3) | 2.2–4.7% | 47–53% | 29–39% | 12–16% |
| Concrete, mix design (3) | 0.3–0.9% | 71–76% | 13–15% | 8–15% |
| Concrete, results B-2 to B-10 (9) | 0.8–1.1% | 56–64% | 23–30% | 12–13% |
| Experiment 01, synthetic (12) | 1.4–8.3% | 63–70% | 0% (generated without revision IDs) | 28–32% |

So **88–99.7% of every DOCX Raw unit's characters are not cell text.**
- **Formatting and revision metadata dominate:** 72–91% in the real documents, 63–70% in the synthetic ones.
- **What carries meaning.** The structure that does carry meaning is a small part: row and cell boundaries, spans
  (`w:gridSpan`, `w:vMerge`) and marked header rows (`w:tblHeader`).
- **Comparison.** In Markdown the table's text is nearly all of its characters (pipe source). In PDF it is all of
  them, as flat text.

## 4. What the unit boundaries do to the table's structure

| Tables | Units | Units holding a header row | Rows split across two units | Cuts inside a tag | Cuts inside a cell's text | Units without any cell text |
|---|---|---|---|---|---|---|
| Privacy Act, substantive | 61 | 2–3 per table (the first units), 0 for T7 (no row marked) | 53 of 54 cuts | 49 of 54 | 5 | 0 |
| Privacy Act, history | 700 | 1–2 per table | 576 of 697 cuts | 649 | 46 | 0 |
| Concrete, mix design | 209 | 0 (no row marked) | 66 | 201 of 206 | 1 | **60** (22, 11 and 27 per table) |
| Concrete, results | 201 | 0 (no row marked) | 90 | 189 of 192 | 3 | 0 |
| Experiment 01 | 446 | T08 only (2) | 422 of 434 | 427 | 7 | 0 |

**What a reader of a unit sees** (observed in the per-unit records):
- **Medium: Privacy Act T1, permitted general situations, 10 units.**
  - Unit 1 holds the table properties and the title row ("Permitted general situations", "Item").
  - Unit 2 holds the column headings ("Column 1 Kind of entity", "Column 2 Item applies to", "Column 3
    Condition(s)").
  - Units 3–10 hold 162–368 characters of conditions each, with no column heading and no title. Every unit boundary
    but one splits a row.
- **Large: concrete Table B-3, 21 units.**
  - The header is spread over units 1–4 ("S.No." / "Ages Of Concrete Slump (mm) Weight (g)" / "Unit Weight … Crushing
    Load (KN)…" / "…Compressive Strength (N/mm2)…").
  - Units 5–21 hold numbers only: unit 8's cell text is 8409, 541.01, 18.47, 559.5, 24.9. These come with no header,
    no age, no mix.
  - The caption "Table B-3 Compressive strength results of concretes made by OPC 400kg/m3" is a separate paragraph,
    which is in a text FEU, not in any table unit. The nine result tables share one header, so their units are
    distinguishable only by their numbers.
- **Mix design: concrete T3, 57 units.** 27 units hold no cell text at all: cell borders, widths and empty paragraphs.
- **Very large: Privacy Act T10, 443 units.**
  - The header row ("Provision affected", "How affected") is only in unit 1.
  - Most units hold 26–65 characters of cell text (10th–90th percentile, median 35), about two provisions ("s 5A ad No 116, 1990"). A few hold long amendment lists, up to 821 characters.
- **Small: Experiment 01 T01, a five-row table, 3 units.**
  - Even a tiny table is split. Its header ("Crop group, Accessions, Share of total (%), Last regeneration") is in
    unit 1 only.
  - Units 2 and 3 carry rows like "Legumes 3,022 23.5 2018" without the column names.

## 5. Which layer each problem belongs to

| Observation | Layer | Basis |
|---|---|---|
| Cell text, spans, header marks and runs are all present | **Extraction: no failure** | The content is the element's exact bytes; B1 found 100% of DOCX cell text |
| The caption is a separate paragraph, not in the table block | **Extraction: faithful to the source** (Word keeps captions as paragraphs), so not a failure; the caption reaches retrieval only through a text FEU | B1 (captions outside the block in 4 of 6 real DOCX tables); profile |
| 88–99.7% of characters are formatting, revision IDs and tag syntax | **Representation**: information that is available but irrelevant to what the table says is embedded with it | §3 |
| Header semantics are implicit (`w:tblHeader`, `w:vMerge`), and cell boundaries are tags | **Representation** | §3, §4 |
| A unit holds 2–276 characters of cell text (median per table), because markup fills the 2,048-character budget | **Representation and unit construction together** | §2, §4 |
| Header rows sit only in the first units; nearly every cut splits a row; some cuts split a cell's text | **Unit construction** | §4 |
| Units with no cell text (60 in the concrete mix-design tables) | **Unit construction**, on a representation dominated by markup | §4 |
| Cuts fall inside tags | **Unit construction** (the builder has no XML boundary rule) | §1, §4 |

## 6. Is the representation embedding available but irrelevant information?

- **Observed: yes.**
  - Most of every DOCX unit is formatting and revision metadata: widths, borders, fonts, spacing, `w:rsid` session
    IDs, `w14:paraId` values.
  - None of it describes what the table contains, and the same values recur across unrelated tables (the concrete
    result tables share their formatting nearly byte for byte).
- **Not yet measured:** how much this lowers similarity to questions. That is what the expanded run measures. The
  questions will carry fragmentation labels, so DOCX misses can be attributed (proposal §4–§5).
- **What the evidence suggests (a hypothesis to test).** For DOCX, Raw is mainly a measure of how far a value-bearing
  unit with no header, no caption and about 90% markup can be found.
  - Questions naming values or row labels may still hit the right unit lexically.
  - Questions naming the table's subject depend on the one or two header units, or on the caption's text FEU.

## 7. Representative complete units

Each is the exact text embedded for that unit. Line breaks are not added: the XML has none.

### Experiment 01 T01 (seed bank), unit 2 of 3: a full unit of rows without the header

2017 characters; cell text 46 characters (30.92013Legumes3,02223.52018Brassicas2,63720.5); whole cells 8, partial cells 2; header row: no.

```xml
w:val="right"/></w:pPr><w:r><w:rPr><w:sz w:val="17"/></w:rPr><w:t xml:space="preserve">30.9</w:t></w:r></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="2336" w:type="dxa"/></w:tcPr><w:p><w:pPr><w:pStyle w:val="TableText"/><w:jc w:val="right"/></w:pPr><w:r><w:rPr><w:sz w:val="17"/></w:rPr><w:t xml:space="preserve">2013</w:t></w:r></w:p></w:tc></w:tr><w:tr><w:trPr><w:cantSplit/></w:trPr><w:tc><w:tcPr><w:tcW w:w="2920" w:type="dxa"/></w:tcPr><w:p><w:pPr><w:pStyle w:val="TableText"/></w:pPr><w:r><w:rPr><w:sz w:val="17"/></w:rPr><w:t xml:space="preserve">Legumes</w:t></w:r></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="1752" w:type="dxa"/></w:tcPr><w:p><w:pPr><w:pStyle w:val="TableText"/><w:jc w:val="right"/></w:pPr><w:r><w:rPr><w:sz w:val="17"/></w:rPr><w:t xml:space="preserve">3,022</w:t></w:r></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="2628" w:type="dxa"/></w:tcPr><w:p><w:pPr><w:pStyle w:val="TableText"/><w:jc w:val="right"/></w:pPr><w:r><w:rPr><w:sz w:val="17"/></w:rPr><w:t xml:space="preserve">23.5</w:t></w:r></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="2336" w:type="dxa"/></w:tcPr><w:p><w:pPr><w:pStyle w:val="TableText"/><w:jc w:val="right"/></w:pPr><w:r><w:rPr><w:sz w:val="17"/></w:rPr><w:t xml:space="preserve">2018</w:t></w:r></w:p></w:tc></w:tr><w:tr><w:trPr><w:cantSplit/></w:trPr><w:tc><w:tcPr><w:tcW w:w="2920" w:type="dxa"/></w:tcPr><w:p><w:pPr><w:pStyle w:val="TableText"/></w:pPr><w:r><w:rPr><w:sz w:val="17"/></w:rPr><w:t xml:space="preserve">Brassicas</w:t></w:r></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="1752" w:type="dxa"/></w:tcPr><w:p><w:pPr><w:pStyle w:val="TableText"/><w:jc w:val="right"/></w:pPr><w:r><w:rPr><w:sz w:val="17"/></w:rPr><w:t xml:space="preserve">2,637</w:t></w:r></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="2628" w:type="dxa"/></w:tcPr><w:p><w:pPr><w:pStyle w:val="TableText"/><w:jc w:val="right"/></w:pPr><w:r><w:rPr><w:sz w:val="17"/></w:rPr><w:t xml:space="preserve">20.5</w:t></w:r></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="2336" w:type="dxa"/></w:tcPr><w:p><w:pPr><w:pStyle w:val="TableText"/><w:jc
```

### Privacy Act T1 (permitted general situations), unit 2 of 10: the column headings

2043 characters; cell text 65 characters (Column 1Kind of entityColumn 2Item applies toColumn 3Condition(s)); whole cells 2, partial cells 2; header row: yes.

```xml
w:rsidR="007E70E1" w:rsidRPr="00241558" w:rsidRDefault="007E70E1" w:rsidP="00D0258F"><w:pPr><w:pStyle w:val="TableHeading"/></w:pPr><w:r w:rsidRPr="00241558"><w:t>Column 1</w:t></w:r></w:p><w:p w14:paraId="3B8F5837" w14:textId="77777777" w:rsidR="007E70E1" w:rsidRPr="00241558" w:rsidRDefault="007E70E1" w:rsidP="00D0258F"><w:pPr><w:pStyle w:val="TableHeading"/></w:pPr><w:r w:rsidRPr="00241558"><w:t>Kind of entity</w:t></w:r></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="1559" w:type="dxa"/><w:tcBorders><w:top w:val="single" w:sz="6" w:space="0" w:color="auto"/><w:bottom w:val="single" w:sz="12" w:space="0" w:color="auto"/></w:tcBorders></w:tcPr><w:p w14:paraId="05380316" w14:textId="77777777" w:rsidR="007E70E1" w:rsidRPr="00241558" w:rsidRDefault="007E70E1" w:rsidP="00D0258F"><w:pPr><w:pStyle w:val="TableHeading"/></w:pPr><w:r w:rsidRPr="00241558"><w:t>Column 2</w:t></w:r></w:p><w:p w14:paraId="50DB12F2" w14:textId="77777777" w:rsidR="007E70E1" w:rsidRPr="00241558" w:rsidRDefault="007E70E1" w:rsidP="00D0258F"><w:pPr><w:pStyle w:val="TableHeading"/></w:pPr><w:r w:rsidRPr="00241558"><w:t>Item applies to</w:t></w:r></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="3405" w:type="dxa"/><w:tcBorders><w:top w:val="single" w:sz="6" w:space="0" w:color="auto"/><w:bottom w:val="single" w:sz="12" w:space="0" w:color="auto"/></w:tcBorders></w:tcPr><w:p w14:paraId="7F72B157" w14:textId="77777777" w:rsidR="007E70E1" w:rsidRPr="00241558" w:rsidRDefault="007E70E1" w:rsidP="00D0258F"><w:pPr><w:pStyle w:val="TableHeading"/></w:pPr><w:r w:rsidRPr="00241558"><w:t>Column 3</w:t></w:r></w:p><w:p w14:paraId="6E0A583B" w14:textId="77777777" w:rsidR="007E70E1" w:rsidRPr="00241558" w:rsidRDefault="007E70E1" w:rsidP="00D0258F"><w:pPr><w:pStyle w:val="TableHeading"/></w:pPr><w:r w:rsidRPr="00241558"><w:t>Condition(s)</w:t></w:r></w:p></w:tc></w:tr><w:tr w:rsidR="007E70E1" w:rsidRPr="00241558" w14:paraId="7E267CF7" w14:textId="77777777" w:rsidTr="00D875AA"><w:tc><w:tcPr><w:tcW w:w="714" w:type="dxa"/><w:tcBorders><w:top w:val="single" w:sz="12" w:space="0"
```

### Privacy Act T1, unit 5 of 10: conditions without headings

2047 characters; cell text 368 characters ((a) the entity has reason to suspect that unlawful activity, or misconduct of a serious nature, that relates to the enti); whole cells 2, partial cells 2; header row: no.

```xml
w:val="Tablea"/></w:pPr><w:r w:rsidRPr="00241558"><w:t>(a) the entity has reason to suspect that unlawful activity, or misconduct of a serious nature, that relates to the entity’s functions or activities has been, is being or may be engaged in; and</w:t></w:r></w:p><w:p w14:paraId="3E0A7EE1" w14:textId="77777777" w:rsidR="007E70E1" w:rsidRPr="00241558" w:rsidRDefault="007E70E1" w:rsidP="00D875AA"><w:pPr><w:pStyle w:val="Tablea"/></w:pPr><w:r w:rsidRPr="00241558"><w:t>(b) the entity reasonably believes that the collection, use or disclosure is necessary in order for the entity to take appropriate action in relation to the matter.</w:t></w:r></w:p></w:tc></w:tr><w:tr w:rsidR="007E70E1" w:rsidRPr="00241558" w14:paraId="012D2E43" w14:textId="77777777" w:rsidTr="008C40BF"><w:tc><w:tcPr><w:tcW w:w="714" w:type="dxa"/><w:tcBorders><w:top w:val="single" w:sz="4" w:space="0" w:color="auto"/><w:bottom w:val="single" w:sz="4" w:space="0" w:color="auto"/></w:tcBorders></w:tcPr><w:p w14:paraId="5D9FA5E0" w14:textId="77777777" w:rsidR="007E70E1" w:rsidRPr="00241558" w:rsidRDefault="007E70E1" w:rsidP="00D875AA"><w:pPr><w:pStyle w:val="Tabletext"/></w:pPr><w:r w:rsidRPr="00241558"><w:t>3</w:t></w:r></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="1408" w:type="dxa"/><w:tcBorders><w:top w:val="single" w:sz="4" w:space="0" w:color="auto"/><w:bottom w:val="single" w:sz="4" w:space="0" w:color="auto"/></w:tcBorders></w:tcPr><w:p w14:paraId="50AB58B1" w14:textId="77777777" w:rsidR="007E70E1" w:rsidRPr="00241558" w:rsidRDefault="007E70E1" w:rsidP="00D875AA"><w:pPr><w:pStyle w:val="Tabletext"/></w:pPr><w:r w:rsidRPr="00241558"><w:t>APP entity</w:t></w:r></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="1559" w:type="dxa"/><w:tcBorders><w:top w:val="single" w:sz="4" w:space="0" w:color="auto"/><w:bottom w:val="single" w:sz="4" w:space="0" w:color="auto"/></w:tcBorders></w:tcPr><w:p w14:paraId="587661BB" w14:textId="77777777" w:rsidR="007E70E1" w:rsidRPr="00241558" w:rsidRDefault="007E70E1" w:rsidP="00D875AA"><w:pPr><w:pStyle w:val="Tabletext"/></w:pPr><w:r
```

### Concrete Table B-3, unit 8 of 21: values only

2033 characters; cell text 24 characters (8409541.0118.47559.524.9); whole cells 5, partial cells 2; header row: no.

```xml
w:val="center"/></w:pPr><w:r><w:rPr><w:spacing w:val="-4"/></w:rPr><w:t>8409</w:t></w:r></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="923" w:type="dxa"/><w:vMerge/><w:tcBorders><w:top w:val="nil"/></w:tcBorders></w:tcPr><w:p w14:paraId="6D0426AB" w14:textId="77777777" w:rsidR="00AD276C" w:rsidRDefault="00AD276C"><w:pPr><w:rPr><w:sz w:val="2"/><w:szCs w:val="2"/></w:rPr></w:pPr></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="1065" w:type="dxa"/></w:tcPr><w:p w14:paraId="534C6867" w14:textId="77777777" w:rsidR="00AD276C" w:rsidRDefault="00000000"><w:pPr><w:pStyle w:val="TableParagraph"/><w:spacing w:before="104"/><w:ind w:right="3"/><w:jc w:val="center"/></w:pPr><w:r><w:rPr><w:spacing w:val="-2"/></w:rPr><w:t>541.01</w:t></w:r></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="1170" w:type="dxa"/></w:tcPr><w:p w14:paraId="354E220B" w14:textId="77777777" w:rsidR="00AD276C" w:rsidRDefault="00000000"><w:pPr><w:pStyle w:val="TableParagraph"/><w:spacing w:before="104"/><w:ind w:left="2" w:right="2"/><w:jc w:val="center"/></w:pPr><w:r><w:rPr><w:spacing w:val="-2"/></w:rPr><w:t>18.47</w:t></w:r></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="1096" w:type="dxa"/></w:tcPr><w:p w14:paraId="117CC5AF" w14:textId="77777777" w:rsidR="00AD276C" w:rsidRDefault="00000000"><w:pPr><w:pStyle w:val="TableParagraph"/><w:spacing w:before="104"/><w:ind w:right="5"/><w:jc w:val="center"/></w:pPr><w:r><w:rPr><w:spacing w:val="-2"/></w:rPr><w:t>559.5</w:t></w:r></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="1373" w:type="dxa"/></w:tcPr><w:p w14:paraId="7AB87B33" w14:textId="77777777" w:rsidR="00AD276C" w:rsidRDefault="00000000"><w:pPr><w:pStyle w:val="TableParagraph"/><w:spacing w:before="104"/><w:ind w:left="2" w:right="3"/><w:jc w:val="center"/></w:pPr><w:r><w:rPr><w:spacing w:val="-4"/></w:rPr><w:t>24.9</w:t></w:r></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="1380" w:type="dxa"/><w:vMerge/><w:tcBorders><w:top w:val="nil"/></w:tcBorders></w:tcPr><w:p w14:paraId="125B4F50" w14:textId="77777777" w:rsidR="00AD276C" w:rsidRDefault="00AD276C"><w:pPr><w:rPr><w:sz w:val="2"/><w:szCs
```

### Concrete T3 (mix design), unit 3 of 57: no cell text at all

2007 characters; cell text 0 characters (none); whole cells 2, partial cells 2; header row: no.

```xml
w:type="dxa"/><w:tcBorders><w:top w:val="single" w:sz="4" w:space="0" w:color="000000"/><w:left w:val="single" w:sz="4" w:space="0" w:color="D3D3D3"/><w:bottom w:val="single" w:sz="4" w:space="0" w:color="D3D3D3"/><w:right w:val="single" w:sz="4" w:space="0" w:color="D3D3D3"/></w:tcBorders></w:tcPr><w:p w14:paraId="78B07EA4" w14:textId="77777777" w:rsidR="00AD276C" w:rsidRDefault="00AD276C"><w:pPr><w:pStyle w:val="TableParagraph"/><w:rPr><w:sz w:val="12"/></w:rPr></w:pPr></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="923" w:type="dxa"/><w:tcBorders><w:top w:val="single" w:sz="4" w:space="0" w:color="000000"/><w:left w:val="single" w:sz="4" w:space="0" w:color="D3D3D3"/><w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/><w:right w:val="single" w:sz="4" w:space="0" w:color="D3D3D3"/></w:tcBorders></w:tcPr><w:p w14:paraId="25F741A8" w14:textId="77777777" w:rsidR="00AD276C" w:rsidRDefault="00AD276C"><w:pPr><w:pStyle w:val="TableParagraph"/><w:rPr><w:sz w:val="12"/></w:rPr></w:pPr></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="735" w:type="dxa"/><w:tcBorders><w:top w:val="single" w:sz="4" w:space="0" w:color="000000"/><w:left w:val="single" w:sz="4" w:space="0" w:color="D3D3D3"/><w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/><w:right w:val="single" w:sz="4" w:space="0" w:color="D3D3D3"/></w:tcBorders></w:tcPr><w:p w14:paraId="199E890C" w14:textId="77777777" w:rsidR="00AD276C" w:rsidRDefault="00AD276C"><w:pPr><w:pStyle w:val="TableParagraph"/><w:rPr><w:sz w:val="12"/></w:rPr></w:pPr></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="944" w:type="dxa"/><w:tcBorders><w:top w:val="single" w:sz="4" w:space="0" w:color="000000"/><w:left w:val="single" w:sz="4" w:space="0" w:color="D3D3D3"/><w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/><w:right w:val="single" w:sz="4" w:space="0" w:color="D3D3D3"/></w:tcBorders></w:tcPr><w:p w14:paraId="71FC61FB" w14:textId="77777777" w:rsidR="00AD276C" w:rsidRDefault="00AD276C"><w:pPr><w:pStyle w:val="TableParagraph"/><w:rPr><w:sz
```

### Privacy Act T10 (amendment history), unit 2 of 443

2046 characters; cell text 28 characters (Preambleam No 70, 2009Part I); whole cells 3, partial cells 2; header row: no.

```xml
w:pos="2268"/></w:tabs><w:rPr><w:sz w:val="16"/><w:szCs w:val="16"/></w:rPr></w:pPr><w:r w:rsidRPr="00241558"><w:rPr><w:sz w:val="16"/><w:szCs w:val="16"/></w:rPr><w:t>Preamble</w:t></w:r><w:r w:rsidRPr="00241558"><w:rPr><w:sz w:val="16"/><w:szCs w:val="16"/></w:rPr><w:tab/></w:r></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="4537" w:type="dxa"/><w:tcBorders><w:top w:val="single" w:sz="12" w:space="0" w:color="auto"/></w:tcBorders></w:tcPr><w:p w14:paraId="2E63956E" w14:textId="77777777" w:rsidR="004573C2" w:rsidRPr="00241558" w:rsidRDefault="004573C2" w:rsidP="007B1E39"><w:pPr><w:pStyle w:val="Tabletext"/><w:rPr><w:sz w:val="16"/><w:szCs w:val="16"/></w:rPr></w:pPr><w:r w:rsidRPr="00241558"><w:rPr><w:sz w:val="16"/><w:szCs w:val="16"/></w:rPr><w:t>am No 70, 2009</w:t></w:r></w:p></w:tc></w:tr><w:tr w:rsidR="004573C2" w:rsidRPr="00241558" w14:paraId="77247B34" w14:textId="77777777" w:rsidTr="007B1E39"><w:trPr><w:cantSplit/></w:trPr><w:tc><w:tcPr><w:tcW w:w="2551" w:type="dxa"/></w:tcPr><w:p w14:paraId="68668D63" w14:textId="77777777" w:rsidR="004573C2" w:rsidRPr="00241558" w:rsidRDefault="004573C2" w:rsidP="007B1E39"><w:pPr><w:pStyle w:val="Tabletext"/><w:rPr><w:sz w:val="16"/><w:szCs w:val="16"/></w:rPr></w:pPr><w:r w:rsidRPr="00241558"><w:rPr><w:b/><w:sz w:val="16"/><w:szCs w:val="16"/></w:rPr><w:t>Part I</w:t></w:r></w:p></w:tc><w:tc><w:tcPr><w:tcW w:w="4537" w:type="dxa"/></w:tcPr><w:p w14:paraId="414B0C52" w14:textId="77777777" w:rsidR="004573C2" w:rsidRPr="00241558" w:rsidRDefault="004573C2" w:rsidP="007B1E39"><w:pPr><w:pStyle w:val="Tabletext"/><w:rPr><w:sz w:val="16"/><w:szCs w:val="16"/></w:rPr></w:pPr></w:p></w:tc></w:tr><w:tr w:rsidR="004573C2" w:rsidRPr="00241558" w14:paraId="28B8E5A7" w14:textId="77777777" w:rsidTr="007B1E39"><w:trPr><w:cantSplit/></w:trPr><w:tc><w:tcPr><w:tcW w:w="2551" w:type="dxa"/></w:tcPr><w:p w14:paraId="4D977CCA" w14:textId="77777777" w:rsidR="004573C2" w:rsidRPr="00241558" w:rsidRDefault="004573C2" w:rsidP="007B1E39"><w:pPr><w:pStyle w:val="Tabletext"/><w:tabs><w:tab w:val="center"
```

The first unit of each sample is `units/<sample>/unit-001.txt`; the complete canonical blocks are `units/<sample>/block.xml`.

