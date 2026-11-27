# Agent judge: its report and the audit of its isolation (2026-11-27)

**Judge:** a fresh general-purpose Claude agent (the same model family as Mike), started with no context from the
session that prepared this package: it had not seen either earlier assessment, the interim comparison, the sealed key,
the results or the run reports.

**What it was given**, in a folder of its own outside the repository: `rubric.md` (sections 1 to 3 of the approved
rubric, identical to the judges' copy here), `questions/`, the corrected `answers/` (after the passage fix of
2026-11-27) and a blank sheet. It was told to read and write only inside that folder, not to use git, the repository or
the web, and not to summarise its scores. Its sheet, `agent-judge.csv`, is copied unchanged.

## Isolation: what it reported and what the audit found

It reported keeping a working file (`scores.tsv`) and a helper script (`fill.py`) one level up, in the scratchpad
folder containing its own, and deleting both. An audit of its 42 tool calls (its transcript) confirms that every
command worked inside its folder except those two files, and one `ls` of that parent folder, run after the sheet was
complete and not mentioned in its report: it listed names only (`interim-comparison.md`, `judge`, `m005.json`,
`m006.json`, `mike`, `rebuilt`). Nothing outside its folder was read. The breach could not have influenced its scores.

## Validation

`eval/validate_assessment.py`: valid, no warnings (37 rows; core marks and gate per the rubric; every score below 4
justified by a deduction naming its dimension). Every correctness score follows rubric 2.3 from its tagged errors
(minor -1, at most -2; major -2; critical caps at 1); severity tags appear on correctness deductions only.

## Its report, as given

> All 37 rows of `assessment.csv` are filled in, one per answer. Every rating below 4 has a deduction naming its
> dimension, and the header and column order are unchanged.
>
> **Problems with the materials:**
> - In W3-07 the passages cited for Austerlitz and the first oak come from other scenes (the ferry, and the second
>   oak). The passage cited for the final illness is about the old prince's paralysis, not Andrew's. I scored this as
>   the answer's error, but it looks like a retrieval failure.
> - Several cited passages are fragments, for example R4-06 P11 ("It seems, however, highly probable that two different
>   notions are") and P5 at the start of W3-02. None of them changed a score.
> - A few passages carry page-header text, such as the stray "Audio N" in W3-05 P10. Like the dropped em dashes, this
>   is harmless.
> - U4-02 declares its status as `not_found` but gives a full answer. I scored it normally.
>
> **Rubric rules I found ambiguous, and how I applied them:**
> - **Quotation marks around a close paraphrase.** W3-05 quotes "the running and shouting", but the source says "as we
>   ran, shouting". I counted this as a misquotation (Grounding -1), not an invented quotation capped at 1. X3-04 puts
>   Marbury's words "whose duty is to say what the law is" into Hamilton's mouth; that is invented, so its Grounding is
>   capped at 1.
> - **Severity tags.** The brief says to tag correctness errors only, so I put no tag on Grounding deductions, including
>   the invented quotation in X3-04.
> - **Invented words that are not false.** The rubric gives these to Grounding unless the words carry a false claim. In
>   X3-04 the substance (courts declare the sense of the law) is true to Hamilton, so I did not lower Correctness.
> - **R4's listed error "Russell explicitly discusses this tension".** It overlaps Core 3's "presented as
>   interpretation". When an answer says Russell names or resolves the tension himself (R4-01, R4-04), I deducted under
>   Correctness, as the Errors line directs. Core 3 is still met if the tension is identified and grounded.
> - **Misreading versus bad citation.** A claim that misreads its passage counts only under Correctness. In M4-01 the
>   objector's "equally incapable of self-government" is presented as Mill's own exception. I deducted Correctness and
>   did not also lower Grounding.
> - **M4's public-cost error.** The listed major error is "costs to public health clearly justify the law". M4-04 says
>   only that a public-charge rationale "could pass", alongside other reasons that protect other people. I treated that
>   hedged version as minor.
> - **"(if anything)" in M4 Core 4.** I marked Core 4 met when the inferred rejection is clear, even if the answer says
>   nothing about what could justify a mandate.
> - **Reasoning versus Completeness.** Where a core limit is missing (X3-06, M4-07), I lowered Reasoning only for how the
>   rest is argued, not for the missing point itself, which Completeness already counts.
> - **The cap of -2 for minor errors.** W3-05 has a third chronology slip (the Pierre ferry scene placed after the
>   oaks). I noted it but did not deduct it, since the cap was already reached.
>
> (It also reported the two working files outside its folder, as described above.)
