### 1. Semantic search

`search_collection` `{"query": "Where can I find the circumstances in which organisations may collect, use or disclose personal information without the usual privacy restrictions?", "method": "semantic", "limit": 2}`

```text
search_collection "Where can I find the circumstances in which organisations may collect, use or disclose personal information without the usual privacy restrictions?" (semantic): 1289 FEU(s) in all; part 1: 2 returned (1-2), 2 not returned before in this turn; more follow

[S1] [D1] document-004.docx > [H1] Part III—Information privacy > [H2] Division 2—Australian Privacy Principles > [H3] 16A Permitted general situations in relation to the collection, use or disclosure of personal information · score 0.70
16A Permitted general situations in relation to the collection, use or disclosure of personal information

(1) A permitted general situation exists in relation to the collection, use or disclosure by an APP entity of personal information about an individual, or of a government related identifier of an individual, if:

(a) the entity is an entity of a kind specified in an item in column 1 of the table; and

(b) the item in column 2 of the table applies to the information or identifier; and

(c) such conditions as are specified in the item in column 3 of the table are satisfied.

[S2] [D1] document-004.docx > [H1] Part III—Information privacy > [H2] Division 2—Australian Privacy Principles > [H3] 16A Permitted general situations in relation to the collection, use or disclosure of personal information · score 0.68
<table><tbody><tr><th colspan="4">Permitted general situations</th></tr><tr><td>Item</td><td><h2>Column 1</h2>
<h2>Kind of entity</h2></td><td><h2>Column 2</h2>
<h2>Item applies to</h2></td><td><h2>Column 3</h2>
<h2>Condition(s)</h2></td></tr><tr><td>1</td><td>APP entity</td><td><p>(a) personal information; or</p>
<p>(b) a government related identifier.</p></td><td><p>(a) it is unreasonable or impracticable to obtain the individual’s consent to the collection, use or disclosure; and</p>
<p>(b) the entity reasonably believes that the collection, use or disclosure is necessary to lessen or prevent a serious threat to the life, health or safety of any individual, or to public health or safety.</p></td></tr><tr><td>2</td><td>APP entity</td><td><p>(a) personal information; or</p>
<p>(b) a government related identifier.</p></td><td><p>(a) the entity has reason to suspect that unlawful activity, or misconduct of a serious nature, that relates to the entity’s functions or activities has been, is being or may be engaged in; and</p>
<p>(b) the entity reasonably believes that the collection, use or disclosure is necessary in order for the entity to take appropriate action in relation to the matter.</p></td></tr><tr><td>3</td><td>APP entity</td><td>Personal information</td><td><p>(a) the entity reasonably believes that the collection, use or disclosure is reasonably necessary to assist any APP entity, body or person to locate a person who has been reported as missing; and</p>
<p>(b) the collection, use or disclosure complies with the rules made under subsection (2).</p></td></tr><tr><td>4</td><td>APP entity</td><td>Personal information</td><td>The collection, use or disclosure is reasonably necessary for the establishment, exercise or defence of a legal or equitable claim.</td></tr><tr><td>5</td><td>APP entity</td><td>Personal information</td><td>The collection, use or disclosure is reasonably necessary for the purposes of a confidential alternative dispute resolution process.</td></tr></tbody></table>

(more: search_collection with the same arguments and part 2)
```

### 2. Lexical search

`search_collection` `{"query": "permitted general situations", "method": "lexical", "match": "phrase", "limit": 5}`

```text
search_collection "permitted general situations" (lexical, match phrase, relevance): 2 FEU(s) in all; part 1: 2 returned (1-2), 0 not returned before in this turn; no more

[S1] [D1] document-004.docx > [H1] Part III—Information privacy > [H2] Division 2—Australian Privacy Principles > [H3] 16A Permitted general situations in relation to the collection, use or disclosure of personal information · score 7.10 · 1 occurrence(s)
16A Permitted general situations in relation to the collection, use or disclosure of personal information

(1) A permitted general situation exists in relation to the collection, use or disclosure by an APP entity of personal information about an individual, or of a government related identifier of an individual, if:

(a) the entity is an entity of a kind specified in an item in column 1 of the table; and

(b) the item in column 2 of the table applies to the information or identifier; and

(c) such conditions as are specified in the item in column 3 of the table are satisfied.

[S2] [D1] document-004.docx > [H1] Part III—Information privacy > [H2] Division 2—Australian Privacy Principles > [H3] 16A Permitted general situations in relation to the collection, use or disclosure of personal information · score 3.88 · 1 occurrence(s)
<table><tbody><tr><th colspan="4">Permitted general situations</th></tr><tr><td>Item</td><td><h2>Column 1</h2>
<h2>Kind of entity</h2></td><td><h2>Column 2</h2>
<h2>Item applies to</h2></td><td><h2>Column 3</h2>
<h2>Condition(s)</h2></td></tr><tr><td>1</td><td>APP entity</td><td><p>(a) personal information; or</p>
<p>(b) a government related identifier.</p></td><td><p>(a) it is unreasonable or impracticable to obtain the individual’s consent to the collection, use or disclosure; and</p>
<p>(b) the entity reasonably believes that the collection, use or disclosure is necessary to lessen or prevent a serious threat to the life, health or safety of any individual, or to public health or safety.</p></td></tr><tr><td>2</td><td>APP entity</td><td><p>(a) personal information; or</p>
<p>(b) a government related identifier.</p></td><td><p>(a) the entity has reason to suspect that unlawful activity, or misconduct of a serious nature, that relates to the entity’s functions or activities has been, is being or may be engaged in; and</p>
<p>(b) the entity reasonably believes that the collection, use or disclosure is necessary in order for the entity to take appropriate action in relation to the matter.</p></td></tr><tr><td>3</td><td>APP entity</td><td>Personal information</td><td><p>(a) the entity reasonably believes that the collection, use or disclosure is reasonably necessary to assist any APP entity, body or person to locate a person who has been reported as missing; and</p>
<p>(b) the collection, use or disclosure complies with the rules made under subsection (2).</p></td></tr><tr><td>4</td><td>APP entity</td><td>Personal information</td><td>The collection, use or disclosure is reasonably necessary for the establishment, exercise or defence of a legal or equitable claim.</td></tr><tr><td>5</td><td>APP entity</td><td>Personal information</td><td>The collection, use or disclosure is reasonably necessary for the purposes of a confidential alternative dispute resolution process.</td></tr></tbody></table>
```

### TEXT 3. Block type and source block: read_document from the FEU

`read_document` `{"start": "S1", "chars": 700}`

```text
read_document [D1] document-004.docx from [S1], part 1; more follow
(in [H1] Part III—Information privacy > [H2] Division 2—Australian Privacy Principles)
[H3] 16A Permitted general situations in relation to the collection, use or disclosure of personal information
  [S3] body
(1) A permitted general situation exists in relation to the collection, use or disclosure by an APP entity of personal information about an individual, or of a government related identifier of an individual, if:
  [S4] body
(a) the entity is an entity of a kind specified in an item in column 1 of the table; and
  [S5] body
(b) the item in column 2 of the table applies to the information or identifier; and
  [S6] body
(c) such conditions as are specified in the item in column 3 of the table are satisfied.
  [S7] table (part: characters 0-125 of 19725, continues) (application/xml-external-parsed-entity source)
<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/><w:tblInd w:w="113" w:type="dxa"/><w:tblBorders><w:top w:val="single" w:sz="4"
(more: read_document with the same arguments and part 2)
```

### TEXT 4. navigate_document children

`navigate_document` `{"start": "S1", "to": "children"}`

```text
error: S1 spans several blocks, so it has no children
```

### TEXT 5. navigate_document previous_block

`navigate_document` `{"start": "S1", "to": "previous_block"}`

```text
navigate_document [S1] document-004.docx > Part III—Information privacy > Division 2—Australian Privacy Principles > 16A Permitted general situations in relation to the collection, use or disclosure of personal information to previous_block: 1 block(s) in all; part 1: 1 returned (1-1); no more
[S8] body: only for the purposes of, or in connection with, his or her personal, family or household affairs.
```

### TEXT 6. navigate_document next_block

`navigate_document` `{"start": "S1", "to": "next_block"}`

```text
navigate_document [S1] document-004.docx > Part III—Information privacy > Division 2—Australian Privacy Principles > 16A Permitted general situations in relation to the collection, use or disclosure of personal information to next_block: 1 block(s) in all; part 1: 1 returned (1-1); no more
[S7] table: (no text available)
```

### TEXT 7. navigate_document previous_sibling

`navigate_document` `{"start": "S1", "to": "previous_sibling"}`

```text
navigate_document [S1] document-004.docx > Part III—Information privacy > Division 2—Australian Privacy Principles > 16A Permitted general situations in relation to the collection, use or disclosure of personal information to previous_sibling: 1 block(s) in all; part 1: 1 returned (1-1); no more
[H4] section: 16 Personal, family or household affairs
```

### TEXT 8. navigate_document next_sibling

`navigate_document` `{"start": "S1", "to": "next_sibling"}`

```text
navigate_document [S1] document-004.docx > Part III—Information privacy > Division 2—Australian Privacy Principles > 16A Permitted general situations in relation to the collection, use or disclosure of personal information to next_sibling: 1 block(s) in all; part 1: 1 returned (1-1); no more
[S7] table: (no text available)
```

### TEXT 9. navigate_document parent

`navigate_document` `{"start": "S1", "to": "parent"}`

```text
navigate_document [S1] document-004.docx > Part III—Information privacy > Division 2—Australian Privacy Principles > 16A Permitted general situations in relation to the collection, use or disclosure of personal information to parent: 1 block(s) in all; part 1: 1 returned (1-1); no more
[H2] section: Division 2—Australian Privacy Principles
```

### TEXT 10. read_section from the FEU

`read_section` `{"section": "S1", "chars": 1500}`

```text
read_section [H3] 16A Permitted general situations in relation to the collection, use or disclosure of personal information ([D1] document-004.docx), the section of [S1], part 1; more follow
[H3] 16A Permitted general situations in relation to the collection, use or disclosure of personal information
  [S3] body
(1) A permitted general situation exists in relation to the collection, use or disclosure by an APP entity of personal information about an individual, or of a government related identifier of an individual, if:
  [S4] body
(a) the entity is an entity of a kind specified in an item in column 1 of the table; and
  [S5] body
(b) the item in column 2 of the table applies to the information or identifier; and
  [S6] body
(c) such conditions as are specified in the item in column 3 of the table are satisfied.
  [S7] table (part: characters 0-925 of 19725, continues) (application/xml-external-parsed-entity source)
<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/><w:tblInd w:w="113" w:type="dxa"/><w:tblBorders><w:top w:val="single" w:sz="4" w:space="0" w:color="auto"/><w:bottom w:val="single" w:sz="2" w:space="0" w:color="auto"/><w:insideH w:val="single" w:sz="4" w:space="0" w:color="auto"/></w:tblBorders><w:tblLayout w:type="fixed"/><w:tblLook w:val="0000" w:firstRow="0" w:lastRow="0" w:firstColumn="0" w:lastColumn="0" w:noHBand="0" w:noVBand="0"/></w:tblPr><w:tblGrid><w:gridCol w:w="714"/><w:gridCol w:w="1408"/><w:gridCol w:w="1559"/><w:gridCol w:w="3405"/></w:tblGrid><w:tr w:rsidR="007E70E1" w:rsidRPr="00241558" w14:paraId="58146DA4" w14:textId="77777777" w:rsidTr="00D875AA"><w:trPr><w:tblHeader/></w:trPr><w:tc><w:tcPr><w:tcW w:w="7086" w:type="dxa"/><w:gridSpan w:val="4"/><w:tcBorders><w:top w:val="single" w:sz="12" w:space="0" w:color="auto"/><w:bottom w:val="single" w:sz="6" w:space="0" w:color="auto"/></w:tcBorders></
(more: read_section with the same arguments and part 2)
```

### TEXT 11. The FEU again: list_feus over its section

`list_feus` `{"scope": "H3", "limit": 6}`

```text
list_feus [H3] 16A Permitted general situations in relation to the collection, use or disclosure of personal information: 4 FEU(s) in all; part 1: 4 returned (1-4), 2 not returned before in this turn; no more

[S1] [D1] document-004.docx > [H1] Part III—Information privacy > [H2] Division 2—Australian Privacy Principles > [H3] 16A Permitted general situations in relation to the collection, use or disclosure of personal information
16A Permitted general situations in relation to the collection, use or disclosure of personal information

(1) A permitted general situation exists in relation to the collection, use or disclosure by an APP entity of personal information about an individual, or of a government related identifier of an individual, if:

(a) the entity is an entity of a kind specified in an item in column 1 of the table; and

(b) the item in column 2 of the table applies to the information or identifier; and

(c) such conditions as are specified in the item in column 3 of the table are satisfied.

[S2] [D1] document-004.docx > [H1] Part III—Information privacy > [H2] Division 2—Australian Privacy Principles > [H3] 16A Permitted general situations in relation to the collection, use or disclosure of personal information
<table><tbody><tr><th colspan="4">Permitted general situations</th></tr><tr><td>Item</td><td><h2>Column 1</h2>
<h2>Kind of entity</h2></td><td><h2>Column 2</h2>
<h2>Item applies to</h2></td><td><h2>Column 3</h2>
<h2>Condition(s)</h2></td></tr><tr><td>1</td><td>APP entity</td><td><p>(a) personal information; or</p>
<p>(b) a government related identifier.</p></td><td><p>(a) it is unreasonable or impracticable to obtain the individual’s consent to the collection, use or disclosure; and</p>
<p>(b) the entity reasonably believes that the collection, use or disclosure is necessary to lessen or prevent a serious threat to the life, health or safety of any individual, or to public health or safety.</p></td></tr><tr><td>2</td><td>APP entity</td><td><p>(a) personal information; or</p>
<p>(b) a government related identifier.</p></td><td><p>(a) the entity has reason to suspect that unlawful activity, or misconduct of a serious nature, that relates to the entity’s functions or activities has been, is being or may be engaged in; and</p>
<p>(b) the entity reasonably believes that the collection, use or disclosure is necessary in order for the entity to take appropriate action in relation to the matter.</p></td></tr><tr><td>3</td><td>APP entity</td><td>Personal information</td><td><p>(a) the entity reasonably believes that the collection, use or disclosure is reasonably necessary to assist any APP entity, body or person to locate a person who has been reported as missing; and</p>
<p>(b) the collection, use or disclosure complies with the rules made under subsection (2).</p></td></tr><tr><td>4</td><td>APP entity</td><td>Personal information</td><td>The collection, use or disclosure is reasonably necessary for the establishment, exercise or defence of a legal or equitable claim.</td></tr><tr><td>5</td><td>APP entity</td><td>Personal information</td><td>The collection, use or disclosure is reasonably necessary for the purposes of a confidential alternative dispute resolution process.</td></tr></tbody></table>

[S9] [D1] document-004.docx > [H1] Part III—Information privacy > [H2] Division 2—Australian Privacy Principles > [H3] 16A Permitted general situations in relation to the collection, use or disclosure of personal information
<table><tbody><tr><td>6</td><td>Agency</td><td>Personal information</td><td>The entity reasonably believes that the collection, use or disclosure is necessary for the entity’s diplomatic or consular functions or activities.</td></tr><tr><td>7</td><td>Defence Force</td><td>Personal information</td><td><p>The entity reasonably believes that the collection, use or disclosure is necessary for any of the following occurring outside Australia and the external Territories:</p>
<p>(a) war or warlike operations;</p>
<p>(b) peacekeeping or peace enforcement;</p>
<p>(c) civil aid, humanitarian assistance, medical or civil emergency or disaster relief.</p></td></tr></tbody></table>

[S10] [D1] document-004.docx > [H1] Part III—Information privacy > [H2] Division 2—Australian Privacy Principles > [H3] 16A Permitted general situations in relation to the collection, use or disclosure of personal information
(2) The Commissioner may, by legislative instrument, make rules relating to the collection, use or disclosure of personal information that apply for the purposes of item 3 of the table in subsection (1).
```

### TABLE 3. Block type and source block: read_document from the FEU

`read_document` `{"start": "S2", "chars": 700}`

```text
read_document [D1] document-004.docx from [S2], part 1; more follow
(in [H1] Part III—Information privacy > [H2] Division 2—Australian Privacy Principles > [H3] 16A Permitted general situations in relation to the collection, use or disclosure of personal information)
[S7] table (part: characters 0-700 of 19725, continues) (application/xml-external-parsed-entity source)
<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/><w:tblInd w:w="113" w:type="dxa"/><w:tblBorders><w:top w:val="single" w:sz="4" w:space="0" w:color="auto"/><w:bottom w:val="single" w:sz="2" w:space="0" w:color="auto"/><w:insideH w:val="single" w:sz="4" w:space="0" w:color="auto"/></w:tblBorders><w:tblLayout w:type="fixed"/><w:tblLook w:val="0000" w:firstRow="0" w:lastRow="0" w:firstColumn="0" w:lastColumn="0" w:noHBand="0" w:noVBand="0"/></w:tblPr><w:tblGrid><w:gridCol w:w="714"/><w:gridCol w:w="1408"/><w:gridCol w:w="1559"/><w:gridCol w:w="3405"/></w:tblGrid><w:tr w:rsidR="007E70E1" w:rsidRPr="00241558" w14:paraId="58146DA4" w14:textId="77777777" w:rsidTr="00D875AA"><w:trPr><w:tblHeader/></w:
(more: read_document with the same arguments and part 2)
```

### TABLE 4. navigate_document children

`navigate_document` `{"start": "S2", "to": "children"}`

```text
navigate_document [S2] document-004.docx > Part III—Information privacy > Division 2—Australian Privacy Principles > 16A Permitted general situations in relation to the collection, use or disclosure of personal information to children: 0 block(s) in all (it has none); part 1: 0 returned; no more
```

### TABLE 5. navigate_document previous_block

`navigate_document` `{"start": "S2", "to": "previous_block"}`

```text
navigate_document [S2] document-004.docx > Part III—Information privacy > Division 2—Australian Privacy Principles > 16A Permitted general situations in relation to the collection, use or disclosure of personal information to previous_block: 1 block(s) in all; part 1: 1 returned (1-1); no more
[S6] body: (c) such conditions as are specified in the item in column 3 of the table are satisfied.
```

### TABLE 6. navigate_document next_block

`navigate_document` `{"start": "S2", "to": "next_block"}`

```text
navigate_document [S2] document-004.docx > Part III—Information privacy > Division 2—Australian Privacy Principles > 16A Permitted general situations in relation to the collection, use or disclosure of personal information to next_block: 1 block(s) in all; part 1: 1 returned (1-1); no more
[S11] body: (2) The Commissioner may, by legislative instrument, make rules relating to the collection, use or disclosure of person…
```

### TABLE 7. navigate_document previous_sibling

`navigate_document` `{"start": "S2", "to": "previous_sibling"}`

```text
navigate_document [S2] document-004.docx > Part III—Information privacy > Division 2—Australian Privacy Principles > 16A Permitted general situations in relation to the collection, use or disclosure of personal information to previous_sibling: 1 block(s) in all; part 1: 1 returned (1-1); no more
[S6] body: (c) such conditions as are specified in the item in column 3 of the table are satisfied.
```

### TABLE 8. navigate_document next_sibling

`navigate_document` `{"start": "S2", "to": "next_sibling"}`

```text
navigate_document [S2] document-004.docx > Part III—Information privacy > Division 2—Australian Privacy Principles > 16A Permitted general situations in relation to the collection, use or disclosure of personal information to next_sibling: 1 block(s) in all; part 1: 1 returned (1-1); no more
[S11] body: (2) The Commissioner may, by legislative instrument, make rules relating to the collection, use or disclosure of person…
```

### TABLE 9. navigate_document parent

`navigate_document` `{"start": "S2", "to": "parent"}`

```text
navigate_document [S2] document-004.docx > Part III—Information privacy > Division 2—Australian Privacy Principles > 16A Permitted general situations in relation to the collection, use or disclosure of personal information to parent: 1 block(s) in all; part 1: 1 returned (1-1); no more
[H3] section: 16A Permitted general situations in relation to the collection, use or disclosure of personal information
```

### TABLE 10. read_section from the FEU

`read_section` `{"section": "S2", "chars": 1500}`

```text
read_section [H3] 16A Permitted general situations in relation to the collection, use or disclosure of personal information ([D1] document-004.docx), the section of [S2], part 1; more follow
[H3] 16A Permitted general situations in relation to the collection, use or disclosure of personal information
  [S3] body
(1) A permitted general situation exists in relation to the collection, use or disclosure by an APP entity of personal information about an individual, or of a government related identifier of an individual, if:
  [S4] body
(a) the entity is an entity of a kind specified in an item in column 1 of the table; and
  [S5] body
(b) the item in column 2 of the table applies to the information or identifier; and
  [S6] body
(c) such conditions as are specified in the item in column 3 of the table are satisfied.
  [S7] table (part: characters 0-925 of 19725, continues) (application/xml-external-parsed-entity source)
<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/><w:tblInd w:w="113" w:type="dxa"/><w:tblBorders><w:top w:val="single" w:sz="4" w:space="0" w:color="auto"/><w:bottom w:val="single" w:sz="2" w:space="0" w:color="auto"/><w:insideH w:val="single" w:sz="4" w:space="0" w:color="auto"/></w:tblBorders><w:tblLayout w:type="fixed"/><w:tblLook w:val="0000" w:firstRow="0" w:lastRow="0" w:firstColumn="0" w:lastColumn="0" w:noHBand="0" w:noVBand="0"/></w:tblPr><w:tblGrid><w:gridCol w:w="714"/><w:gridCol w:w="1408"/><w:gridCol w:w="1559"/><w:gridCol w:w="3405"/></w:tblGrid><w:tr w:rsidR="007E70E1" w:rsidRPr="00241558" w14:paraId="58146DA4" w14:textId="77777777" w:rsidTr="00D875AA"><w:trPr><w:tblHeader/></w:trPr><w:tc><w:tcPr><w:tcW w:w="7086" w:type="dxa"/><w:gridSpan w:val="4"/><w:tcBorders><w:top w:val="single" w:sz="12" w:space="0" w:color="auto"/><w:bottom w:val="single" w:sz="6" w:space="0" w:color="auto"/></w:tcBorders></
(more: read_section with the same arguments and part 2)
```

### TABLE 11. The FEU again: list_feus over its section

`list_feus` `{"scope": "H3", "limit": 6}`

```text
list_feus [H3] 16A Permitted general situations in relation to the collection, use or disclosure of personal information: 4 FEU(s) in all; part 1: 4 returned (1-4), 0 not returned before in this turn; no more

[S1] [D1] document-004.docx > [H1] Part III—Information privacy > [H2] Division 2—Australian Privacy Principles > [H3] 16A Permitted general situations in relation to the collection, use or disclosure of personal information
16A Permitted general situations in relation to the collection, use or disclosure of personal information

(1) A permitted general situation exists in relation to the collection, use or disclosure by an APP entity of personal information about an individual, or of a government related identifier of an individual, if:

(a) the entity is an entity of a kind specified in an item in column 1 of the table; and

(b) the item in column 2 of the table applies to the information or identifier; and

(c) such conditions as are specified in the item in column 3 of the table are satisfied.

[S2] [D1] document-004.docx > [H1] Part III—Information privacy > [H2] Division 2—Australian Privacy Principles > [H3] 16A Permitted general situations in relation to the collection, use or disclosure of personal information
<table><tbody><tr><th colspan="4">Permitted general situations</th></tr><tr><td>Item</td><td><h2>Column 1</h2>
<h2>Kind of entity</h2></td><td><h2>Column 2</h2>
<h2>Item applies to</h2></td><td><h2>Column 3</h2>
<h2>Condition(s)</h2></td></tr><tr><td>1</td><td>APP entity</td><td><p>(a) personal information; or</p>
<p>(b) a government related identifier.</p></td><td><p>(a) it is unreasonable or impracticable to obtain the individual’s consent to the collection, use or disclosure; and</p>
<p>(b) the entity reasonably believes that the collection, use or disclosure is necessary to lessen or prevent a serious threat to the life, health or safety of any individual, or to public health or safety.</p></td></tr><tr><td>2</td><td>APP entity</td><td><p>(a) personal information; or</p>
<p>(b) a government related identifier.</p></td><td><p>(a) the entity has reason to suspect that unlawful activity, or misconduct of a serious nature, that relates to the entity’s functions or activities has been, is being or may be engaged in; and</p>
<p>(b) the entity reasonably believes that the collection, use or disclosure is necessary in order for the entity to take appropriate action in relation to the matter.</p></td></tr><tr><td>3</td><td>APP entity</td><td>Personal information</td><td><p>(a) the entity reasonably believes that the collection, use or disclosure is reasonably necessary to assist any APP entity, body or person to locate a person who has been reported as missing; and</p>
<p>(b) the collection, use or disclosure complies with the rules made under subsection (2).</p></td></tr><tr><td>4</td><td>APP entity</td><td>Personal information</td><td>The collection, use or disclosure is reasonably necessary for the establishment, exercise or defence of a legal or equitable claim.</td></tr><tr><td>5</td><td>APP entity</td><td>Personal information</td><td>The collection, use or disclosure is reasonably necessary for the purposes of a confidential alternative dispute resolution process.</td></tr></tbody></table>

[S9] [D1] document-004.docx > [H1] Part III—Information privacy > [H2] Division 2—Australian Privacy Principles > [H3] 16A Permitted general situations in relation to the collection, use or disclosure of personal information
<table><tbody><tr><td>6</td><td>Agency</td><td>Personal information</td><td>The entity reasonably believes that the collection, use or disclosure is necessary for the entity’s diplomatic or consular functions or activities.</td></tr><tr><td>7</td><td>Defence Force</td><td>Personal information</td><td><p>The entity reasonably believes that the collection, use or disclosure is necessary for any of the following occurring outside Australia and the external Territories:</p>
<p>(a) war or warlike operations;</p>
<p>(b) peacekeeping or peace enforcement;</p>
<p>(c) civil aid, humanitarian assistance, medical or civil emergency or disaster relief.</p></td></tr></tbody></table>

[S10] [D1] document-004.docx > [H1] Part III—Information privacy > [H2] Division 2—Australian Privacy Principles > [H3] 16A Permitted general situations in relation to the collection, use or disclosure of personal information
(2) The Commissioner may, by legislative instrument, make rules relating to the collection, use or disclosure of personal information that apply for the purposes of item 3 of the table in subsection (1).
```

### 12. The document: read_document_info

`read_document_info` `{"document": "D1"}`

```text
read_document_info [D1] document-004.docx
file type docx; source file; added 2026-12-15
no source pages; 5521 block(s): 462 section, 5018 body, 10 table, 2 image, 28 furniture, 1 contents
531 FEU(s) of up to 512 tokens, from section and body blocks
lexical search: available; semantic search: available
collections: All docs
```
