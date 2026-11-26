#!/usr/bin/env python3
"""Monthly spending summary: totals by category and merchant, change from last month, budgets.

Usage:
  python3 summarize.py expenses.json [--month 2026-11] [--settings settings.json] [--json]
  python3 summarize.py expenses.json --csv out.csv [--month 2026-11]

expenses.json: a list of expense objects, {"<id>": {...}}, or prepare_expenses.py output.
settings.json: {"currency": "USD", "monthlyBudget": 2000, "budgets": {"Groceries": 450}}.
--month defaults to the latest month that has expenses. Amounts use "home" when present
(the expense converted to the home currency), else "amount". Refunds (negative) net out.

Default output is a ready-to-send Markdown summary; --json gives the numbers instead.
"""
import csv
import json
import sys
from collections import defaultdict

SYMBOL = {"USD": "$", "INR": "₹", "GBP": "£", "EUR": "€", "CAD": "C$", "AUD": "A$", "JPY": "¥", "SGD": "S$"}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def load(path):
    data = json.load(open(path, encoding="utf-8"))
    if isinstance(data, dict):
        if "docs" in data:
            data = [dict(d["data"], id=d["id"]) for d in data["docs"]]
        else:
            data = [dict(v, id=k) for k, v in data.items()]
    return [d for d in data if isinstance(d, dict) and d.get("date")]


def value(e):
    v = e.get("home", e.get("amount"))
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def prev_month(m):
    y, mo = int(m[:4]), int(m[5:7])
    return f"{y - 1}-12" if mo == 1 else f"{y}-{mo - 1:02d}"


def money(v, cur):
    sym = SYMBOL.get(cur, "")
    s = f"{abs(v):,.2f}"
    s = f"{sym}{s}" if sym else f"{s} {cur}"
    return f"-{s}" if v < 0 else s


def month_name(m):
    return f"{MONTHS[int(m[5:7]) - 1]} {m[:4]}"


def summarize(expenses, month, settings):
    cur = (settings.get("currency") or (expenses[0].get("currency") if expenses else None) or "USD").upper()
    this = [e for e in expenses if e["date"].startswith(month)]
    last_m = prev_month(month)
    last = [e for e in expenses if e["date"].startswith(last_m)]
    by_cat, by_merchant, count_cat, last_cat = defaultdict(float), defaultdict(float), defaultdict(int), defaultdict(float)
    for e in this:
        by_cat[e.get("category") or "Other"] += value(e)
        by_merchant[e.get("merchant") or "Unknown"] += value(e)
        count_cat[e.get("category") or "Other"] += 1
    for e in last:
        last_cat[e.get("category") or "Other"] += value(e)
    total, last_total = round(sum(by_cat.values()), 2), round(sum(last_cat.values()), 2)
    budgets = settings.get("budgets") or {}
    cats = []
    for c, v in sorted(by_cat.items(), key=lambda kv: -kv[1]):
        b = budgets.get(c)
        cats.append({"category": c, "spent": round(v, 2), "count": count_cat[c], "share": round(v / total * 100) if total > 0 else 0,
                     "last_month": round(last_cat.get(c, 0), 2), "budget": b,
                     "over_by": round(v - b, 2) if b and v > b else None, "used_pct": round(v / b * 100) if b else None})
    for c, b in budgets.items():  # budgets with no spending yet
        if c not in by_cat and b:
            cats.append({"category": c, "spent": 0.0, "count": 0, "share": 0, "last_month": round(last_cat.get(c, 0), 2),
                         "budget": b, "over_by": None, "used_pct": 0})
    foreign = sorted({e.get("currency") for e in this if e.get("currency") and e.get("currency").upper() != cur and "home" not in e})
    biggest = sorted(this, key=value, reverse=True)[:3]
    return {
        "month": month, "currency": cur, "total": total, "count": len(this),
        "last_month": last_m, "last_total": last_total,
        "change_pct": round((total - last_total) / last_total * 100) if last_total > 0 else None,
        "monthly_budget": settings.get("monthlyBudget"),
        "categories": cats,
        "top_merchants": [{"merchant": m, "spent": round(v, 2)} for m, v in sorted(by_merchant.items(), key=lambda kv: -kv[1])[:5]],
        "biggest": [{"date": e["date"], "merchant": e.get("merchant"), "amount": round(value(e), 2), "category": e.get("category")} for e in biggest],
        "unconverted_currencies": foreign,
    }


def markdown(s):
    cur = s["currency"]
    if not s["count"]:
        return f"No expenses logged for {month_name(s['month'])} yet."
    head = f"{month_name(s['month'])}: {money(s['total'], cur)} across {s['count']} expense{'s' if s['count'] != 1 else ''}"
    if s["change_pct"] is not None:
        word = "up" if s["change_pct"] > 0 else "down"
        head += f", {word} {abs(s['change_pct'])}% from {MONTHS[int(s['last_month'][5:7]) - 1]} ({money(s['last_total'], cur)})" if s["change_pct"] else f", the same as {MONTHS[int(s['last_month'][5:7]) - 1]}"
    head += "."
    mb = s["monthly_budget"]
    if mb:
        left = mb - s["total"]
        head += f" {money(left, cur)} left of your {money(mb, cur)} monthly budget." if left >= 0 else f" Over your {money(mb, cur)} monthly budget by {money(-left, cur)}."
    out = [head, ""]
    over = [c for c in s["categories"] if c["over_by"]]
    if over:
        out += ["Over budget: " + ", ".join(f"{c['category']} by {money(c['over_by'], cur)}" for c in over) + ".", ""]
    has_budget = any(c["budget"] for c in s["categories"])
    out.append("| Category | Spent | Share |" + (" Budget |" if has_budget else ""))
    out.append("|---|---:|---:|" + ("---|" if has_budget else ""))
    for c in s["categories"]:
        row = f"| {c['category']} | {money(c['spent'], cur)} | {c['share']}% |"
        if has_budget:
            row += (f" {money(c['budget'], cur)} · " + (f"over by {money(c['over_by'], cur)}" if c["over_by"] else f"{c['used_pct']}%") + " |") if c["budget"] else " – |"
        out.append(row)
    out.append("")
    b = s["biggest"][0]
    d = f"{MONTHS[int(b['date'][5:7]) - 1][:3]} {int(b['date'][8:10])}"
    tail = f"Biggest: {b['merchant']} {money(b['amount'], cur)} ({d})."
    tm = [m for m in s["top_merchants"] if m["spent"] > 0][:3]
    if tm:
        tail += " Top merchants: " + ", ".join(f"{m['merchant']} {money(m['spent'], cur)}" for m in tm) + "."
    out.append(tail)
    if s["unconverted_currencies"]:
        out.append(f"Note: some {', '.join(s['unconverted_currencies'])} expenses have no {cur} amount and are counted at face value.")
    return "\n".join(out)


def write_csv(expenses, path, month=None):
    rows = sorted((e for e in expenses if not month or e["date"].startswith(month)), key=lambda e: (e["date"], e.get("merchant", "")))
    cols = ["date", "merchant", "amount", "currency", "home", "category", "tax", "tip", "card", "note", "id"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for e in rows:
            w.writerow({k: e.get(k, "") for k in cols})
    return len(rows)


def main():
    argv = sys.argv[1:]
    opt = lambda n: argv[argv.index(n) + 1] if n in argv and argv.index(n) + 1 < len(argv) else None
    pos = [a for i, a in enumerate(argv) if not a.startswith("--") and (i == 0 or argv[i - 1] not in ("--month", "--settings", "--csv"))]
    if not pos:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    expenses = load(pos[0])
    month = opt("--month")
    if opt("--csv"):
        n = write_csv(expenses, opt("--csv"), month)
        print(f"Wrote {n} expenses to {opt('--csv')}")
        return
    settings = json.load(open(opt("--settings"), encoding="utf-8")) if opt("--settings") else {}
    if not month:
        month = max((e["date"][:7] for e in expenses), default=None)
        if not month:
            print("No expenses logged yet.")
            return
    s = summarize(expenses, month, settings)
    print(json.dumps(s, ensure_ascii=False, indent=1) if "--json" in argv else markdown(s))


if __name__ == "__main__":
    main()
