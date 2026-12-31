# Expense tracker: a Claude skill

Version 1.4.0 · [Changelog](CHANGELOG.md)

Send Claude a receipt, or just say what you spent. It pulls out the merchant, date, amount and category, saves it to your private **Expenses** dashboard, and tells you where your money went each month.

```
/expense-tracker   (then attach a receipt photo)
/expense-tracker spent 18.40 at Chipotle yesterday
/expense-tracker import this card statement   (attach the CSV)
/expense-tracker how much did I spend on groceries this month?
```

You don't need to type the skill name: "log this receipt" or "how am I doing on my budget?" works too.

## What you get

```
Logged Trader Joe's, $48.17, Groceries (Nov 25). Groceries this month: $312.40 of your $450 budget.
```

```
November 2026: $1,284.50 across 23 expenses, up 12% from October ($1,146.80).

| Category  | Spent   | Share | Budget                |
|-----------|---------|-------|-----------------------|
| Groceries | $412.30 | 32%   | $450 · 92%            |
| Dining    | $286.75 | 22%   | $250 · over by $36.75 |
| Transport | $190.00 | 15%   | –                     |

Biggest: Delta Air Lines $189.00 (Nov 3). Top merchants: Trader Joe's $210, Uber $96.
```

- **Find any purchase.** "How much on coffee this year?" or "when did I buy the blender?" gets one line.
- **Odd charges.** Points out possible double charges, a bill that doubled, and bank fees.
- **Safe to spend.** "What can I still spend?" gives one daily number until month-end, after the bills that haven't landed yet.
- **Money to get back.** Return deadlines before they close, and which friends still owe you for a shared bill.
- **Any receipt.** Photos, PDFs, pasted text, order emails, or a quick "coffee 4.50". It reads the final total (with tax and tip, after discounts), the real purchase date, and the merchant's everyday name.
- **Bank and card statements.** Attach a CSV and it finds the columns itself, skips card payments and transfers, and nets out refunds.
- **A private dashboard.** On plans with artifacts, everything lands on one **Expenses** page: the month's total, change from last month, money left in your budget, a bar per category with its budget marker, a daily chart and every expense, which you can recategorize or delete. Nobody else can see it unless you share it.
- **Budgets and monthly reports.** Set a monthly budget and per-category budgets. Summaries put anything over budget first. Where Claude can schedule tasks, it can send a summary on the 1st of each month.
- **Budget pace.** Mid-month, it projects where you'll land by month-end and names the categories heading over budget, before they go over.
- **Split bills and trips.** Paid for the group? It records your share only. Tag expenses ("the Goa trip", "wedding") and ask for that tag's total any time.
- **Repeating charges and year in review.** Finds what you pay every month (with the yearly cost) and gives a month-by-month view of the whole year.
- **Tax-time ready.** Mark expenses deductible (charity, medical, business...) with where the receipt is. At year end you get totals by type, the receipts still missing, and a CSV for your tax preparer.
- **Savings goals.** Set a target and a date; it tracks progress, tells you the monthly amount needed, and checks whether your spending leaves room for it.
- **Best card for each category.** Tell it your cards' reward rates and it names the card to use for groceries, dining or travel, and what you missed by using another one.
- **Asks little.** Only when the amount is unreadable, or a receipt looks like one you already logged.
- **Private by design.** Card numbers are cut to the last 4 digits. Addresses and barcodes are never stored.

Works on any Claude plan that has skills, including Free. Without a dashboard, it gives you a one-line `EXPENSE | …` record per expense to keep and paste back later.

## Install

- **Claude.ai, any plan including Free**:
  1. Download [`dist/expense-tracker.zip`](dist/expense-tracker.zip).
  2. In Settings → Capabilities, turn on **Code execution and file creation** (called **Create and edit files** in newer layouts).
  3. Upload the zip in **Customize → Skills**.
- **Claude Code**: copy the `expense-tracker/` folder into `~/.claude/skills/`.

## Inside

```
expense-tracker/
├── SKILL.md                     the workflow: reading receipts, saving, summaries
├── assets/expenses.html         the Expenses dashboard (an artifact with a small private database)
├── scripts/parse_receipt.py     merchant, date, total, tax, tip and card last-4 from receipt text
├── scripts/prepare_expenses.py  clean names, categories, ids, duplicate check, bank CSV import
├── scripts/summarize.py         monthly totals, budgets, month-over-month, CSV export
├── scripts/check_update.py      tells you when a newer version is on GitHub
├── VERSION                      the installed version
└── references/
    ├── categories.md            the 15 categories and edge cases (loaded when needed)
    └── scheduling.md            monthly summaries on a schedule (loaded when needed)
```

## Updates

Once per chat the skill reads this repo's `expense-tracker/VERSION` file (a few bytes). If a newer version is out, it adds one line to its reply with the download link; re-upload the new zip to update. Your expenses are never sent anywhere.

## Development

```
python3 -m unittest discover tests   # script tests
python3 tools/build.py               # rebuild dist/ after any change in expense-tracker/
python3 tools/build.py --check       # CI: VERSION, SKILL.md, CHANGELOG and dist agree
```

`evals/evals.json` holds the test prompts and checks used to compare the skill against plain Claude (100% vs 73% of checks passed in the first round).

To release: bump `expense-tracker/VERSION` and the `Version:` line in `SKILL.md`, add a CHANGELOG entry, run `tools/build.py`, and push.

Not an accounting or tax tool.
