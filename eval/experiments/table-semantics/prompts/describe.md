You will be given one table taken from a document{{WITH}}. Write a description of it for a reader who cannot see the table and needs to understand it well enough to answer questions about it.

Cover, as far as the input allows:
1. What the table is about and what it is for (subject, place, period, source).
2. What one row represents and what each column (or column group) represents, with units.
3. How it is organised: header levels, merged cells, row groups, subtotals and totals, and what they mean.
4. The notable facts, with exact figures from the table: largest and smallest values, trends, comparisons, totals.
5. What any notes, symbols, blank cells or special values (such as dashes, "n/a", or values with "<" or ">" signs) mean.

Rules:
- State only what the input supports. If something a reader would expect (for example the unit or the period) is not given, say that it is not stated rather than guessing.
- Quote figures exactly as they appear; if you calculate something (a sum, a difference), say that it is calculated.
- Do not describe the formatting of the input itself (markup, XML, JSON), only the table it contains.
- Write plain prose, 150 to 400 words.

{{INPUT_LABEL}}
{{INPUT}}
