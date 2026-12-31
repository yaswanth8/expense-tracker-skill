"""Back-test: everyday cases the 1.3.0 release got wrong, plus the commands added in 1.4.0."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(os.environ.get("SKILL_ROOT") or Path(__file__).resolve().parent.parent)
SCRIPTS = ROOT / "expense-tracker" / "scripts"


def run(script, *args, stdin=None, **files):
    """Run a script in a fresh folder holding `files` (name__ext=content); return its text."""
    with tempfile.TemporaryDirectory() as d:
        for name, content in files.items():
            text = content if isinstance(content, str) else json.dumps(content)
            (Path(d) / name.replace("__", ".")).write_text(text)
        r = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], cwd=d, input=stdin,
                           capture_output=True, text=True)
        out = r.stdout + "".join(p.read_text() for p in Path(d).glob("*.ics"))
        return out if r.returncode in (0, 1) and out else out + r.stderr


def data(*args, **kw):
    return json.loads(run(*args, **kw))


def rows(r):
    return [d["data"] for d in r["docs"]]


class Fixes(unittest.TestCase):
    def csv(self, text):
        return data("prepare_expenses.py", "--csv", "s.csv", "--today", "2026-12-20", s__csv=text)

    def test_a_bill_on_autopay_is_spending_but_a_card_payment_is_not(self):
        r = self.csv("Date,Description,Amount\n12/01/2026,COMCAST XFINITY AUTOPAY,-80.00\n"
                     "12/02/2026,CHASE CREDIT CARD AUTOPAY,-500.00\n12/03/2026,Transfer to Savings,-300\n"
                     "12/04/2026,SECURITY DEPOSIT GREENWOOD APTS,-1000\n")
        self.assertEqual(sorted(e["amount"] for e in rows(r)), [80.0, 1000.0])

    def test_a_paycheck_is_not_a_refund(self):
        r = self.csv("Date,Description,Debit,Credit\n12/01/2026,Whole Foods,40.00,\n12/02/2026,ACME INC DIR DEP,,2500\n")
        self.assertEqual([e["amount"] for e in rows(r)], [40.0])

    def test_european_amounts(self):
        r = self.csv("Date;Description;Amount\n01.12.2026;IKEA;-1.234,56\n")
        self.assertEqual(rows(r)[0]["amount"], 1234.56)

    def test_a_third_stays_a_third(self):
        r = data("prepare_expenses.py", "a.json", "--today", "2026-12-02",
                 a__json=[{"date": "2026-12-01", "merchant": "Nobu", "amount": 90, "share": 0.3333}])
        self.assertAlmostEqual(rows(r)[0]["share"] * 90, 30, delta=0.05)


ROWS = [{"id": str(i), "date": d, "merchant": m, "amount": a, "currency": "USD", "category": c} for i, (d, m, a, c) in enumerate([
    ("2026-09-02", "Blue Bottle Coffee", 6, "Dining"), ("2026-10-02", "Blue Bottle Coffee", 6, "Dining"),
    ("2026-11-02", "Blue Bottle Coffee", 7, "Dining"), ("2026-09-05", "City Power", 80, "Utilities"),
    ("2026-10-05", "City Power", 82, "Utilities"), ("2026-11-05", "City Power", 79, "Utilities"),
    ("2026-12-05", "City Power", 240, "Utilities"), ("2026-12-08", "Shell", 41.5, "Transport"),
    ("2026-12-08", "Shell", 41.5, "Transport")])]


class Features(unittest.TestCase):
    def test_find(self):
        out = run("summarize.py", "e.json", "--find", "coffee", "--today", "2026-12-10", e__json=ROWS)
        self.assertIn("19", out)
        self.assertNotIn("Power", out)

    def test_unusual(self):
        out = run("summarize.py", "e.json", "--unusual", "--today", "2026-12-10", e__json=ROWS)
        self.assertIn("City Power", out)
        self.assertIn("Shell", out)
        self.assertNotIn("Blue Bottle", out)


if __name__ == "__main__":
    unittest.main()
