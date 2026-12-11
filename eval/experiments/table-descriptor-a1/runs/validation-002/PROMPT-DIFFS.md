# Exact prompt differences (templates; the filled context and table text is byte-identical in all three)

## V1 -> V2

```diff
--- prompts/describe-v3.md (V1)
+++ prompts/describe-v3-fields.md (V2)
@@ -21,2 +21,18 @@
 
+Fields of your answer:
+- "description": the prose description. It must be useful on its own to a reader who never sees the other fields: include in it everything that matters for understanding the table, including the expansions and domain terms that help a reader. Do not refer to the other fields.
+- "structure.rows": what one row represents (the unit of observation) and how rows are identified.
+- "structure.columns": one entry per column, in order. "header": the column's header text as the input gives it (its full path if headers have several levels). "kind": the type of values the column holds (for example identifier, category, number, date or time, text, flag). "role": the column's function in the table (for example identifier, dimension or grouping, measure, attribute, annotation). "unit": the unit as the table or its context states it; empty if none is stated.
+- "structure.organisation": the logical arrangement: what rows and columns stand for, how headers combine, how rows are grouped or ordered, wide or long form; only what the input shows.
+- "structure.extent": how far the table extends: counts of rows, columns and categories, as the input shows them.
+- "structure.physical_layout": the table's own physical structure as the input shows it: number of header rows, merged cells, where the caption and notes sit. Not the format the input is written in (do not describe Markdown, HTML, JSON or XML syntax). Empty if the input shows nothing more than the rows and columns.
+- "structure.merged_cells": only cells the input shows as merged: their text, what they cover, what they mean. Empty if none.
+- "structure.annotations": note markers and symbols in the table: the marker, its meaning as stated, and the cell, row or column it applies to.
+- "structure.interpretations": only structural readings that the input does not state or show directly, each with what it rests on. Do not repeat facts the input states. Empty if there are none.
+- "semantics.subject": what the table is about, in one phrase. "semantics.entities": what the rows describe. "semantics.measurements": what is measured or recorded, with units. "semantics.relationships": how the dimensions relate (what is recorded for what), never findings from the values. "semantics.coverage": the period, places and population or setting covered. "semantics.scope_and_qualifications": limits and conditions on the data. "semantics.special_values": notation and special values and what they mean; "stated" is true only if the input states the meaning.
+- "enrichment": terms not in the input's wording that help a reader: expansions of abbreviations, synonyms, domain terms. "expresses": what in the table the term renders. "basis": where it comes from. Empty if none would help.
+- "uncertainties": only things that matter for understanding the table and that the input leaves unstated. Not things the table simply does not contain, and not conventions any reader of such a table knows. Empty if there are none.
+- "provenance.sources_used": which parts of the input you drew on.
+Put each fact in the field it belongs to, rather than repeating it across fields; the description is the exception, since it must stand alone.
+
 Answer with one JSON object in the given format. Use an empty string or an empty list where a field does not apply.
```

## V1 -> V3

```diff
--- prompts/describe-v3.md (V1)
+++ prompts/describe-v3-prose.md (V3)
@@ -1,6 +1,2 @@
 You will be given a table from a document, with what is known about its context. Describe the knowledge this table contains, for someone who needs to understand what information it holds without seeing it.
-
-Your answer has two parts:
-- "description": prose that stands on its own. A reader who has not seen the table, and will not see the other fields of your answer, must be able to understand from it alone what the table holds. Do not refer to the other fields.
-- the other fields: the same knowledge in structured form.
 
@@ -15,9 +11,7 @@
 - Describe the logical table as far as the input establishes it. Do not invent physical structure the input does not show: if the input does not show header rows, merged cells or layout, do not state them.
-- Keep apart what the input states and what you interpret from it. In "structure", state what the input shows; put a structural reading you infer (for example which header a value belongs to when alignment is lost) in "interpretations", with what it rests on. In the prose, word such a reading as an interpretation.
+- Keep apart what the input states and what you interpret from it: word a structural reading you infer (for example which header a value belongs to when alignment is lost) as an interpretation, with what it rests on.
 - State only what the input supports. Where something that matters for understanding the table is not stated (a unit, a period, what a symbol means), say so; do not list things the table simply does not contain.
-- Every term you add from general knowledge goes in "enrichment" with its basis, and is not stated as a fact about this table unless the input supports it.
+- A term you add from general knowledge is not stated as a fact about this table unless the input supports it.
 - Describe the table, not the input's format.
 - Be as complete as the table needs; do not pad.
-
-Answer with one JSON object in the given format. Use an empty string or an empty list where a field does not apply.
 
```
