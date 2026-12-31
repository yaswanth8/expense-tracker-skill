#!/usr/bin/env python3
"""Clean new expenses before saving: merchant names, categories, ids, duplicates, privacy.

Usage:
  python3 prepare_expenses.py new.json [--existing existing.json] [--home USD] [--today 2026-11-26]
  python3 prepare_expenses.py --csv statement.csv [--existing existing.json] [--home USD] [--dayfirst]

new.json: one expense object or a list. existing.json: the saved expenses, as a list of
objects (with "id") or as {"<id>": {...}}. A bank CSV's columns are found by name
(Date / Posting Date, Description / Merchant / Payee, Amount or Debit + Credit).

Prints JSON:
  {"docs": [{"id": "...", "data": {...}}],   ready for ArtifactData (expenses/<id>)
   "duplicates": [{"id", "matches", "why"}], likely repeats of saved or new expenses: ask first
   "skipped": [{"row", "why"}],              statement rows that aren't spending
   "warnings": [...]}
"""
import csv
import hashlib
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone

CATEGORIES = ["Groceries", "Dining", "Transport", "Shopping", "Bills", "Housing", "Health", "Entertainment",
              "Subscriptions", "Travel", "Personal care", "Education", "Gifts & giving", "Fees", "Other"]
ALIASES = {"food": "Dining", "restaurants": "Dining", "restaurant": "Dining", "eating out": "Dining", "coffee": "Dining",
           "grocery": "Groceries", "fuel": "Transport", "gas": "Transport", "auto": "Transport", "travel & transport": "Transport",
           "utilities": "Bills", "bills & utilities": "Bills", "bills and utilities": "Bills", "food & drink": "Dining",
           "gas & fuel": "Transport", "health & wellness": "Health", "personal": "Personal care", "home improvement": "Housing", "phone": "Bills", "internet": "Bills", "insurance": "Bills", "rent": "Housing", "home": "Housing",
           "medical": "Health", "pharmacy": "Health", "fitness": "Health", "fun": "Entertainment", "streaming": "Subscriptions",
           "hotel": "Travel", "flights": "Travel", "beauty": "Personal care", "gifts": "Gifts & giving", "charity": "Gifts & giving",
           "donations": "Gifts & giving", "bank fees": "Fees", "misc": "Other", "miscellaneous": "Other", "general": "Other"}

# Merchant names and words -> category, comma-separated phrases matched on word boundaries.
# Checked in order, first hit wins: specific brands before generic words ("uber eats" before "uber").
RULES = [
    ("Subscriptions", "netflix, spotify, hulu, disney+, disney plus, hbo max, max.com, youtube premium, youtube, icloud, apple.com/bill, "
                      "google one, google storage, dropbox, adobe, microsoft 365, office 365, chatgpt, openai, anthropic, claude.ai, "
                      "audible, patreon, prime video, amazon prime, hotstar, jiohotstar"),
    ("Dining", "uber eats, ubereats, doordash, grubhub, postmates, deliveroo, just eat, swiggy, zomato, starbucks, dunkin, chipotle, "
               "mcdonald, mcdonald's, burger king, wendy's, taco bell, subway, domino's, dominos, pizza hut, papa john's, kfc, panera, "
               "chick-fil-a, shake shack, five guys, sweetgreen, blue bottle, peet's, tim hortons, costa coffee, pret, cafe, café, "
               "coffee, restaurant, bistro, grill, diner, bar, pub, kitchen, bakery, biryani, dhaba, sushi, ramen, taqueria, "
               "pizzeria, pizza, eatery, brewing, tea house, boba"),
    ("Groceries", "trader joe's, trader joe, whole foods, wholefds, safeway, kroger, albertsons, aldi, lidl, publix, wegmans, h-e-b, "
                  "sprouts, food lion, giant eagle, stop & shop, vons, ralphs, tesco, sainsbury's, sainsbury, asda, morrisons, "
                  "waitrose, bigbasket, blinkit, zepto, dmart, d-mart, reliance fresh, more supermarket, instacart, grocery, "
                  "groceries, supermarket, market, hypermarket, patel brothers, h mart, 99 ranch, king soopers, fred meyer, meijer, hy-vee"),
    ("Travel", "airlines, airways, airline, delta air, united airlines, american airlines, southwest, jetblue, alaska air, indigo, "
               "air india, vistara, spicejet, british airways, lufthansa, emirates, marriott, hilton, hyatt, ihg, holiday inn, "
               "airbnb, booking.com, expedia, hotels.com, makemytrip, goibibo, hertz, avis, enterprise rent, rent-a-car, hotel, "
               "motel, resort, amtrak, irctc"),
    ("Transport", "uber, lyft, ola, rapido, taxi, cab, shell, chevron, exxon, exxonmobil, mobil, bp, texaco, arco, valero, circle k, "
                  "speedway, sunoco, indian oil, hp petrol, bharat petroleum, fuel, gas station, petrol, parking, parkmobile, "
                  "toll, fastrak, e-zpass, costco gas, sam's club fuel, metro, transit, bart, caltrain, mta, clipper, oyster, tfl, jiffy lube"),
    ("Health", "cvs, walgreens, rite aid, pharmacy, apollo, medplus, 1mg, pharmeasy, netmeds, clinic, hospital, medical, dental, "
               "dentist, optometry, kaiser, labcorp, quest diagnostics, planet fitness, gym, fitness, yoga"),
    ("Bills", "pg&e, pge, comcast, xfinity, verizon, at&t, t-mobile, spectrum, airtel, jio, vodafone, bsnl, tata power, "
              "electric, electricity, water, utility, utilities, gas company, insurance, geico, progressive, state farm, "
              "allstate, lic"),
    ("Housing", "rent, apartments, property management, hoa, home depot, lowe's, lowes, ace hardware, wayfair, mortgage"),
    ("Entertainment", "amc, regal, cinemark, cinema, theatre, theater, ticketmaster, stubhub, eventbrite, steam, playstation, "
                      "xbox, nintendo, bookmyshow, pvr, inox, concert, museum, bowling"),
    ("Personal care", "salon, barber, great clips, supercuts, sephora, ulta, nykaa, spa, laundry, dry clean, dry cleaning"),
    ("Education", "coursera, udemy, edx, udacity, tuition, university, college, school, textbook, chegg, pearson"),
    ("Gifts & giving", "gofundme, donation, charity, red cross, unicef"),
    ("Fees", "late fee, annual fee, overdraft, atm fee, service charge, foreign transaction fee, interest charge, finance charge"),
    ("Shopping", "amazon, amzn, walmart, target, costco, best buy, ikea, macy's, kohl's, nordstrom, tj maxx, marshalls, ross, "
                 "old navy, gap, uniqlo, barnes & noble, home goods, homegoods, h&m, zara, nike, adidas, apple store, ebay, etsy, flipkart, myntra, ajio, croma, shein, temu"),
]

# Paying the card itself and moving your own money. A biller's autopay ("Comcast autopay") is spending.
NOT_SPENDING = re.compile(r"payment\s*[-,]?\s*(thank|received)|thank you.*payment|transfer (to|from)|zelle to self|card\s+(payment|autopay|pmt)|"
                          r"^\W*(online|mobile|automatic|electronic|web|autopay)\s+(payment|pymt|pmt)\b|^\W*autopay\W*$|crcardpmt|refund of payment|"
                          r"\b(chase|citi|citibank|amex|american express|discover|capital one|barclays|barclaycard|synchrony|bank of america|"
                          r"wells fargo|apple card)\b.*\b(autopay|epay|e-payment|payment|pymt|pmt)\b", re.I)
REFUND = re.compile(r"refund|return|reversal|credit adj|merchandise credit|cash\s?back", re.I)
NOISE = re.compile(r"^(sq|tst|sp|pos|dd|ppd|ach|pp|paypal|apl|apple pay|gpay|google)\s*\*\s*|"
                   r"\s+#?\d{3,}.*$|\s+(store|str)\s*#?\d+.*$|\s{2,}.*$|\s+[A-Z]{2}\s*\d{5}$", re.I)
CARD_LIKE = re.compile(r"\b(?:\d[ -]?){13,19}\b")


# Card-statement shorthands -> the name people use.
KNOWN = [(r"^wholefds|^whole foods", "Whole Foods"), (r"^trader joe", "Trader Joe's"), (r"^amzn|^amazon", "Amazon"),
         (r"^uber\s*\*?\s*eats|^ubereats", "Uber Eats"), (r"^uber", "Uber"), (r"^lyft", "Lyft"), (r"^netflix", "Netflix"),
         (r"^spotify", "Spotify"), (r"^apple\.com/bill|^apple\.com", "Apple"), (r"^google\s*\*?\s*youtube", "YouTube"),
         (r"^starbucks", "Starbucks"), (r"^doordash|^dd \*doordash", "DoorDash"), (r"^wal-?mart|^wm supercenter", "Walmart"),
         (r"^target", "Target"), (r"^costco", "Costco"), (r"^cvs", "CVS"), (r"^walgreens", "Walgreens"), (r"^mcdonald", "McDonald's"),
         (r"^shell", "Shell"), (r"^chevron", "Chevron"), (r"^swiggy", "Swiggy"), (r"^zomato", "Zomato"), (r"^flipkart", "Flipkart")]


def clean_merchant(raw):
    s = (raw or "").strip()
    for pat, name in KNOWN:
        if re.search(pat, re.sub(r"^(sq|tst|sp|pos|pp|paypal)\s*\*\s*", "", s, flags=re.I), re.I):
            return name
    s = CARD_LIKE.sub("", s)
    prev = None
    while prev != s:
        prev, s = s, NOISE.sub("", s).strip(" *-.,")
    s = re.sub(r"\s+(autopay|auto pay|online payment|bill ?pay(ment)?|web pmt)$", "", s, flags=re.I)
    s = re.sub(r"\s+(inc|llc|ltd|corp|co)\.?$", "", s, flags=re.I)
    s = re.sub(r"\bamzn\b.*|amazon\.com.*|amazon mktp.*", "Amazon", s, flags=re.I)
    if s.isupper() or s.islower():
        s = " ".join(w if len(w) <= 3 and w.isupper() and not w.isalpha() else w.capitalize() for w in s.split())
        s = re.sub(r"(\w)'S\b", r"\1's", s)
    return s or (raw or "").strip() or "Unknown"


def categorize(merchant, given=None, rules_first=False):
    """The user's or receipt's category when it's a known one; for bank exports (rules_first) our merchant
    rules win, because banks file Uber under Travel and Netflix under Bills."""
    if rules_first:
        cat, _ = categorize(merchant)
        if cat != "Other":
            return cat, None
        return categorize(merchant, given)
    if given:
        g = given.strip()
        for c in CATEGORIES:
            if c.lower() == g.lower():
                return c, None
        if g.lower() in ALIASES:
            return ALIASES[g.lower()], None
    low = f" {merchant.lower()} "
    for cat, words in RULES:
        for phrase in (w.strip() for w in words.split(",")):
            if re.search(rf"(?<![a-z]){re.escape(phrase)}(?![a-z])", low):
                return cat, None
    return "Other", (f"category '{given}' isn't one of the standard ones; used Other" if given else None)


def parse_date(s, dayfirst=False):
    s = (s or "").strip()
    if not s:
        return None
    fmts = ["%Y-%m-%d", "%Y/%m/%d", "%d %b %Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y", "%b %d %Y", "%d-%b-%Y", "%d-%b-%y"]
    fmts += ["%d/%m/%Y", "%d/%m/%y", "%m/%d/%Y", "%m/%d/%y"] if dayfirst else ["%m/%d/%Y", "%m/%d/%y", "%d/%m/%Y", "%d/%m/%y"]
    fmts += ["%d.%m.%Y", "%m-%d-%Y", "%d-%m-%Y"]
    for f in fmts:
        try:
            return datetime.strptime(s, f).date().isoformat()
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        return None


def to_amount(v):
    if isinstance(v, (int, float)):
        return round(float(v), 2)
    if v is None:
        return None
    s = str(v).strip()
    neg = s.startswith("-") or s.startswith("(") or s.endswith("-")
    s = re.sub(r"[^\d.,]", "", s)
    if re.search(r",\d{2}$", s):  # European 1.234,56
        s = s.replace(".", "").replace(",", ".")
    s = s.replace(",", "")
    try:
        a = round(float(s), 2)
    except ValueError:
        return None
    return -a if neg else a


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"['’]", "", s.lower())).strip("-")[:32] or "expense"


def make_id(e):
    cents = int(round(abs(e["amount"]) * 100))
    return f"{e['date']}-{slug(e['merchant'])}-{'r' if e['amount'] < 0 else ''}{cents}"


def similar(a, b):
    a, b = slug(a), slug(b)
    return a == b or a.startswith(b) or b.startswith(a) or (a.split("-")[0] == b.split("-")[0] and len(a.split("-")[0]) >= 4)


def read_csv(path, dayfirst):
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
        sample = f.read(4096)
        f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        rows = list(csv.DictReader(f, dialect=dialect))
    if not rows:
        return [], []
    cols = {c.lower().strip(): c for c in rows[0].keys() if c}

    def pick(*names):
        for n in names:
            for low, orig in cols.items():
                if low == n or low.startswith(n):
                    return orig
        return None

    c_date = pick("transaction date", "trans date", "date", "posting date", "posted date", "value date", "txn date")
    c_desc = pick("description", "merchant", "payee", "name", "details", "narration", "memo", "particulars")
    c_amt = pick("amount", "transaction amount")
    c_debit = pick("debit", "withdrawal", "money out", "paid out")
    c_credit = pick("credit", "deposit", "money in", "paid in")
    c_cat = pick("category")
    out, skipped = [], []
    # Most US card exports show purchases as positive; most bank exports as negative. Detect which.
    amts = [to_amount(r.get(c_amt)) for r in rows] if c_amt else []
    amts = [a for a in amts if a is not None]
    purchases_negative = bool(amts) and sum(a < 0 for a in amts) > len(amts) / 2
    # Bank exports mix pay and refunds in the money-in rows; card exports with positive purchases don't.
    bank = purchases_negative or not c_amt
    for i, r in enumerate(rows, 2):
        desc = (r.get(c_desc) or "").strip() if c_desc else ""
        if c_amt:
            a = to_amount(r.get(c_amt))
            if a is None:
                skipped.append({"row": i, "why": "no amount"})
                continue
            a = -a if purchases_negative else a
        else:
            d, c = to_amount(r.get(c_debit)), to_amount(r.get(c_credit))
            if d:
                a = abs(d)
            elif c:
                a = -abs(c)
            else:
                skipped.append({"row": i, "why": "no amount"})
                continue
        if NOT_SPENDING.search(desc):
            skipped.append({"row": i, "why": f"not spending: {desc[:40]}"})
            continue
        if bank and a < 0 and not REFUND.search(desc) and categorize(clean_merchant(desc))[0] == "Other":
            skipped.append({"row": i, "why": f"money in, not a refund: {desc[:40]}"})
            continue
        out.append({"date": r.get(c_date) if c_date else None, "merchant": desc, "amount": a,
                    "category": r.get(c_cat) if c_cat else None, "source": "csv", "_dayfirst": dayfirst})
    return out, skipped


def load_existing(path):
    if not path:
        return []
    data = json.load(open(path, encoding="utf-8"))
    if isinstance(data, dict):
        data = [dict(v, id=k) for k, v in data.items()] if "docs" not in data else [dict(d.get("data", d), id=d.get("id")) for d in data["docs"]]
    return [d for d in data if isinstance(d, dict)]


def main():
    argv = sys.argv[1:]
    opt = lambda name, default=None: argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default
    dayfirst = "--dayfirst" in argv
    home = (opt("--home") or "").upper() or None
    today = opt("--today") or date.today().isoformat()
    warnings, skipped = [], []
    if "--csv" in argv:
        new, skipped = read_csv(opt("--csv"), dayfirst)
    else:
        pos = [a for i, a in enumerate(argv) if not a.startswith("--") and (i == 0 or argv[i - 1] not in ("--existing", "--home", "--today", "--csv"))]
        if not pos:
            print(__doc__, file=sys.stderr)
            sys.exit(2)
        data = json.load(open(pos[0], encoding="utf-8"))
        new = data if isinstance(data, list) else [data]
    existing = load_existing(opt("--existing"))
    taken = {e.get("id") for e in existing}
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    docs, dups = [], []

    for n, raw in enumerate(new, 1):
        amount = to_amount(raw.get("amount", raw.get("total")))
        if amount is None or amount == 0:
            warnings.append(f"item {n} ({raw.get('merchant') or '?'}): no amount, not saved; ask the user")
            continue
        when = parse_date(str(raw.get("date") or ""), raw.get("_dayfirst", dayfirst))
        if not when:
            when = today
            warnings.append(f"item {n} ({raw.get('merchant') or '?'}): no date, used {today}; tell the user")
        elif when > (date.fromisoformat(today) + timedelta(days=1)).isoformat():
            warnings.append(f"item {n}: date {when} is in the future; check day/month order")
        merchant = clean_merchant(str(raw.get("merchant") or raw.get("description") or ""))
        category, w = categorize(merchant, raw.get("category"), rules_first=raw.get("source") == "csv")
        if w:
            warnings.append(f"item {n}: {w}")
        e = {"date": when, "merchant": merchant, "amount": amount,
             "currency": (raw.get("currency") or home or "USD").upper(), "category": category}
        for k in ("tax", "tip", "home"):
            v = to_amount(raw.get(k))
            if v is not None:
                e[k] = v
        if home and e["currency"] != home and "home" not in e:
            warnings.append(f"item {n}: {e['currency']} expense with no '{home}' amount; add 'home' for accurate totals")
        card = re.sub(r"\D", "", str(raw.get("card") or ""))
        if card:
            e["card"] = card[-4:]
            if len(card) > 4:
                warnings.append(f"item {n}: kept only the card's last 4 digits")
        note = CARD_LIKE.sub("[card]", str(raw.get("note") or "")).strip()
        if note:
            e["note"] = note[:200]
        tags = raw.get("tags")
        if isinstance(tags, str):
            tags = [t for t in re.split(r"[,;]", tags)]
        tags = sorted({re.sub(r"[^a-z0-9]+", "-", str(t).lower()).strip("-") for t in tags or []} - {""})
        if tags:
            e["tags"] = tags
        try:
            share = float(raw["share"]) if raw.get("share") not in (None, "") else None
        except (TypeError, ValueError):
            share = None
            warnings.append(f"item {n}: could not read share {raw['share']}; use your part as 0-1 (0.5 = half)")
        if share is not None:
            if 0 < share < 1:
                e["share"] = round(share, 4)
            elif share != 1:
                warnings.append(f"item {n}: share {share} ignored; use your part as 0-1 (0.5 = half)")
        if raw.get("deductible"):
            e["deductible"] = raw["deductible"] if raw["deductible"] is True else str(raw["deductible"]).strip().lower()
        if raw.get("receipt"):
            e["receipt"] = CARD_LIKE.sub("[card]", str(raw["receipt"])).strip()[:200]
        if raw.get("returnBy"):
            by = parse_date(str(raw["returnBy"]))
            if by:
                e["returnBy"] = by
            else:
                warnings.append(f"item {n}: could not read returnBy {raw['returnBy']}; use YYYY-MM-DD")
        owed = []
        for o in raw.get("owed") if isinstance(raw.get("owed"), list) else []:
            v = to_amount(o.get("amount")) if isinstance(o, dict) else None
            if v and o.get("who"):
                owed.append({"who": str(o["who"]).strip()[:60], "amount": v, "paid": bool(o.get("paid"))})
            else:
                warnings.append(f"item {n}: an owed entry needs who and amount")
        if owed:
            e["owed"] = owed
        e["source"] = raw.get("source") or "text"
        e["created"] = now

        base = make_id(e)
        eid, k = base, 2
        while eid in taken:
            eid, k = f"{base}-{k}", k + 1
        # Likely duplicate: same amount, within 2 days, similar merchant, in saved or earlier new items.
        d0 = date.fromisoformat(e["date"])
        for other in existing + [dict(x["data"], id=x["id"]) for x in docs]:
            try:
                close = abs((date.fromisoformat(other.get("date", "")) - d0).days) <= 2
            except ValueError:
                continue
            if close and to_amount(other.get("amount")) == amount and similar(other.get("merchant", ""), merchant):
                dups.append({"id": eid, "matches": other.get("id"), "why": f"{merchant} {amount} on {e['date']} looks like {other.get('merchant')} {other.get('amount')} on {other.get('date')}"})
                break
        taken.add(eid)
        docs.append({"id": eid, "data": e})

    print(json.dumps({"docs": docs, "duplicates": dups, "skipped": skipped, "warnings": warnings}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
