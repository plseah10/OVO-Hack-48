# Arena output

No official starter kit or format was available to us, so this is our own format.
`python -m scripts.run_arena` runs the live agent on all 135 labelled emails in `data/` and writes:

- `triage.csv`: category, risk, priority, reasons and next step for each email. Opens in Excel.
- `answers.json`: the same, plus the deal details, missing items, route and drafted reply.

The script refuses to write either file unless the live AI handled every email.
