# Changelog

## 1.0.0 (2026-11-26)
- `/expense-tracker <receipt or note>`: logs merchant, date, amount and category from receipt photos, PDFs, pasted text, order emails or quick notes like "coffee 4.50".
- Bank and card CSV import: finds the columns itself, skips card payments and transfers, nets refunds.
- Private **Expenses** dashboard artifact: month view, category bars with budget markers, daily chart, editable list, add form, budgets and home currency.
- Monthly summaries with change from last month, budgets, top merchants and biggest expenses; CSV export.
- Duplicate check before saving, card numbers cut to the last 4 digits, foreign currency kept with a home-currency amount.
- Scripts: `parse_receipt.py`, `prepare_expenses.py`, `summarize.py`, `check_update.py`. Evals in `evals/`.
