---
name: expense-tracker
description: Logs expenses from receipts (photos, PDFs, pasted text, order emails, bank CSVs) or quick notes like "spent $12 on lunch", keeps them on a private Expenses dashboard, and answers spending questions - monthly summaries, what is safe to spend per day, budget pace, trip totals, repeating charges, return deadlines and who owes the user, tax-deductible totals, savings goals, best card per category. Use whenever the user shares a receipt, says they spent or paid for something, splits a bill or gets paid back, wants to track, categorize or export spending, asks how much they spent or can still spend, asks what can still be returned, sets a budget or savings goal, marks something tax-deductible, or asks which credit card to use, even if they never say "expense tracker". Not for business accounting, filing taxes or invoicing others.
---

# Expense Tracker

Version: 1.3.0 · Source and updates: https://github.com/yaswanth8/expense-tracker-skill

Rules that matter most:
- **Every number comes from the receipt or the user.** Never guess an amount or date; if the total is unreadable, ask.
- **Ask little.** Ask only for what is missing (section 2).
- **Keep it private.** Store at most a card's last 4 digits; never account numbers, addresses or barcodes.

**Update check** (once per conversation): run `python3 scripts/check_update.py`, or without code fetch `https://raw.githubusercontent.com/yaswanth8/expense-tracker-skill/main/expense-tracker/VERSION`. If newer than the Version line, end with: "A newer Expense Tracker (vX.Y.Z) is out: download https://github.com/yaswanth8/expense-tracker-skill/raw/main/dist/expense-tracker.zip and upload it again in Customize → Skills." Otherwise say nothing.

## 1. Pick the job (don't ask)

- **Log** (default): a receipt, order email, or "spent / paid X for Y". Sections 2-4.
- **Import**: a bank or card statement. Section 3 per row; skip card payments and own-account transfers; save in one batch.
- **Summarize**: "how much did I spend", "what can I still spend", "the Goa trip", "who owes me", "what can I still return", or a scheduled run. Section 5.
- **Manage**: fix, recategorize, tag, delete, budgets, home currency, export. Section 6.
- **Plan**: deductible tags and the year-end tax summary, savings goals, best card per category. Section 7.

Several jobs in one message: log first, then summarize.

## 2. Ask only if you must

| Field | If missing |
|---|---|
| amount | **Ask.** Never estimate. |
| date | Today in the user's time zone; say "dated today". Look harder on receipts first. |
| merchant | What they wrote ("lunch"). |
| category | Pick from `references/categories.md`. |
| currency | Receipt symbol/country, else dashboard home currency, else locale. |

## 3. Read the receipt

```json
{"date": "2026-11-25", "merchant": "Trader Joe's", "amount": 48.17, "currency": "USD", "category": "Groceries",
 "tax": 1.92, "tip": null, "card": "4821", "tags": [], "share": null, "returnBy": null, "owed": null, "deductible": null, "receipt": null, "note": "", "source": "photo"}
```

- **amount**: the final total paid, after discounts, with tax and tip (handwritten tips too).
- **merchant**: the everyday name. Strip store numbers, city, `SQ *`, `TST*`, `POS`, `PAYPAL *`.
- **date**: `YYYY-MM-DD`; day/month order follows the receipt's country.
- **Refunds** are negative, in the original category.
- **Split bills**: when the user paid for a group but only part is theirs ("split 3 ways", "my half"), keep the full `amount` and set `share` to their part (0.5, 0.333). Totals count only their share. When they name who owes them, add `owed: [{"who": "Ben", "amount": 30, "paid": false}]`; "Ben paid me back" sets `paid: true`.
- **Returns**: `returnBy` when the receipt prints a return date or the user gives one. Never assume a store's policy.
- **Tags**: a trip, event or project the user names ("for the Goa trip", "wedding", "work") goes in `tags` as a short slug (`trip-goa`). Keep applying it until the topic changes.
- **Line-item splits** only on request: two expenses that add up to the total.
- **Foreign currency**: keep `amount`/`currency` and add `home` (statement amount, or a looked-up rate noted in `note`).

With code: `python3 scripts/parse_receipt.py receipt.txt` reads pasted receipt text (check its answer; it's a heuristic). `python3 scripts/prepare_expenses.py --csv statement.csv` maps bank CSV columns itself. Read photos and PDFs directly; ask if the total is blurry, cropped or a pre-authorization hold.

## 4. Save it

Run new expenses through `python3 scripts/prepare_expenses.py new.json --existing existing.json --home USD`: it cleans merchants, fills categories, normalizes tags and share, makes stable ids (`2026-11-25-trader-joes-4817`), drops card-number lookalikes and flags **likely duplicates**. Without code, apply the same rules by hand. Ask before saving a likely duplicate.

**A. Dashboard** (artifacts that can save data): find the **Expenses** artifact (list, title "Expenses"); if none, publish `assets/expenses.html` unchanged with `capabilities: {"db": {}, "user": {}}`, icon `wallet`. Write each expense to `expenses/<id>` (batch for several). Settings in `meta/settings`: `{"currency": "USD", "monthlyBudget": 2000, "budgets": {"Groceries": 450}}`.

**B. No dashboard**: end with one ledger line per expense for the user to keep and paste back later:
`EXPENSE | 2026-11-25 | Trader Joe's | 48.17 USD | Groceries`

**Reply** in two or three lines: what you logged plus one useful number.
> Logged **Trader Joe's, $48.17, Groceries** (Nov 25). Groceries this month: $312.40 of your $450 budget.

Batches get a short table and the total.

## 5. Summarize

Load all expenses (ArtifactData `list` on `expenses`, or pasted ledger lines) into a file, then pick the report that answers the question:

| Question | Command |
|---|---|
| "this month", "how am I doing", monthly report | `summarize.py expenses.json --month 2026-11 --settings settings.json` |
| "the Goa trip", "the wedding" | `summarize.py expenses.json --tag trip-goa` |
| "this year", "year in review" | `summarize.py expenses.json --year 2026` |
| "what do I pay every month" | `summarize.py expenses.json --recurring` |
| "what can I still spend", "can I afford dinner out" | `summarize.py expenses.json --safe --settings settings.json` |
| "what can I return", "who owes me" | `summarize.py expenses.json --back [--days 14]` |

Add `--json` for the numbers. Without code, compute the same and double-check the sums.

The monthly report includes change from last month, budgets, top merchants, and, for the month in progress, **budget pace**: the projected month-end total and categories on pace to go over ("On pace for $1,310 by month-end, Dining heading over"). Lead with anything over or heading over budget.

```
November 2026: $1,284.50 across 23 expenses, up 12% from October ($1,146.80).
| Category | Spent | Share | Budget |
| Groceries | $412.30 | 32% | $450 · 92% |
| Dining | $286.75 | 22% | $250 · over by $36.75 |
Biggest: Delta Air Lines $189.00 (Nov 3). Top merchants: Trader Joe's $210, Uber $96.
```

**Safe to spend**: lead with the daily figure ("about $31 a day until Dec 31, after rent and Netflix still to come"), then any category already used up. It needs `monthlyBudget`; ask for one if missing.

**Repeating charges**: list merchant, monthly and yearly cost. If the subscription-watcher skill is available, offer to hand these over for renewal reminders and cancel advice.

Answer the question asked; "how much on coffee?" is one line. No financial advice or lectures. Monthly summaries on a schedule: `references/scheduling.md`.

## 6. Manage

- **Fix / recategorize / tag**: merge only the changed fields into that document.
- **Delete**: confirm once by name, then delete.
- **Budgets**: write `meta/settings` with category names from `references/categories.md`.
- **Export**: `summarize.py expenses.json --csv out.csv [--month 2026-11] [--tag trip-goa]`, then hand over the file (or a CSV code block without code).
- **Home currency change**: update settings; older expenses keep their saved `home` amounts.

## 7. Plan: taxes, goals, cards

Read `references/tax-goals-cards.md` first. In short:
- **Deductible**: set `deductible` (charity, medical, business, education, home-office, other) only when the user says so, and `receipt` to where the proof is. Year end: `summarize.py expenses.json --tax 2026 [--csv tax-2026.csv]` gives totals by type, missing receipts and gifts needing a charity letter. A record, not tax advice.
- **Savings goals**: `meta/settings.goals` with target, optional `by` month and dated contributions. `--goals --settings settings.json` gives progress, the monthly amount needed, on-track status and, with `monthlyIncome`, whether spending leaves room.
- **Best card**: `meta/settings.cards` with the user's reward rates. `--cards --settings settings.json` names the best card per category and the rewards missed.

## Files

| File | When |
|---|---|
| `references/categories.md` | category choice, splits, refunds, transfers |
| `references/scheduling.md` | monthly summary on a schedule |
| `references/tax-goals-cards.md` | deductible tags, tax summary, savings goals, card rewards |
| `scripts/parse_receipt.py` | receipt text |
| `scripts/prepare_expenses.py` | cleaning, ids, tags, shares, duplicates, CSV import |
| `scripts/summarize.py` | month, safe to spend, returns and owed, tag, year, recurring, tax, goals, cards, CSV export |
