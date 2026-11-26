---
name: expense-tracker
description: Logs expenses from receipts (photos, PDFs, pasted text, emailed receipts, bank CSVs) or quick notes like "spent $12 on lunch", pulling out merchant, date, amount and category, saves them to a private Expenses dashboard, and answers spending questions with monthly summaries, category totals and budgets. Use whenever the user shares a receipt or bill, says they spent or paid for something, wants to track, log or categorize spending, asks how much they spent on something or this month, sets a budget, or wants a monthly spending report or export, even if they never say "expense tracker". Not for business accounting, taxes or invoicing others.
---

# Expense Tracker

Version: 1.0.0 · Source and updates: https://github.com/yaswanth8/expense-tracker-skill

Turn receipts and quick notes into a clean expense list, keep it on a private dashboard, and answer "where did my money go?" with real numbers. Works on any Claude plan that has skills. The dashboard, scripts and scheduled summaries are used when the session has them.

Three things matter more than anything else here:
- **Every number comes from the receipt or the user.** Never guess an amount or a date. A wrong total quietly poisons every summary after it, so when the total is unreadable, ask.
- **Ask little.** Most receipts answer everything. Ask only for what is missing (section 2).
- **Keep it private.** Store at most a card's last 4 digits. Never store full card numbers, account numbers, addresses or barcodes, even if they are on the receipt.

**Update check** (once per conversation; reads a few bytes): with code, run `python3 scripts/check_update.py`; without code, fetch `https://raw.githubusercontent.com/yaswanth8/expense-tracker-skill/main/expense-tracker/VERSION`. If it is higher than the Version line above, end your reply with one line: "A newer Expense Tracker (vX.Y.Z) is out: download https://github.com/yaswanth8/expense-tracker-skill/raw/main/dist/expense-tracker.zip and re-upload it in Customize → Skills." If the check fails, say nothing about it.

## Quick start

`/expense-tracker <anything>`: a receipt, "coffee 4.50", a bank CSV, or a question like "how much did I spend on food this month?". Decide the job (section 1), do it, and reply in a few lines.

## 1. What do they want?

Decide without asking:
- **Log** (default): a receipt image or PDF, pasted receipt text, an order email, or "spent / paid / bought X for Y". Sections 2 and 3, then save (section 4).
- **Import**: a bank or card statement (CSV, PDF, screenshot) with many rows. Section 3 for each row, skip card payments and transfers between their own accounts, then save in one batch.
- **Summarize**: "how much did I spend", "this month", "on groceries", "monthly report", "compare to last month", or a scheduled run. Section 5.
- **Manage**: fix, recategorize, delete, set a budget, change home currency, export CSV. Section 6.

One message can hold several jobs ("here are 3 receipts, and how am I doing this month?"). Do them in that order: log first, then summarize.

## 2. Ask only if you must

Ask one short message (AskUserQuestion when it exists) only when something below is genuinely missing. Everything else has a default:

| Field | Missing? |
|---|---|
| amount | **Ask.** Never estimate. |
| date | Use today in the user's time zone and say so in the reply ("dated today"). For a receipt, look harder first: the date is usually near the top or by the card line. |
| merchant | Use what they wrote ("lunch") as the merchant. |
| category | Pick one from `references/categories.md`; don't ask. |
| currency | The receipt's symbol or country, else the dashboard's home currency, else the user's locale. |

## 3. Read the receipt

Pull out one expense per receipt (or per row of a statement):

```json
{"date": "2026-11-25", "merchant": "Trader Joe's", "amount": 48.17, "currency": "USD",
 "category": "Groceries", "tax": 1.92, "tip": null, "card": "4821", "note": "", "source": "photo"}
```

- **amount** is the final total actually paid: after discounts, with tax and tip. Not the subtotal, not "amount due" on a split bill unless that's what they paid. If a tip was written in by hand, include it.
- **merchant** is the business's everyday name ("Trader Joe's", not "TRADER JOE'S #552 SAN JOSE CA"). Statement descriptors are noisy: strip store numbers, city, `SQ *`, `TST*`, `POS`, `PAYPAL *` prefixes.
- **date** is the purchase date in `YYYY-MM-DD`. Read day/month order from the receipt's country (03/04 is 3 April in the UK and India, March 4 in the US).
- **source** says where it came from: `photo`, `pdf`, `text`, `email`, `csv` or `typed`.
- **Refunds and returns** are negative amounts in the original category.
- **Line items** only when the user asks to split ("put the wine under Dining, the rest Groceries"): then log two expenses that add up to the total.
- **Foreign currency**: keep the receipt's `amount` and `currency`. When it differs from the home currency, also add `home` (the amount in home currency) using the card-statement amount if the user has it, else a rate you looked up, and say which in `note`.

**With code**, the scripts do the fiddly parts and cost fewer tokens than reasoning them out:
- Pasted or extracted receipt text: `python3 scripts/parse_receipt.py receipt.txt` gives merchant, date, total, tax, tip and last-4 with a confidence note. Check its answer against what you see; it's a heuristic, you're the reader.
- A bank CSV: `python3 scripts/prepare_expenses.py --csv statement.csv` maps the usual column names (Date, Description, Amount, Debit/Credit) itself.

For a photo or PDF, read it directly. If the total is blurry, cropped or the receipt is a pre-authorization (a gas pump hold, a hotel deposit), ask.

## 4. Save it

Run every new expense through `python3 scripts/prepare_expenses.py new.json --existing existing.json --home USD` when you can run code. It cleans the merchant name, fills a category, gives each expense a stable id (`2026-11-25-trader-joes-4817`), drops anything that looks like a full card number, and flags **likely duplicates** (same amount within a day or two at a similar merchant). Without code, apply the same rules by hand.

Ask before saving a likely duplicate ("This looks like the Trader Joe's $48.17 from Nov 25 you already logged. Add it again?"). Receipts get photographed twice and emailed receipts repeat card lines all the time.

Then pick the richest place the session has, quietly:

**A. Dashboard** (Claude with artifacts that can save data). One **Expenses** artifact holds everything. Find it first (Artifact tool `action: "list"`, title "Expenses"); if none exists, publish `assets/expenses.html` unchanged with `capabilities: {"db": {}, "user": {}}` and icon `wallet`. Write each expense with the ArtifactData tool to `expenses/<id>` (use `batch` for more than one). Settings live in `meta/settings`: `{"currency": "USD", "monthlyBudget": 2000, "budgets": {"Groceries": 450}}`. Write the home currency there the first time, from the first receipt's currency.

**B. No dashboard.** End the reply with one ledger line per expense and tell the user to keep them (a note, a doc) and paste them back for summaries:

`EXPENSE | 2026-11-25 | Trader Joe's | 48.17 USD | Groceries`

**Reply** in two or three lines: what you logged, and one useful number. For example:

> Logged **Trader Joe's, $48.17, Groceries** (Nov 25). Groceries this month: $312.40 of your $450 budget.

For a batch, a short table (date, merchant, category, amount) and the total. Don't restate the whole receipt.

## 5. Summarize

Read all expenses (ArtifactData `list` on `expenses`, or the ledger lines the user pasted). **With code**, save them to a file and run `python3 scripts/summarize.py expenses.json --month 2026-11 --settings settings.json`; it returns totals by category and merchant, the change from last month, budget status and the biggest expenses, already formatted. Without code, compute the same by hand and double-check the sum.

Answer the question asked. "How much on coffee?" gets one line with the number and the count. A monthly report looks like:

```
November 2026: $1,284.50 across 23 expenses, up 12% from October ($1,146.80).

| Category      | Spent   | Share | Budget        |
|---------------|---------|-------|---------------|
| Groceries     | $412.30 | 32%   | $450 · 92%    |
| Dining        | $286.75 | 22%   | $250 · over by $36.75 |
| Transport     | $190.00 | 15%   | –             |

Biggest: Delta Air Lines $189.00 (Nov 3). Top merchants: Trader Joe's $210, Uber $96.
```

Put over-budget categories first in a sentence when there are any. Mention a pattern only when the numbers show it (a category up a lot from last month, a subscription that repeats). Never give financial advice beyond what the numbers say, and never lecture about spending.

Monthly summaries on a schedule: see `references/scheduling.md`.

## 6. Manage

- **Fix / recategorize**: update that expense document (merge only the changed fields). Changes made on the dashboard are already saved.
- **Delete**: confirm once naming the expense, then delete the document.
- **Budgets**: write `meta/settings`. A category budget uses the category names in `references/categories.md`.
- **Export**: `python3 scripts/summarize.py expenses.json --csv expenses.csv` writes a CSV of every expense (optionally `--month`); hand the file to the user. Without code, give the rows as a CSV code block.
- **Home currency change**: update settings and tell the user older expenses keep their saved `home` amounts.

## Files

| File | When |
|---|---|
| `references/categories.md` | choosing a category, splits, refunds, transfers |
| `references/scheduling.md` | setting up a monthly summary |
| `scripts/parse_receipt.py` | reading receipt text |
| `scripts/prepare_expenses.py` | cleaning, ids, duplicates, bank CSV import |
| `scripts/summarize.py` | totals, budgets, month-over-month, CSV export |
| `scripts/check_update.py` | the once-per-chat update check |
| `assets/expenses.html` | first dashboard publish |
