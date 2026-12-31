#!/usr/bin/env python3
"""Monthly spending summary: totals by category and merchant, change from last month, budgets.

Usage:
  python3 summarize.py expenses.json [--month 2026-11] [--settings settings.json] [--today 2026-11-18] [--json]
  python3 summarize.py expenses.json --year 2026 [--json]       # year in review, month by month
  python3 summarize.py expenses.json --tag trip-goa [--json]    # everything with that tag, any month
  python3 summarize.py expenses.json --recurring [--json]       # charges that repeat monthly
  python3 summarize.py expenses.json --csv out.csv [--month 2026-11] [--tag X]
  python3 summarize.py expenses.json --tax 2026 [--csv tax-2026.csv]  # deductible expenses by type, receipts missing
  python3 summarize.py expenses.json --goals --settings settings.json  # savings goals: progress, monthly need, room
  python3 summarize.py expenses.json --cards --settings settings.json  # best card per category, rewards missed
  python3 summarize.py expenses.json --safe --settings settings.json   # what is safe to spend per day until month-end
  python3 summarize.py expenses.json --back [--days 14]                # money to get back: return windows, who owes you
  python3 summarize.py expenses.json --find "coffee" [--from 2026-01-01] [--to 2026-06-30]  # matches, total, average, last time
  python3 summarize.py expenses.json --unusual [--days 45]             # charges worth a second look

expenses.json: a list of expense objects, {"<id>": {...}}, or prepare_expenses.py output.
settings.json: {"currency": "USD", "monthlyBudget": 2000, "budgets": {"Groceries": 450},
  "monthlyIncome": 6000,
  "goals": [{"name": "Emergency fund", "target": 10000, "saved": 2500, "by": "2027-06",
             "contributions": [{"date": "2026-11-30", "amount": 400}]}],
  "cards": [{"name": "Amex Gold", "last4": "1004", "unit": "x", "pointValue": 1.0,
             "rates": {"Dining": 4, "Groceries": 4, "*": 1}, "caps": {"Groceries": 25000}}]}
An expense can carry "deductible": "charity" | "medical" | "business" | "education" | "home-office" | "other"
and "receipt": where the receipt is kept (file name or link).
"returnBy": "2026-12-20" is the last day to return it (remove it once returned or kept), and
"owed": [{"who": "Ana", "amount": 30, "paid": false}] is what others still have to pay the user back.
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


# ---------- tax, goals, cards ----------

ACK_LIMIT = 250  # US: a single gift of $250+ needs a written acknowledgment from the charity


def tax_report(expenses, year):
    rows = [e for e in expenses if e["date"].startswith(str(year)) and e.get("deductible")]
    kinds = defaultdict(lambda: {"total": 0.0, "count": 0})
    missing, ack = [], []
    for e in rows:
        k = e["deductible"] if isinstance(e["deductible"], str) else "other"
        kinds[k]["total"] += value(e)
        kinds[k]["count"] += 1
        brief = {"id": e.get("id"), "date": e["date"], "merchant": e.get("merchant"), "amount": round(value(e), 2), "type": k}
        if not e.get("receipt"):
            missing.append(brief)
        if k == "charity" and value(e) >= ACK_LIMIT:
            ack.append(brief)
    total = round(sum(v["total"] for v in kinds.values()), 2)
    return {"year": str(year), "total": total, "count": len(rows),
            "types": [{"type": k, "total": round(v["total"], 2), "count": v["count"]}
                      for k, v in sorted(kinds.items(), key=lambda kv: -kv[1]["total"])],
            "missingReceipt": missing, "needsAcknowledgment": ack}


def tax_markdown(t, cur):
    if not t["count"]:
        return f"No expenses marked deductible in {t['year']}."
    out = [f"{t['year']} deductible expenses: {money(t['total'], cur)} across {t['count']}.", "",
           "| Type | Total | Count |", "|---|---:|---:|"]
    out += [f"| {x['type']} | {money(x['total'], cur)} | {x['count']} |" for x in t["types"]]
    if t["missingReceipt"]:
        out += ["", f"No receipt saved for {len(t['missingReceipt'])}: " + ", ".join(
            f"{m['merchant']} {money(m['amount'], cur)} ({m['date']})" for m in t["missingReceipt"][:8])
            + (" and more." if len(t["missingReceipt"]) > 8 else ".")]
    if t["needsAcknowledgment"]:
        out += ["", "Gifts of $250 or more need a written acknowledgment from the charity: " + ", ".join(
            f"{m['merchant']} {money(m['amount'], cur)}" for m in t["needsAcknowledgment"]) + "."]
    out += ["", "A record for your tax preparer, not tax advice."]
    return "\n".join(out)


def months_between(a, b):
    """Whole months from month a (YYYY-MM) to month b."""
    return (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7])


def goals_report(expenses, settings, today):
    this = today[:7]
    full = [m for m in sorted({e["date"][:7] for e in expenses}) if m < this][-3:]
    spend = round(sum(value(e) for e in expenses if e["date"][:7] in full) / len(full), 2) if full else None
    income = settings.get("monthlyIncome")
    room = round(float(income) - spend, 2) if income and spend is not None else None
    out, need_total = [], 0.0
    for g in settings.get("goals") or []:
        try:
            target = float(g.get("target"))
        except (TypeError, ValueError):
            continue
        contrib = g.get("contributions") or []
        saved = float(g.get("saved") or 0) + sum(float(c.get("amount") or 0) for c in contrib)
        r = {"name": g.get("name"), "target": target, "saved": round(saved, 2), "left": round(max(target - saved, 0), 2),
             "pct": min(100, round(saved / target * 100)) if target else 0, "by": g.get("by")}
        recent = [c for c in contrib if str(c.get("date", ""))[:7] in full + [this]]
        r["pace"] = round(sum(float(c.get("amount") or 0) for c in recent) / max(len(full), 1), 2) if contrib else None
        if saved >= target:
            r["status"] = "reached"
        elif g.get("by"):
            n = months_between(this, str(g["by"])[:7])
            if n <= 0:
                r["status"] = "past due"
            else:
                r["perMonth"] = round((target - saved) / n, 2)
                r["monthsLeft"] = n
                need_total += r["perMonth"]
                r["status"] = "on track" if r["pace"] is not None and r["pace"] >= r["perMonth"] else ("behind" if r["pace"] is not None else "no saves logged")
        else:
            r["status"] = "no date"
        out.append(r)
    return {"goals": out, "needPerMonth": round(need_total, 2), "avgSpend": spend, "income": income, "room": room}


def goals_markdown(g, cur):
    if not g["goals"]:
        return "No savings goals yet. Give a name, target and (optional) date, like \"$10,000 emergency fund by June 2027\"."
    out = ["| Goal | Saved | Target | Progress | Needs |", "|---|---:|---:|---:|---|"]
    for r in g["goals"]:
        need = f"{money(r['perMonth'], cur)}/month to {r['by']}" if r.get("perMonth") else r["status"]
        out.append(f"| {r['name']} | {money(r['saved'], cur)} | {money(r['target'], cur)} | {r['pct']}% | {need} ({r['status']}) |" if r.get("perMonth") else
                   f"| {r['name']} | {money(r['saved'], cur)} | {money(r['target'], cur)} | {r['pct']}% | {need} |")
    if g["room"] is not None:
        line = f"Income {money(float(g['income']), cur)} minus average spending {money(g['avgSpend'], cur)} leaves {money(g['room'], cur)} a month"
        line += f"; your dated goals need {money(g['needPerMonth'], cur)}." if g["needPerMonth"] else "."
        if g["needPerMonth"] > g["room"]:
            line += f" That is {money(g['needPerMonth'] - g['room'], cur)} short: push a date out or trim spending."
        out += ["", line]
    elif g["needPerMonth"]:
        out += ["", f"Dated goals need {money(g['needPerMonth'], cur)} a month in total."]
    return "\n".join(out)


def card_rate(card, category):
    """Effective reward as a fraction of spend: % cash back, or points x pointValue cents."""
    rates = card.get("rates") or {}
    r = rates.get(category, rates.get("*", 0))
    try:
        r = float(r)
    except (TypeError, ValueError):
        return 0.0
    if str(card.get("unit", "%")).lower() in ("x", "points", "miles"):
        return r * float(card.get("pointValue") or 1.0) / 100
    return r / 100


def cards_report(expenses, settings, today, months=12):
    cards = [c for c in settings.get("cards") or [] if c.get("name")]
    since = today[:7]
    for _ in range(months):
        since = prev_month(since)
    rows = [e for e in expenses if e["date"][:7] > since and value(e) > 0]
    by_cat = defaultdict(float)
    for e in rows:
        by_cat[e.get("category") or "Other"] += value(e)
    by_last4 = {str(c.get("last4")): c for c in cards if c.get("last4")}
    best, missed = [], 0.0
    for cat, spend in sorted(by_cat.items(), key=lambda kv: -kv[1]):
        if not cards:
            break
        top = max(cards, key=lambda c: card_rate(c, cat))
        rate = card_rate(top, cat)
        cap = (top.get("caps") or {}).get(cat)
        earned = min(spend, float(cap)) * rate + max(spend - float(cap), 0) * card_rate(top, "*") if cap else spend * rate
        best.append({"category": cat, "card": top["name"], "rate": round(rate * 100, 2), "spend": round(spend, 2),
                     "rewards": round(earned, 2), "cap": cap})
    for e in rows:
        used = by_last4.get(str(e.get("card")))
        if used:
            cat = e.get("category") or "Other"
            gap = max(card_rate(c, cat) for c in cards) - card_rate(used, cat)
            missed += value(e) * gap
    return {"since": since, "months": months, "best": best, "missed": round(missed, 2),
            "tracked": sum(1 for e in rows if str(e.get("card")) in by_last4), "count": len(rows)}


def cards_markdown(c, cur):
    if not c["best"]:
        return "No cards saved yet. List each card with its reward rates (for example \"Amex Gold: 4x dining and groceries, 1x else\")."
    out = ["| Category | Use | Reward | Spend (12 mo) | Rewards |", "|---|---|---:|---:|---:|"]
    out += [f"| {b['category']} | {b['card']} | {b['rate']:g}% | {money(b['spend'], cur)} | {money(b['rewards'], cur)} |" for b in c["best"]]
    if c["tracked"]:
        out.append("")
        out.append(f"Using the best card every time would have earned {money(c['missed'], cur)} more on the {c['tracked']} expenses with a known card."
                   if c["missed"] >= 1 else "You already use the best card on the expenses with a known card.")
    out += ["", "Rates are the ones you saved; check caps, annual fees and rotating categories with the card issuer."]
    return "\n".join(out)


# ---------- safe to spend, money back ----------

def safe_report(expenses, settings, today):
    """Budget left after this month's spending and the monthly charges that have not landed yet, per day."""
    month = today[:7]
    this = [e for e in expenses if e["date"][:7] == month and e["date"] <= today]
    spent = round(sum(value(e) for e in this), 2)
    days_left = days_in(month) - int(today[8:10]) + 1
    seen = {e.get("merchant") for e in this}
    before = [e for e in expenses if e["date"][:7] < month]
    # A charge that stopped (nothing last month) is not expected again.
    due = [r for r in recurring(before) if r["merchant"] not in seen and prev_month(month) in r["months"]]
    upcoming = round(sum(r["monthly"] for r in due), 2)
    budget = settings.get("monthlyBudget")
    left = round(float(budget) - spent - upcoming, 2) if budget else None
    by_cat = defaultdict(float)
    for e in this:
        by_cat[e.get("category") or "Other"] += value(e)
    cats = [{"category": c, "left": round(b - by_cat.get(c, 0), 2), "perDay": round(max(b - by_cat.get(c, 0), 0) / days_left, 2)}
            for c, b in (settings.get("budgets") or {}).items() if b]
    return {"today": today, "daysLeft": days_left, "spent": spent, "budget": budget,
            "expected": [{"merchant": r["merchant"], "amount": r["monthly"]} for r in due], "expectedTotal": upcoming,
            "left": left, "perDay": round(max(left, 0) / days_left, 2) if left is not None else None,
            "categories": sorted(cats, key=lambda c: c["left"])}


def safe_markdown(s, cur):
    n = f"{s['daysLeft']} day{'s' if s['daysLeft'] != 1 else ''}"
    out = []
    if s["left"] is None:
        out.append("No monthly budget is set, so there is no safe-to-spend figure. Give me a monthly amount to work with.")
    elif s["left"] <= 0:
        out.append(f"Nothing left to spend: {money(-s['left'], cur)} over your {money(s['budget'], cur)} budget once expected charges land, with {n} to go.")
    else:
        out.append(f"Safe to spend: {money(s['perDay'], cur)} a day for the next {n} ({money(s['left'], cur)} left of {money(s['budget'], cur)}).")
    if s["expected"]:
        out.append("Already set aside for charges that usually land this month: " + ", ".join(f"{x['merchant']} {money(x['amount'], cur)}" for x in s["expected"]) + ".")
    if s["categories"]:
        out += ["", "| Category | Left | Per day |", "|---|---:|---:|"]
        out += [f"| {c['category']} | {money(c['left'], cur)} | {money(c['perDay'], cur)} |" for c in s["categories"]]
    return "\n".join(out)


def back_report(expenses, today, days=14):
    from datetime import date
    returns, people = [], defaultdict(lambda: {"total": 0.0, "items": []})
    for e in expenses:
        cur = (e.get("currency") or "").upper()
        try:
            left = (date.fromisoformat(str(e.get("returnBy"))[:10]) - date.fromisoformat(today)).days
        except ValueError:
            left = None
        if left is not None and 0 <= left <= days:
            returns.append({"id": e.get("id"), "merchant": e.get("merchant"), "amount": e.get("amount"), "currency": cur,
                            "returnBy": e["returnBy"], "daysLeft": left})
        for o in e.get("owed") or []:
            if not o.get("paid"):
                p = people[(o.get("who") or "Someone", cur)]
                p["total"] += float(o.get("amount") or 0)
                p["items"].append({"id": e.get("id"), "for": e.get("merchant"), "date": e["date"], "amount": o.get("amount")})
    return {"returns": sorted(returns, key=lambda r: r["returnBy"]),
            "owed": sorted(({"who": w, "currency": c, "total": round(p["total"], 2), "items": sorted(p["items"], key=lambda i: i["date"])}
                            for (w, c), p in people.items()), key=lambda p: -p["total"])}


def back_markdown(b, cur):
    if not b["returns"] and not b["owed"]:
        return "Nothing to get back: no return window is closing soon and nobody owes you."
    out = []
    if b["returns"]:
        out.append("**Return by**")
        out += [f"- {r['merchant']} {money(float(r['amount']), r['currency'] or cur)}: {r['returnBy']} "
                f"({'today' if r['daysLeft'] == 0 else str(r['daysLeft']) + ' days left' if r['daysLeft'] > 1 else '1 day left'})" for r in b["returns"]]
    if b["owed"]:
        out += ([""] if out else []) + ["**Owed to you**"]
        out += [f"- {p['who']}: {money(p['total'], p['currency'] or cur)} (" + ", ".join(f"{i['for']} {i['date']}" for i in p["items"]) + ")" for p in b["owed"]]
    return "\n".join(out)


# ---------- search, second look ----------

def find_report(expenses, words, start=None, end=None):
    """Every expense with all the words in its merchant, category, note or tags."""
    want = words.lower().split()
    text = lambda e: " ".join([str(e.get(k) or "") for k in ("merchant", "category", "note")] + [str(t) for t in e.get("tags") or []]).lower()
    rows = sorted((e for e in expenses if all(w in text(e) for w in want) and (not start or e["date"] >= start) and (not end or e["date"] <= end)),
                  key=lambda e: e["date"], reverse=True)
    spent = [e for e in rows if value(e) > 0]
    total = round(sum(value(e) for e in rows), 2)
    months = months_between(rows[-1]["date"][:7], rows[0]["date"][:7]) + 1 if rows else 0
    return {"find": words, "count": len(rows), "total": total, "average": round(sum(value(e) for e in spent) / len(spent), 2) if spent else 0,
            "perMonth": round(total / months, 2) if months else 0, "from": rows[-1]["date"] if rows else None, "last": rows[0]["date"] if rows else None,
            "rows": [{"id": e.get("id"), "date": e["date"], "merchant": e.get("merchant"), "amount": round(value(e), 2), "category": e.get("category")} for e in rows]}


def find_markdown(f, cur):
    if not f["count"]:
        return f"Nothing logged matches \"{f['find']}\"."
    out = [f"{f['find']}: {money(f['total'], cur)} across {f['count']} expense{'s' if f['count'] != 1 else ''}"
           + (f" since {f['from']}, about {money(f['perMonth'], cur)} a month and {money(f['average'], cur)} each" if f["count"] > 1 else "") + f". Last: {f['last']}.", ""]
    out += [f"- {r['date']} {r['merchant']} {money(r['amount'], cur)}" for r in f["rows"][:10]]
    if f["count"] > 10:
        out.append(f"- and {f['count'] - 10} earlier")
    return "\n".join(out)


def unusual_report(expenses, today, days=45):
    """Recent charges to double-check: charged twice, far above that merchant's usual, or a fee."""
    from datetime import date, timedelta
    since = (date.fromisoformat(today) - timedelta(days=days)).isoformat()
    rows = sorted((e for e in expenses if value(e) > 0 and e["date"] <= today), key=lambda e: e["date"])
    by_m, out = defaultdict(list), []
    for e in rows:
        name, v = e.get("merchant") or "Unknown", value(e)
        past = by_m[name]
        why = None
        if e.get("category") == "Fees":
            why = "a fee; many are refunded if you ask"
        elif any(p["date"] == e["date"] and abs(value(p) - v) < 0.005 for p in past):
            why = "same amount twice on one day; charged twice?"
        elif len(past) >= 3:
            vals = sorted(value(p) for p in past)
            usual = vals[len(vals) // 2]
            if v >= 2 * usual and v - usual >= 20:
                why = f"usually about {usual:,.2f} here"
        if why and e["date"] >= since:
            out.append({"id": e.get("id"), "date": e["date"], "merchant": name, "amount": round(v, 2), "why": why})
        past.append(e)
    return {"since": since, "rows": sorted(out, key=lambda r: r["date"], reverse=True)}


def unusual_markdown(u, cur):
    if not u["rows"]:
        return f"Nothing odd since {u['since']}: no double charges, fees or amounts far above usual."
    return "\n".join([f"Worth a second look since {u['since']}:"] + [f"- {r['date']} {r['merchant']} {money(r['amount'], cur)}: {r['why']}" for r in u["rows"]])


def write_csv(expenses, path, month=None, tag=None, tax_year=None):
    rows = sorted((e for e in expenses if (not month or e["date"].startswith(month)) and (not tag or tag in (e.get("tags") or []))
                   and (not tax_year or (e["date"].startswith(tax_year) and e.get("deductible")))),
                  key=lambda e: (e["date"], e.get("merchant", "")))
    cols = ["date", "merchant", "amount", "currency", "home", "share", "category", "tags", "tax", "tip", "card", "deductible", "receipt", "note", "id"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for e in rows:
            w.writerow({k: (";".join(e[k]) if k == "tags" and isinstance(e.get(k), list) else e.get(k, "")) for k in cols})
    return len(rows)


def main():
    argv = sys.argv[1:]
    opt = lambda n: argv[argv.index(n) + 1] if n in argv and argv.index(n) + 1 < len(argv) else None
    pos = [a for i, a in enumerate(argv) if not a.startswith("--") and (i == 0 or argv[i - 1] not in ("--month", "--settings", "--csv", "--today", "--year", "--tag", "--tax", "--days", "--find", "--from", "--to"))]
    if not pos:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    expenses = load(pos[0])
    month = opt("--month")
    if opt("--csv"):
        n = write_csv(expenses, opt("--csv"), month, opt("--tag"), opt("--tax"))
        print(f"Wrote {n} expenses to {opt('--csv')}")
        return
    settings = json.load(open(opt("--settings"), encoding="utf-8")) if opt("--settings") else {}
    cur = (settings.get("currency") or (expenses[0].get("currency") if expenses else None) or "USD").upper()
    as_json = "--json" in argv
    import datetime
    today = opt("--today") or datetime.date.today().isoformat()
    if opt("--tax"):
        r = tax_report(expenses, opt("--tax"))
        print(json.dumps(r, ensure_ascii=False, indent=1) if as_json else tax_markdown(r, cur))
        return
    if "--back" in argv:
        r = back_report(expenses, today, int(opt("--days") or 14))
        print(json.dumps(r, ensure_ascii=False, indent=1) if as_json else back_markdown(r, cur))
        return
    if opt("--find"):
        r = find_report(expenses, opt("--find"), opt("--from"), opt("--to"))
        print(json.dumps(r, ensure_ascii=False, indent=1) if as_json else find_markdown(r, cur))
        return
    if "--unusual" in argv:
        r = unusual_report(expenses, today, int(opt("--days") or 45))
        print(json.dumps(r, ensure_ascii=False, indent=1) if as_json else unusual_markdown(r, cur))
        return
    for flag, fn, md in (("--safe", safe_report, safe_markdown), ("--goals", goals_report, goals_markdown), ("--cards", cards_report, cards_markdown)):
        if flag in argv:
            r = fn(expenses, settings, today)
            print(json.dumps(r, ensure_ascii=False, indent=1) if as_json else md(r, cur))
            return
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
    s = summarize(expenses, month, settings, today)
    print(json.dumps(s, ensure_ascii=False, indent=1) if as_json else markdown(s))


if __name__ == "__main__":
    main()
