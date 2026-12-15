# Tax tags, savings goals and card rewards

Read this when the user marks something deductible, asks for a year-end tax summary, sets a savings goal, or asks which card to use.

## Deductible tags and the year-end summary

Set `"deductible"` on an expense when the user says it is (or asks "is this deductible?" and confirms they want it tagged). Use one of: `charity`, `medical`, `business`, `education`, `home-office`, `other`. Never decide on your own that something is deductible; you may suggest it ("Donations to a registered charity are often deductible. Tag it?").

`"receipt"` says where the proof is: the uploaded file name, a Drive link, or "email from Red Cross 2026-03-01". When the user sends a receipt photo or PDF for a tagged expense, set `receipt` to its file name so the summary can show what is missing.

Year end: `summarize.py expenses.json --tax 2026` gives totals by type, expenses with no receipt saved, and charity gifts of $250 or more (in the US these need a written acknowledgment from the charity before filing). `--tax 2026 --csv tax-2026.csv` exports only the deductible rows, with the `deductible` and `receipt` columns, for a tax preparer.

What to say, and stop there (US, tax year 2026; other countries: give the summary and suggest their local rules or a preparer):
- From 2026, people who take the standard deduction can still deduct cash gifts to qualifying charities, up to $1,000 single or $2,000 married filing jointly. Itemizers' charity deduction now only counts the part above 0.5% of income.
- Medical costs only help when itemizing, and only the part above 7.5% of adjusted gross income.
- Business and home-office costs belong to self-employment (Schedule C), not to W-2 employees.
- Link https://www.irs.gov/credits-and-deductions-for-individuals and say this is a record, not tax advice.

## Savings goals

Goals live in `meta/settings.goals` (the dashboard shows them as progress bars):

```json
{"name": "Emergency fund", "target": 10000, "saved": 2500, "by": "2027-06",
 "contributions": [{"date": "2026-11-30", "amount": 400}]}
```

- "Put $400 in the emergency fund": append a contribution (don't rewrite `saved`).
- `summarize.py expenses.json --goals --settings settings.json` gives progress, the monthly amount each dated goal needs, and status: on track (saves over the last 3 months keep up), behind, reached, past due.
- With `monthlyIncome` in settings it also shows the room: income minus average spending of the last 3 full months, against what the goals need. If the goals need more than the room, say by how much and offer the two levers: move a date, or a category budget to trim (name the biggest non-essential category from the numbers).
- Ask for income only when planning needs it, once, and save it. Take-home pay, not salary.

## Best card per category

Cards live in `meta/settings.cards`. Store a name, the last 4 digits, and the rates the user gives. Never store full card numbers.

```json
{"name": "Amex Gold", "last4": "1004", "unit": "x", "pointValue": 1.0,
 "rates": {"Dining": 4, "Groceries": 4, "Travel": 3, "*": 1}, "caps": {"Groceries": 25000}}
```

- `unit`: `%` for cash back, `x` for points or miles. `pointValue` is cents per point (1.0 if the user doesn't know; say so).
- `rates` keys are the category names from `categories.md`; `*` is everything else. `caps` is the yearly spend that earns the bonus rate.
- Use the rates the user gives. If they only name the card, you may look up its current reward rates on the issuer's page, show them, and save only after they confirm. Rotating 5% categories change each quarter: ask which ones are active.
- `summarize.py expenses.json --cards --settings settings.json` ranks the best card per category over the last 12 months and, for expenses with a known card, how much more the best card would have earned.
- "Which card for groceries?": one line from the table. Don't recommend opening new cards or carrying a balance; interest wipes out any reward.
