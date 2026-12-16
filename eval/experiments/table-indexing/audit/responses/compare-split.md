### S1. Lexical search reaching a split text FEU (the second part of a long PDF body block)

`search_collection` `{"query": "Monetised benefit of improved employment opportunities", "method": "lexical", "match": "phrase", "limit": 2}`

```text
search_collection "Monetised benefit of improved employment opportunities" (lexical, match phrase, relevance): 1 FEU(s) in all; part 1: 1 returned (1-1), 1 not returned before in this turn; no more

[S1] [D1] document-006.pdf > [H1] 4. Wellbeing in shortlist appraisal > [H2] 4.6 Wellbeing in appraisal: wider considerations > [H3] Box 11: Full illustrative example: provision of a specific youth programme aiming to increase employment chances and reduce crime > [H4] ii. Improved employment opportunities · p.44 · score 6.47 · 1 occurrence(s)
Monetised benefit of improved employment opportunities after the programme: 10,000 young people x 2% in employment compared to counterfactual x total benefit (£31,074) = £6,214,800 per year (range on wellbeing value impact and value: £5,778,800 - £6,714,800. Additional sensitivity would be applied any other key assumptions such as % in employment) Note, the saving to government of Universal Credit payments should also be included in the appraisal as a benefit (cost saving) to government, calculated as follows: 10,000 young people x 2% in employment compared to counterfactual x saved UC payments (£6,600) = £1,320,000. Total Benefit = £6,214,800 + £1,320,000 = £7,534,800 (central value) Without distributional weights this would be: Total Benefit = 10,000 x 0.02 x (£10,456 + £6,600 + £5,980) = £4,607,200. For the families of those taking part in the programme, the estimated benefits include:
i. Reduction in stress and better social relations
```

### S2. read_document from the split text FEU

`read_document` `{"start": "S1", "chars": 600}`

```text
read_document [D1] document-006.pdf from [S1], part 1; more follow
(in [H1] 4. Wellbeing in shortlist appraisal > [H2] 4.6 Wellbeing in appraisal: wider considerations > [H3] Box 11: Full illustrative example: provision of a specific youth programme aiming to increase employment chances and reduce crime > [H4] ii. Improved employment opportunities)
[S2] body · p.44 (part: characters 0-600 of 2420, continues)
taking part in the programme. The benefits of increased employment opportunities are estimated as: • Additional income, monetised based on hourly wage. Assuming the minimum wage, with hourly salary of £8.20 for a 21-24 year-old working 40 hrs a week, gives an annual salary of £17,056. Deducting average Universal Credit payment for a single person of £550 per month (£6,600 per year) gives a net income gain of £10,456. This can be multiplied by the current Green Book distributional weight for someone in the bottom income quintile of 2.4, giving a distributionally weighted benefit of 2.4 x £10,45
(more: read_document with the same arguments and part 2)
```

### S3. navigate_document previous_block from the split text FEU

`navigate_document` `{"start": "S1", "to": "previous_block"}`

```text
navigate_document [S1] document-006.pdf > 4. Wellbeing in shortlist appraisal > 4.6 Wellbeing in appraisal: wider considerations > Box 11: Full illustrative example: provision of a specific youth programme aiming to increase employment chances and reduce crime > ii. Improved employment opportunities to previous_block: 1 block(s) in all; part 1: 1 returned (1-1); no more
[S3] image · p.43: (no text available)
```

### S4. Lexical search reaching a split FEU of an HTML table in Markdown (stored as a body block)

`search_collection` `{"query": "O_NOFOLLOW", "method": "lexical", "limit": 2}`

```text
search_collection "O_NOFOLLOW" (lexical, match all, relevance): 1 FEU(s) in all; part 1: 1 returned (1-1), 1 not returned before in this turn; no more

[S4] [D2] document-004.md > [H5] File system > [H6] Common Objects > [H7] `fs.constants` > [H8] FS constants > [H9] File open constants · score 12.45 · 13 occurrence(s)
This flag is available on Linux operating systems only.</td>
  </tr>
  <tr>
    <td><code>O_NOFOLLOW</code></td>
    <td>Flag indicating that the open should fail if the path is a symbolic
    link.</td>
  </tr>
  <tr>
    <td><code>O_SYNC</code></td>
    <td>Flag indicating that the file is opened for synchronized I/O with write
    operations waiting for file integrity. On Windows, this maps to
    <code>FILE_FLAG_WRITE_THROUGH</code>.</td>
  </tr>
  <tr>
    <td><code>O_DSYNC</code></td>
    <td>Flag indicating that the file is opened for synchronized I/O with write
    operations waiting for data integrity. On Windows, this maps to
    <code>FILE_FLAG_WRITE_THROUGH</code>.</td>
  </tr>
  <tr>
    <td><code>O_SYMLINK</code></td>
    <td>Flag indicating to open the symbolic link itself rather than the
    resource it is pointing to.</td>
  </tr>
  <tr>
    <td><code>O_DIRECT</code></td>
    <td>When set, an attempt will be made to minimize caching effects of file
    I/O. On Windows, this maps to <code>FILE_FLAG_NO_BUFFERING</code>.</td>
  </tr>
  <tr>
    <td><code>O_NONBLOCK</code></td>
    <td>Flag indicating to open the file in nonblocking mode when possible.</td>
  </tr>
  <tr>
    <td><code>UV_FS_O_FILEMAP</code></td>
    <td>When set, a memory file mapping is used to access the file. This flag
    is available on Windows operating systems only. On other operating systems,
    this flag is ignored.</td>
  </tr>
  <tr>
    <td><code>UV_FS_O_TEMPORARY</code></td>
    <td>When set, the file is deleted automatically when the last handle to it
    is closed. This flag is available on Windows operating systems only. On
    other operating systems, this flag is ignored.</td>
  </tr>
  <tr>
    <td><code>UV_FS_O_SHORT_LIVED</code></td>
    <td>Hint that the file is short-lived, so the system avoids flushing it to
    disk when possible. This flag is available on Windows operating systems
    only.
```

### S5. read_document from that FEU

`read_document` `{"start": "S4", "chars": 500}`

```text
read_document [D2] document-004.md from [S4], part 1; more follow
(in [H5] File system > [H6] Common Objects > [H7] `fs.constants` > [H8] FS constants > [H9] File open constants)
[S5] body (part: characters 0-500 of 4233, continues)
<table>
  <tr>
    <th>Constant</th>
    <th>Description</th>
  </tr>
  <tr>
    <td><code>O_RDONLY</code></td>
    <td>Flag indicating to open a file for read-only access.</td>
  </tr>
  <tr>
    <td><code>O_WRONLY</code></td>
    <td>Flag indicating to open a file for write-only access.</td>
  </tr>
  <tr>
    <td><code>O_RDWR</code></td>
    <td>Flag indicating to open a file for read-write access.</td>
  </tr>
  <tr>
    <td><code>O_CREAT</code></td>
    <td>Flag indicating to create the fil
(more: read_document with the same arguments and part 2)
```

### S6. Lexical search reaching a split table FEU (DOCX amendment history)

`search_collection` `{"query": "s 20W", "method": "lexical", "limit": 1}`

```text
search_collection "s 20W" (lexical, match all, relevance): 1 FEU(s) in all; part 1: 1 returned (1-1), 1 not returned before in this turn; no more

[S6] [D3] document-004.docx > [H10] Endnotes > [H11] Endnote 4—Amendment history · score 5.52 · 27 occurrence(s)
<table><tbody><tr><td>s 20A</td><td>ad No 197, 2012</td></tr><tr><td><p><strong>Subdivision B</strong></p></td><td></td></tr><tr><td>s 20B</td><td>ad No 197, 2012</td></tr><tr><td><p><strong>Subdivision C</strong></p></td><td></td></tr><tr><td>s 20C</td><td>ad No 197, 2012</td></tr><tr><td></td><td>am No 5, 2021</td></tr><tr><td>s 20D</td><td>ad No 197, 2012</td></tr><tr><td><p><strong>Subdivision D</strong></p></td><td></td></tr><tr><td>s 20E</td><td>ad No 197, 2012</td></tr><tr><td></td><td>am No 63, 2019; No 5, 2021; No 89, 2022</td></tr><tr><td>s 20F</td><td>ad No 197, 2012</td></tr><tr><td>s 20G</td><td>ad No 197, 2012</td></tr><tr><td></td><td>am No 5, 2021</td></tr><tr><td>s 20H</td><td>ad No 197, 2012</td></tr><tr><td>s 20J</td><td>ad No 197, 2012</td></tr><tr><td>s 20K</td><td>ad No 197, 2012</td></tr><tr><td>s 20L</td><td>ad No 197, 2012</td></tr><tr><td>s 20M</td><td>ad No 197, 2012</td></tr><tr><td><p><strong>Subdivision E</strong></p></td><td></td></tr><tr><td>s 20N</td><td>ad No 197, 2012</td></tr><tr><td>s 20P</td><td>ad No 197, 2012</td></tr><tr><td>s 20Q</td><td>ad No 197, 2012</td></tr><tr><td></td><td>am No 5, 2021</td></tr><tr><td><p><strong>Subdivision F</strong></p></td><td></td></tr><tr><td>s 20R</td><td>ad No 197, 2012</td></tr><tr><td></td><td>am No 5, 2021</td></tr><tr><td>s 20S</td><td>ad No 197, 2012</td></tr><tr><td>s 20T</td><td>ad No 197, 2012</td></tr><tr><td>s 20U</td><td>ad No 197, 2012</td></tr><tr><td><p><strong>Subdivision G</strong></p></td><td></td></tr><tr><td>s 20V</td><td>ad No 197, 2012</td></tr><tr><td>s 20W</td><td>ad No 197, 2012</td></tr><tr><td></td><td>am No 5, 2021</td></tr><tr><td>s 20X</td><td>ad No 197, 2012</td></tr><tr><td>s 20Y</td><td>ad No 197, 2012</td></tr><tr><td>s 20Z</td><td>ad No 197, 2012</td></tr><tr><td>s 20ZA</td><td>ad No 197, 2012</td></tr><tr><td><p><strong>Division 3</strong></p></td><td></td></tr><tr><td><p><strong>Subdivision A</strong></p></td><td></td></tr><tr><td>s 21</td><td>am No 59, 1995</td></tr></tbody></table>
```

### S7. read_document from the split table FEU

`read_document` `{"start": "S6", "chars": 300}`

```text
read_document [D3] document-004.docx from [S6], part 1; more follow
(in [H10] Endnotes > [H11] Endnote 4—Amendment history)
[S7] table (part: characters 0-300 of 900766, continues) (application/xml-external-parsed-entity source)
<w:tbl><w:tblPr><w:tblW w:w="7088" w:type="dxa"/><w:tblInd w:w="108" w:type="dxa"/><w:tblLayout w:type="fixed"/><w:tblLook w:val="0000" w:firstRow="0" w:lastRow="0" w:firstColumn="0" w:lastColumn="0" w:noHBand="0" w:noVBand="0"/></w:tblPr><w:tblGrid><w:gridCol w:w="2551"/><w:gridCol w:w="4537"/></w:
(more: read_document with the same arguments and part 2)
```
