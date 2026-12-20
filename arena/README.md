# Arena output

No official starter kit or format was available to us, so this is our own format.
`python -m scripts.run_arena` runs the live agent on all 135 labelled emails in `data/` and writes:

- `triage.csv`: category, risk, priority, reasons and next step for each email. Opens in Excel.
- `answers.json`: the same, plus the deal details, missing items, route and drafted reply.

The script refuses to write either file unless the live AI handled every email.

## When this output was made

The live Adaption models read the emails and wrote the replies on 19 December 2026. On 20 December we recalculated the results from those saved readings, because the rule for free email addresses had changed. Four risk scores dropped by 10 points (a01, r03, h29 and v16), along with their listed reasons. No category, risk level, priority, route or reply changed.
