# Changelog

## 1.4.0 (2026-12-31)
- **Find any purchase**: `summarize.py --find "coffee"` answers "how much on coffee this year?" and "when did I buy the blender?".
- **Unusual charges**: `--unusual` lists possible double charges, amounts at least twice a merchant's usual, and bank or late fees.
- **Fixed**: bills paid by autopay ("COMCAST AUTOPAY") were dropped from bank CSV imports as if they were card payments; paychecks were saved as refunds; `1.234,56` was misread; a third of a bill lost precision; "Order confirmation" was taken as the store name.
- Shorter instructions; 6 back-test cases in `tests/test_backtest.py`, 1 new eval.

## 1.3.0 (2026-12-24)
- **Safe to spend**: `summarize.py --safe` gives a daily amount for the rest of the month, after what is spent and the repeating charges still to come, plus what is left per category.
- **Money to get back**: `returnBy` and `owed` on an expense; `--back` lists return windows closing soon and who still owes you.
- **Fixed**: `prepare_expenses.py` dropped the `deductible` and `receipt` fields on save, so tax tags from 1.2.0 were lost. They are kept now.
- 3 new tests, 1 new eval; README version line corrected.

## 1.2.0 (2026-12-15)
- **Tax and receipts**: `deductible` (charity, medical, business, education, home-office, other) and `receipt` on expenses. `summarize.py --tax 2026` gives the year's deductible totals by type, expenses with no receipt saved, and charity gifts of $250+ that need a written acknowledgment; `--tax 2026 --csv` exports just those rows for a tax preparer.
- **Savings goals**: goals with a target, date and contributions in `meta/settings.goals`. `summarize.py --goals` shows progress, the monthly amount each goal needs, on-track or behind, and (with `monthlyIncome`) whether spending leaves room. The dashboard shows goal progress bars.
- **Best card per category**: save cards with their reward rates; `summarize.py --cards` names the best card for each category over the last 12 months and the rewards missed on expenses paid with another card.
- New `references/tax-goals-cards.md`; 3 new tests, 2 new evals.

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
