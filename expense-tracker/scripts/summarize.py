#!/usr/bin/env python3
"""Monthly spending summary: totals by category and merchant, change from last month, budgets.

Usage:
  python3 summarize.py expenses.json [--month 2026-11] [--settings settings.json] [--today 2026-11-18] [--json]
  python3 summarize.py expenses.json --year 2026 [--json]       # year in review, month by month
  python3 summarize.py expenses.json --tag trip-goa [--json]    # everything with that tag, any month
  python3 summarize.py expenses.json --recurring [--json]       # charges that repeat monthly
  python3 summarize.py expenses.json --csv out.csv [--month 2026-11] [--tag X]

expenses.json: a list of expense objects, {"<id>": {...}}, or prepare_expenses.py output.
settings.json: {"currency": "USD", "monthlyBudget": 2000, "budgets": {"Groceries": 450}}.
--month defaults to the latest month that has expenses. Amounts use "home" when present
(the expense converted to the home currency), else "amount". Refunds (negative) net out.
An expense split with others has "share" (the user's part, 0-1); only that part is counted.
--today (default: the real date) turns on budget pace when the month is in progress:
projected month-end total and categories on pace to go over.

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
        v = float(v)
    except (TypeError, ValueError):
        return 0.0
    try:
        share = float(e.get("share", 1))
    except (TypeError, ValueError):
        share = 1.0
    return v * share if 0 <= share <= 1 else v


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


def days_in(month):
    import calendar
    return calendar.monthrange(int(month[:4]), int(month[5:7]))[1]


def pace(month, today, total, cats, monthly_budget):
    """Projected month-end spend when `today` falls inside `month` (and is at least day 5)."""
    if not today or today[:7] != month:
        return None
    day, n = int(today[8:10]), days_in(month)
    if day < 5 or day >= n:
        return None
    f = n / day
    proj = round(total * f, 2)
    risky = [{"category": c["category"], "projected": round(c["spent"] * f, 2), "budget": c["budget"]}
             for c in cats if c["budget"] and not c["over_by"] and c["spent"] * f > c["budget"]]
    return {"day": day, "days": n, "projected_total": proj,
            "projected_over": round(proj - monthly_budget, 2) if monthly_budget and proj > monthly_budget else None,
            "categories_on_pace_over": risky}


def summarize(expenses, month, settings, today=None):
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
        "pace": pace(month, today, total, cats, settings.get("monthlyBudget")),
    }


def recurring(expenses, months=4, tolerance=0.10):
    """Merchants charged in at least 3 of the last `months` months at a steady amount."""
    if not expenses:
        return []
    last = max(e["date"][:7] for e in expenses)
    window = [last]
    while len(window) < months:
        window.append(prev_month(window[-1]))
    seen = defaultdict(dict)
    for e in expenses:
        m = e["date"][:7]
        if m in window and value(e) > 0:
            seen[(e.get("merchant") or "Unknown")][m] = seen[(e.get("merchant") or "Unknown")].get(m, 0) + value(e)
    out = []
    for merchant, by_m in seen.items():
        if len(by_m) < 3:
            continue
        vals = sorted(by_m.values())
        mid = vals[len(vals) // 2]
        if mid and all(abs(v - mid) <= tolerance * mid for v in vals):
            out.append({"merchant": merchant, "monthly": round(mid, 2), "months": sorted(by_m), "yearly": round(mid * 12, 2)})
    return sorted(out, key=lambda r: -r["monthly"])


def year_review(expenses, year):
    rows = [e for e in expenses if e["date"].startswith(str(year))]
    by_m, by_c = defaultdict(float), defaultdict(float)
    for e in rows:
        by_m[e["date"][:7]] += value(e)
        by_c[e.get("category") or "Other"] += value(e)
    total = round(sum(by_m.values()), 2)
    months = [{"month": m, "spent": round(v, 2)} for m, v in sorted(by_m.items())]
    return {"year": str(year), "total": total, "count": len(rows),
            "monthly_average": round(total / len(months), 2) if months else 0,
            "months": months,
            "categories": [{"category": c, "spent": round(v, 2), "share": round(v / total * 100) if total > 0 else 0}
                           for c, v in sorted(by_c.items(), key=lambda kv: -kv[1])],
            "highest_month": max(months, key=lambda r: r["spent"]) if months else None}


def tag_report(expenses, tag):
    rows = [e for e in expenses if tag in (e.get("tags") or [])]
    by_c = defaultdict(float)
    for e in rows:
        by_c[e.get("category") or "Other"] += value(e)
    dates = sorted(e["date"] for e in rows)
    return {"tag": tag, "total": round(sum(by_c.values()), 2), "count": len(rows),
            "from": dates[0] if dates else None, "to": dates[-1] if dates else None,
            "categories": [{"category": c, "spent": round(v, 2)} for c, v in sorted(by_c.items(), key=lambda kv: -kv[1])]}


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
    p = s.get("pace")
    if p:
        line = f"On pace for {money(p['projected_total'], cur)} by month-end (day {p['day']} of {p['days']})"
        line += f", {money(p['projected_over'], cur)} over budget." if p["projected_over"] else "."
        if p["categories_on_pace_over"]:
            line += " Heading over: " + ", ".join(f"{c['category']} (~{money(c['projected'], cur)} vs {money(c['budget'], cur)})" for c in p["categories_on_pace_over"]) + "."
        out.append(line)
    if s["unconverted_currencies"]:
        out.append(f"Note: some {', '.join(s['unconverted_currencies'])} expenses have no {cur} amount and are counted at face value.")
    return "\n".join(out)


def year_markdown(y, cur):
    if not y["count"]:
        return f"No expenses logged in {y['year']}."
    out = [f"{y['year']}: {money(y['total'], cur)} across {y['count']} expenses, {money(y['monthly_average'], cur)} a month on average."
           + (f" Highest: {month_name(y['highest_month']['month'])} ({money(y['highest_month']['spent'], cur)})." if y["highest_month"] else ""), "",
           "| Month | Spent |", "|---|---:|"]
    out += [f"| {month_name(m['month'])[:3]} | {money(m['spent'], cur)} |" for m in y["months"]]
    out += ["", "Top categories: " + ", ".join(f"{c['category']} {money(c['spent'], cur)} ({c['share']}%)" for c in y["categories"][:5]) + "."]
    return "\n".join(out)


def recurring_markdown(r, cur):
    if not r:
        return "No monthly repeating charges found (needs 3+ months of history)."
    out = ["| Merchant | Monthly | Yearly |", "|---|---:|---:|"]
    out += [f"| {x['merchant']} | {money(x['monthly'], cur)} | {money(x['yearly'], cur)} |" for x in r]
    tot = sum(x["monthly"] for x in r)
    out += ["", f"{len(r)} repeating charge{'s' if len(r) != 1 else ''}: {money(tot, cur)} a month, {money(tot * 12, cur)} a year."]
    return "\n".join(out)


def tag_markdown(t, cur):
    if not t["count"]:
        return f"Nothing tagged {t['tag']} yet."
    return (f"{t['tag']}: {money(t['total'], cur)} across {t['count']} expenses ({t['from']} to {t['to']}). "
            + ", ".join(f"{c['category']} {money(c['spent'], cur)}" for c in t["categories"]) + ".")


def write_csv(expenses, path, month=None, tag=None):
    rows = sorted((e for e in expenses if (not month or e["date"].startswith(month)) and (not tag or tag in (e.get("tags") or []))),
                  key=lambda e: (e["date"], e.get("merchant", "")))
    cols = ["date", "merchant", "amount", "currency", "home", "share", "category", "tags", "tax", "tip", "card", "note", "id"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for e in rows:
            w.writerow({k: (";".join(e[k]) if k == "tags" and isinstance(e.get(k), list) else e.get(k, "")) for k in cols})
    return len(rows)


def main():
    argv = sys.argv[1:]
    opt = lambda n: argv[argv.index(n) + 1] if n in argv and argv.index(n) + 1 < len(argv) else None
    pos = [a for i, a in enumerate(argv) if not a.startswith("--") and (i == 0 or argv[i - 1] not in ("--month", "--settings", "--csv", "--today", "--year", "--tag"))]
    if not pos:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    expenses = load(pos[0])
    month = opt("--month")
    if opt("--csv"):
        n = write_csv(expenses, opt("--csv"), month, opt("--tag"))
        print(f"Wrote {n} expenses to {opt('--csv')}")
        return
    settings = json.load(open(opt("--settings"), encoding="utf-8")) if opt("--settings") else {}
    cur = (settings.get("currency") or (expenses[0].get("currency") if expenses else None) or "USD").upper()
    as_json = "--json" in argv
    for flag, fn, md in (("--year", year_review, year_markdown), ("--tag", tag_report, tag_markdown)):
        if opt(flag):
            r = fn(expenses, opt(flag))
            print(json.dumps(r, ensure_ascii=False, indent=1) if as_json else md(r, cur))
            return
    if "--recurring" in argv:
        r = recurring(expenses)
        print(json.dumps(r, ensure_ascii=False, indent=1) if as_json else recurring_markdown(r, cur))
        return
    if not month:
        month = max((e["date"][:7] for e in expenses), default=None)
        if not month:
            print("No expenses logged yet.")
            return
    import datetime
    s = summarize(expenses, month, settings, opt("--today") or datetime.date.today().isoformat())
    print(json.dumps(s, ensure_ascii=False, indent=1) if as_json else markdown(s))


if __name__ == "__main__":
    main()
