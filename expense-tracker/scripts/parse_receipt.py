#!/usr/bin/env python3
"""Pull merchant, date, total, tax, tip, currency and card last-4 out of receipt text.

Usage:
  python3 parse_receipt.py receipt.txt          # or '-' to read stdin
  python3 parse_receipt.py receipt.txt --dayfirst   # dates like 03/04/2026 mean 3 April

Input is plain text: pasted from a chat, an order email, or OCR. Prints one JSON object:
  {"merchant", "date", "amount", "subtotal", "tax", "tip", "currency", "card",
   "confidence": "high|medium|low", "notes": [...]}
Any field it can't find is null. It's a heuristic: the caller should check it against
the receipt. Full card numbers are never printed, only the last 4 digits.
"""
import json
import re
import sys
from datetime import date

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
SYMBOLS = {"$": "USD", "₹": "INR", "£": "GBP", "€": "EUR", "¥": "JPY", "C$": "CAD", "A$": "AUD", "Rs": "INR", "Rs.": "INR"}
CODES = {"USD", "INR", "GBP", "EUR", "CAD", "AUD", "JPY", "SGD", "AED", "CHF", "MXN"}
MONEY = r"[-−]?\(?\s*(?:[A-Z]{3}\s*|[$₹£€¥]\s*)?[-−]?\d{1,3}(?:\.\d{3})+,\d{2}\)?|[-−]?\(?\s*(?:[A-Z]{3}\s*|C\$|A\$|Rs\.?\s*|[$₹£€¥]\s*)?[-−]?\d{1,3}(?:[,\s]\d{3})*(?:[.,]\d{2})\)?|[-−]?\(?\s*(?:[A-Z]{3}\s*|[$₹£€¥]\s*)?[-−]?\d+(?:[.,]\d{2})\)?"

# Words that mark the final amount, strongest first. "subtotal" and "total savings" are excluded below.
TOTAL_KEYS = ["grand total", "amount paid", "total paid", "total charged", "order total", "amount charged",
              "balance paid", "net amount", "total amount", "total due", "amount due", "total", "balance due", "paid"]
# Lines that mention "total" but aren't the amount paid.
NOT_TOTAL = re.compile(r"sub\s*-?\s*total|savings|you saved|discount|items?\s+sold|total\s+(items|qty|quantity|tax|tip|before|excl)|tax\s+total|change\b|cash\s+tendered|points|tip\s+suggest|\d+\s*%", re.I)
NOT_MERCHANT = re.compile(r"receipt|confirmation|your order|invoice|order\s*#|welcome|thank|tel|phone|www\.|http|@|store\s*#|^\d|date|time|cashier|server|table|guest|transaction|terminal|merchant id|tax invoice|gstin", re.I)


def money(s):
    """'$1,234.56' -> 1234.56; '(12.00)' or '-12.00' -> -12.0; European '12,50' -> 12.5."""
    neg = "(" in s or "-" in s or "−" in s
    digits = re.sub(r"[^\d.,]", "", re.sub(r"^[^\d]*", "", s))
    if re.search(r",\d{2}$", digits) and "." not in digits[-3:]:
        digits = digits.replace(".", "").replace(",", ".")
    else:
        digits = digits.replace(",", "")
    try:
        v = round(float(digits), 2)
    except ValueError:
        return None
    return -v if neg else v


def amounts_in(line):
    return [m for m in (money(x) for x in re.findall(MONEY, line)) if m is not None]


def find_currency(text):
    for code in CODES:
        if re.search(rf"\b{code}\b", text):
            return code
    for sym in sorted(SYMBOLS, key=len, reverse=True):
        if sym in text and (sym not in ("Rs", "Rs.") or re.search(r"\bRs\.?\s*\d", text)):
            return SYMBOLS[sym]
    if re.search(r"\bGST(IN)?\b|\bCGST\b|\bSGST\b", text):
        return "INR"
    if re.search(r"\bVAT\b", text):
        return None  # UK or EU: let the caller decide
    return None


def find_date(text, dayfirst):
    cands = []
    for m in re.finditer(r"\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b", text):
        cands.append((int(m[1]), int(m[2]), int(m[3])))
    for m in re.finditer(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})\b", text):
        a, b, y = int(m[1]), int(m[2]), int(m[3])
        y = y + 2000 if y < 100 else y
        d, mo = (a, b) if (dayfirst or a > 12) else (b, a)
        cands.append((y, mo, d))
    for m in re.finditer(r"\b(\d{1,2})\s+([A-Za-z]{3})[a-z]*\.?,?\s+(\d{4})\b", text):
        if m[2].lower() in MONTHS:
            cands.append((int(m[3]), MONTHS[m[2].lower()], int(m[1])))
    for m in re.finditer(r"\b([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})\b", text):
        if m[1].lower() in MONTHS:
            cands.append((int(m[3]), MONTHS[m[1].lower()], int(m[2])))
    for y, mo, d in cands:
        try:
            dt = date(y, mo, d)
        except ValueError:
            continue
        if 2000 <= y <= date.today().year + 1:
            return dt.isoformat()
    return None


def find_merchant(lines):
    for line in lines[:8]:
        s = line.strip(" *-=#|")
        if len(s) < 2 or NOT_MERCHANT.search(s) or amounts_in(s) and re.search(r"\d+\.\d{2}", s):
            continue
        if sum(c.isalpha() for c in s) < 2:
            continue
        s = re.sub(r"\s*(#|no\.?|store)\s*\d+.*$", "", s, flags=re.I).strip()
        if s.isupper() and len(s) > 3:
            s = re.sub(r"(\w)'S\b", r"\1's", s.title())
        return s
    return None


def keyed_amount(lines, keys, skip=None):
    """The amount on the first line holding the strongest key (or on the line after it)."""
    for key in keys:
        for i, line in enumerate(lines):
            low = line.lower()
            if key not in low or (skip and skip.search(low)):
                continue
            vals = amounts_in(line)
            if not vals and i + 1 < len(lines):  # label and amount on separate lines
                vals = amounts_in(lines[i + 1])
            if vals:
                return vals[-1], key
    return None, None


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dayfirst = "--dayfirst" in sys.argv
    if not args:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    text = sys.stdin.read() if args[0] == "-" else open(args[0], encoding="utf-8", errors="replace").read()
    lines = [l for l in text.splitlines() if l.strip()]
    notes = []

    currency = find_currency(text)
    if currency == "INR" or re.search(r"\b(GBP|EUR)\b|£|€", text):
        dayfirst = True
    total, key = keyed_amount(lines, TOTAL_KEYS, NOT_TOTAL)
    subtotal, _ = keyed_amount(lines, ["subtotal", "sub total", "sub-total"])
    tax_lines = [l for l in lines if re.search(r"\b(tax|vat|gst|cgst|sgst|igst|hst|pst)\b", l, re.I) and not re.search(r"before tax|excl|gstin|tax invoice|incl", l, re.I)]
    tax = round(sum(v for l in tax_lines for v in amounts_in(l)[-1:]), 2) if tax_lines else None
    tip, _ = keyed_amount(lines, ["tip", "gratuity"], re.compile(r"suggest|%|tip guide", re.I))

    if total is None:
        everything = [v for l in lines for v in amounts_in(l)]
        if everything:
            total = max(everything)
            notes.append("no 'total' line found; used the largest amount")
    if total is not None and subtotal is not None and total < subtotal and not tip:
        notes.append("total is below subtotal: check for a discount or a misread")

    card = None
    m = re.search(r"(?:x{2,}|\*{2,}|•{2,}|ending(?: in)?|last 4[:\s]*)\s*(\d{4})\b", text, re.I)
    if m:
        card = m[1]

    when = find_date(text, dayfirst)
    merchant = find_merchant(lines)
    if when is None:
        notes.append("no date found")
    if merchant is None:
        notes.append("no merchant name found")
    if re.search(r"pre-?auth|authorization only|hold\b", text, re.I):
        notes.append("looks like a pre-authorization or hold, not a final charge")

    found = sum(x is not None for x in (total, when, merchant))
    confidence = "high" if found == 3 and key and key != "paid" and not notes else ("medium" if total is not None and found >= 2 else "low")
    print(json.dumps({"merchant": merchant, "date": when, "amount": total, "subtotal": subtotal, "tax": tax, "tip": tip,
                      "currency": currency, "card": card, "confidence": confidence, "notes": notes}, ensure_ascii=False))


if __name__ == "__main__":
    main()
