# Changelog

## 1.1.0 (2026-12-10)
- **Budget pace**: for the month in progress, summaries project the month-end total and name categories on pace to go over budget. The dashboard shows "on pace for" under the daily average.
- **Split bills**: `share` records the user's part of a group bill; every total counts only that part.
- **Tags and trip totals**: `tags` on expenses (`trip-goa`), `summarize.py --tag` for a tag's total across months, tag search on the dashboard, `--tag` on CSV export.
- **Repeating charges**: `summarize.py --recurring` lists merchants charged every month at a steady amount, with yearly cost; hands off to subscription-watcher when installed.
- **Year in review**: `summarize.py --year 2026` gives month-by-month totals and top categories.
- SKILL.md tightened (about 25% shorter); 3 new tests, 2 new evals.

## 1.0.0 (2026-11-26)
- `/expense-tracker <receipt or note>`: logs merchant, date, amount and category from receipt photos, PDFs, pasted text, order emails or quick notes like "coffee 4.50".
- Bank and card CSV import: finds the columns itself, skips card payments and transfers, nets refunds.
- Private **Expenses** dashboard artifact: month view, category bars with budget markers, daily chart, editable list, add form, budgets and home currency.
- Monthly summaries with change from last month, budgets, top merchants and biggest expenses; CSV export.
- Duplicate check before saving, card numbers cut to the last 4 digits, foreign currency kept with a home-currency amount.
- Scripts: `parse_receipt.py`, `prepare_expenses.py`, `summarize.py`, `check_update.py`. Evals in `evals/`.
