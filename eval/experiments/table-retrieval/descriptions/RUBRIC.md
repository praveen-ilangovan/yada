# Writing a knowledge description of a table

A knowledge description says **what information a table contains**, so that someone searching a document collection
can recognise that this table holds what they are looking for, even when they use other words than the table's
headers. It is not a summary of what the data shows, and it does not answer questions about the table.

## Describe, as far as the table and its context support

1. **Subject:** what the table is about.
2. **Entities:** what one row, and one column, represents.
3. **Attributes and measurements:** what is recorded for them, with units and how each is measured or scored.
4. **Relationships between dimensions:** how rows, columns and groups relate (for example "results per system for
   each task, on the development and test sets").
5. **Coverage:** the period, place, population or setting the table covers, where stated.
6. **Units and conventions:** units, scales, percentages, currencies, how values are written.
7. **Categories and terminology:** the categories, groups, items and terms the table uses, **by name** (for example the
   names of the incident types, tasks, measures or kinds of information it lists), so a reader can recognise them.
   Where an abbreviation or technical term has a standard meaning that a searcher might use instead, you may give that
   meaning too (see the rules on grounding).
8. **Scope and qualifications:** what is included or excluded, conditions, caveats, sources, as the table, its caption
   or its notes state them.
9. **Special values and notation:** what dashes, blank cells, ranges, symbols, note markers and similar notation mean,
   where the table or its notes say so (and say so where the meaning is not stated).
10. **Organisation, where it affects meaning:** header levels, row groups, a transposed layout, a title or instruction
    row.

## Rules

- **Describe the information available, not what it shows.** Do not report findings, results, rankings, best or worst
  values, extremes, trends, comparisons, totals you compute, or conclusions. Do not quote individual data values,
  except values that define the table's scope (a date, a period, a dosage or a mix specification that identifies what
  the table is about, a threshold stated in a note).
- **One table only.** Describe this table alone. Do not mention other tables, companion or related tables, or
  measurements, attributes or categories that appear only elsewhere in the document, even if the context mentions
  them. The context is there to help you understand this table (its subject, terminology, setting and qualifications),
  not to be described in its own right.
- **Stay grounded.** Everything you state must follow from the table, its caption or label, its notes, or context
  that clearly applies to it. You may expand an abbreviation or name a well-established equivalent term (for example
  what a benchmark's acronym stands for or what kind of task it is) when that meaning is standard and unambiguous;
  list every such addition in the provenance file (below), so a reviewer can check or remove it. Do not speculate.
- **No markup talk.** Do not describe the input format (Markdown, transcription notes, HTML comments). The comment at
  the top of each table file is provenance for you, not part of the table.
- **Length:** as long as the table needs to be described completely, and no longer. Plain prose. No headings, no
  bullet lists, no Markdown formatting.

## Output, per table `<id>`

- `<id>.md`: the description only, plain prose.
- `<id>.provenance.md`: for each sentence of the description, where its content comes from (table, caption or label,
  notes, context, or general knowledge), and a list of every term or meaning you added from general knowledge with a
  one-line justification.
