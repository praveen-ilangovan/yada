# Experiment 008 plans, unmodified

## C1 · answered

1. Establish the ground rules from context.txt: the register should cover exactly 1 April 2024 to 31 March 2025, be in payment order, and any purchase of £10,000 or more requires director approval (though the CSV has no approval column).
2. Check payment ID integrity: verify IDs are sequential from PAY-00001, look for gaps/duplicates/out-of-order IDs (already spotted a gap at PAY-00601).
3. Check date integrity: verify every date is valid, within the financial year range, and non-decreasing in payment order.
4. Check for duplicate invoice references and duplicate (supplier + invoice) pairs, which would indicate double-payment.
5. Check amount data quality: negative/zero values, non-numeric entries, inconsistent quoting/formatting, and amounts >= £10,000 (director-approval rule).
6. Check supplier-to-invoice-reference consistency: the invoice ref prefix should match the supplier's initials (e.g. 'Ashmere Supplies Ltd' -> ASL), flagging mismatches.
7. Check cost centre and category values against a known valid set, flagging missing/invalid entries.
8. Summarise all discrepancies found with specific payment IDs so the user can be answered with concrete evidence.

### Reply as returned

```
{
  "steps": [
    "Establish the ground rules from context.txt: the register should cover exactly 1 April 2024 to 31 March 2025, be in payment order, and any purchase of £10,000 or more requires director approval (though the CSV has no approval column).",
    "Check payment ID integrity: verify IDs are sequential from PAY-00001, look for gaps/duplicates/out-of-order IDs (already spotted a gap at PAY-00601).",
    "Check date integrity: verify every date is valid, within the financial year range, and non-decreasing in payment order.",
    "Check for duplicate invoice references and duplicate (supplier + invoice) pairs, which would indicate double-payment.",
    "Check amount data quality: negative/zero values, non-numeric entries, inconsistent quoting/formatting, and amounts >= £10,000 (director-approval rule).",
    "Check supplier-to-invoice-reference consistency: the invoice ref prefix should match the supplier's initials (e.g. 'Ashmere Supplies Ltd' -> ASL), flagging mismatches.",
    "Check cost centre and category values against a known valid set, flagging missing/invalid entries.",
    "Summarise all discrepancies found with specific payment IDs so the user can be answered with concrete evidence."
  ]
}
```

### Reasoning

Let me lay out a plan for investigating discrepancies. I've already found a few things but I should describe the full set of checks I intend to perform. Let me think about what kinds of discrepancies to check for.

Let me formulate the plan clearly without executing more.

---
