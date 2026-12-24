"""Run with: python3 -m unittest discover tests"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, "expense-tracker", "scripts")
F = os.path.join(ROOT, "evals", "files")


def run(script, *args, stdin=None):
    r = subprocess.run([sys.executable, os.path.join(S, script), *args], input=stdin, capture_output=True, text=True, check=True)
    return r.stdout


class ParseReceipt(unittest.TestCase):
    def test_trader_joes(self):
        r = json.loads(run("parse_receipt.py", os.path.join(F, "trader-joes-receipt.txt")))
        self.assertEqual((r["merchant"], r["date"], r["amount"], r["tax"], r["card"]), ("Trader Joe's", "2026-11-25", 48.17, 1.92, "4821"))

    def test_tip_and_suggested_tip(self):
        text = "Chipotle\nNov 24, 2026\nSubtotal $13.20\nTax $1.16\nTip $2.00\nSuggested tip 18% $2.38\nTotal $16.36\nVisa ending in 9912\n"
        r = json.loads(run("parse_receipt.py", "-", stdin=text))
        self.assertEqual((r["amount"], r["tip"], r["currency"], r["card"]), (16.36, 2.0, "USD", "9912"))

    def test_india_gst_dayfirst(self):
        text = "MORE SUPERMARKET\nGSTIN: 29ABCDE1234F1Z5\nDate: 03/11/2026\nAtta Rs. 245.00\nCGST 2.5% 7.50\nSGST 2.5% 7.50\nNet Amount Rs. 316.00\n"
        r = json.loads(run("parse_receipt.py", "-", stdin=text))
        self.assertEqual((r["amount"], r["currency"], r["date"], r["tax"]), (316.0, "INR", "2026-11-03", 15.0))


class Prepare(unittest.TestCase):
    def test_csv_import(self):
        out = json.loads(run("prepare_expenses.py", "--csv", os.path.join(F, "card-statement.csv"), "--home", "USD"))
        got = {d["data"]["merchant"]: (d["data"]["amount"], d["data"]["category"]) for d in out["docs"] if d["data"]["amount"] > 0}
        self.assertEqual(got["Uber"], (23.4, "Transport"))
        self.assertEqual(got["Whole Foods"], (82.11, "Groceries"))
        self.assertEqual(got["Netflix"], (15.49, "Subscriptions"))
        self.assertEqual(len(out["skipped"]), 1)
        self.assertEqual(round(sum(d["data"]["amount"] for d in out["docs"]), 2), 191.99)

    def test_duplicates_card_and_missing(self):
        with tempfile.TemporaryDirectory() as t:
            new = os.path.join(t, "new.json")
            old = os.path.join(t, "old.json")
            json.dump([{"date": "2026-11-25", "merchant": "TRADER JOE'S #552", "amount": 48.17, "card": "4111 1111 1111 4821"},
                       {"merchant": "Uber", "amount": None}], open(new, "w"))
            json.dump([{"id": "x", "date": "2026-11-24", "merchant": "Trader Joe's", "amount": 48.17}], open(old, "w"))
            out = json.loads(run("prepare_expenses.py", new, "--existing", old, "--home", "USD", "--today", "2026-11-26"))
        self.assertEqual(len(out["docs"]), 1)
        d = out["docs"][0]
        self.assertEqual((d["id"], d["data"]["card"], d["data"]["category"]), ("2026-11-25-trader-joes-4817", "4821", "Groceries"))
        self.assertEqual(out["duplicates"][0]["matches"], "x")
        self.assertTrue(any("no amount" in w for w in out["warnings"]))
        self.assertNotIn("4111", json.dumps(out))


class Summarize(unittest.TestCase):
    def test_month(self):
        s = json.loads(run("summarize.py", os.path.join(F, "expenses.json"), "--settings", os.path.join(F, "settings.json"), "--json"))
        self.assertEqual((s["month"], s["total"], s["last_total"], s["change_pct"]), ("2026-11", 654.05, 410.0, 60))
        g = next(c for c in s["categories"] if c["category"] == "Groceries")
        self.assertEqual(g["used_pct"], 96)

    def test_markdown_and_csv(self):
        md = run("summarize.py", os.path.join(F, "expenses.json"), "--settings", os.path.join(F, "settings.json"))
        self.assertIn("$145.95 left of your $800.00 monthly budget", md)
        with tempfile.TemporaryDirectory() as t:
            run("summarize.py", os.path.join(F, "expenses.json"), "--csv", os.path.join(t, "x.csv"))
            self.assertEqual(len(open(os.path.join(t, "x.csv")).read().splitlines()), 14)


def write(t, name, data):
    p = os.path.join(t, name)
    json.dump(data, open(p, "w"))
    return p


class NewInV11(unittest.TestCase):
    def test_pace_projects_month_end(self):
        s = json.loads(run("summarize.py", os.path.join(F, "expenses.json"), "--settings", os.path.join(F, "settings.json"),
                           "--today", "2026-11-15", "--json"))
        p = s["pace"]
        self.assertEqual((p["day"], p["days"], p["projected_total"]), (15, 30, 1308.1))
        self.assertEqual(p["projected_over"], 508.1)
        self.assertIn("Groceries", [c["category"] for c in p["categories_on_pace_over"]])
        past = json.loads(run("summarize.py", os.path.join(F, "expenses.json"), "--today", "2026-12-03", "--json"))
        self.assertIsNone(past["pace"])

    def test_share_tags_and_tag_report(self):
        with tempfile.TemporaryDirectory() as t:
            raw = [{"date": "2026-12-01", "merchant": "Hotel Goa", "amount": 200, "share": 0.5, "tags": "Trip Goa, work"},
                   {"date": "2026-12-02", "merchant": "Uber", "amount": 10, "tags": ["trip-goa"]}]
            out = json.loads(run("prepare_expenses.py", write(t, "n.json", raw), "--home", "USD", "--today", "2026-12-03"))
            d = out["docs"][0]["data"]
            self.assertEqual((d["share"], d["tags"]), (0.5, ["trip-goa", "work"]))
            saved = write(t, "e.json", [dict(x["data"], id=x["id"]) for x in out["docs"]])
            r = json.loads(run("summarize.py", saved, "--tag", "trip-goa", "--json"))
            self.assertEqual((r["total"], r["count"], r["from"], r["to"]), (110.0, 2, "2026-12-01", "2026-12-02"))
            self.assertIn("trip-goa: $110.00", run("summarize.py", saved, "--tag", "trip-goa"))

    def test_recurring_and_year(self):
        rows = []
        for m, amt in (("08", 15.49), ("09", 15.49), ("10", 15.49), ("11", 15.99)):
            rows.append({"date": f"2026-{m}-05", "merchant": "Netflix", "amount": amt, "category": "Subscriptions"})
            rows.append({"date": f"2026-{m}-09", "merchant": "Shell", "amount": 20 + int(m) * 9, "category": "Transport"})
        with tempfile.TemporaryDirectory() as t:
            p = write(t, "e.json", rows)
            r = json.loads(run("summarize.py", p, "--recurring", "--json"))
            self.assertEqual([x["merchant"] for x in r], ["Netflix"])
            y = json.loads(run("summarize.py", p, "--year", "2026", "--json"))
            self.assertEqual((len(y["months"]), y["count"], y["highest_month"]["month"]), (4, 8, "2026-11"))


class NewInV12(unittest.TestCase):
    def test_tax_summary_and_export(self):
        rows = [{"date": "2026-03-01", "merchant": "Red Cross", "amount": 300, "category": "Gifts & giving", "deductible": "charity", "receipt": "redcross.pdf"},
                {"date": "2026-05-10", "merchant": "CVS", "amount": 42.5, "category": "Health", "deductible": "medical"},
                {"date": "2026-05-11", "merchant": "Chipotle", "amount": 12, "category": "Dining"},
                {"date": "2025-12-30", "merchant": "UNICEF", "amount": 50, "deductible": "charity"}]
        with tempfile.TemporaryDirectory() as t:
            p = write(t, "e.json", rows)
            r = json.loads(run("summarize.py", p, "--tax", "2026", "--json"))
            self.assertEqual((r["total"], r["count"]), (342.5, 2))
            self.assertEqual([m["merchant"] for m in r["missingReceipt"]], ["CVS"])
            self.assertEqual([m["merchant"] for m in r["needsAcknowledgment"]], ["Red Cross"])
            self.assertIn("not tax advice", run("summarize.py", p, "--tax", "2026"))
            run("summarize.py", p, "--tax", "2026", "--csv", os.path.join(t, "tax.csv"))
            lines = open(os.path.join(t, "tax.csv")).read().splitlines()
            self.assertEqual(len(lines), 3)
            self.assertIn("deductible", lines[0])

    def test_goals(self):
        rows = [{"date": f"2026-{m}-05", "merchant": "Rent", "amount": 2000, "category": "Housing"} for m in ("09", "10", "11")]
        settings = {"monthlyIncome": 3000, "goals": [
            {"name": "Emergency fund", "target": 6000, "saved": 1000, "by": "2027-06", "contributions": [{"date": "2026-11-30", "amount": 600}]},
            {"name": "Laptop", "target": 1500, "saved": 1500}]}
        with tempfile.TemporaryDirectory() as t:
            g = json.loads(run("summarize.py", write(t, "e.json", rows), "--goals", "--settings", write(t, "s.json", settings), "--today", "2026-12-15", "--json"))
        ef, lap = g["goals"]
        self.assertEqual((ef["saved"], ef["monthsLeft"], ef["perMonth"], ef["status"]), (1600.0, 6, 733.33, "behind"))
        self.assertEqual(lap["status"], "reached")
        self.assertEqual((g["avgSpend"], g["room"]), (2000.0, 1000.0))

    def test_best_card_and_missed(self):
        rows = [{"date": "2026-11-05", "merchant": "Chipotle", "amount": 100, "category": "Dining", "card": "2222"},
                {"date": "2026-11-06", "merchant": "Safeway", "amount": 200, "category": "Groceries", "card": "1111"}]
        settings = {"cards": [{"name": "Gold", "last4": "1111", "unit": "x", "pointValue": 1.5, "rates": {"Dining": 4, "Groceries": 4, "*": 1}},
                              {"name": "Cash", "last4": "2222", "rates": {"*": 2}}]}
        with tempfile.TemporaryDirectory() as t:
            c = json.loads(run("summarize.py", write(t, "e.json", rows), "--cards", "--settings", write(t, "s.json", settings), "--today", "2026-12-15", "--json"))
        self.assertEqual([(b["category"], b["card"], b["rate"]) for b in c["best"]], [("Groceries", "Gold", 6.0), ("Dining", "Gold", 6.0)])
        self.assertEqual(c["missed"], 4.0)

    def test_prepare_keeps_tax_return_and_owed_fields(self):
        raw = [{"date": "2026-12-01", "merchant": "Best Buy", "amount": 200, "deductible": "Business", "receipt": "bb.pdf",
                "returnBy": "2026-12-16", "owed": [{"who": "Ana", "amount": "50"}, {"who": "Ben"}]}]
        with tempfile.TemporaryDirectory() as t:
            r = json.loads(run("prepare_expenses.py", write(t, "n.json", raw), "--today", "2026-12-02"))
        d = r["docs"][0]["data"]
        self.assertEqual((d["deductible"], d["receipt"], d["returnBy"]), ("business", "bb.pdf", "2026-12-16"))
        self.assertEqual(d["owed"], [{"who": "Ana", "amount": 50.0, "paid": False}])
        self.assertTrue(any("owed" in w for w in r["warnings"]))

    def test_safe_to_spend(self):
        rows = [{"date": f"2026-{m}-20", "merchant": "Gym", "amount": 50, "category": "Health"} for m in ("09", "10", "11")]
        rows += [{"date": f"2026-{m}-02", "merchant": "Old App", "amount": 9, "category": "Other"} for m in ("08", "09", "10")]
        rows += [{"date": "2026-12-03", "merchant": "Safeway", "amount": 250, "category": "Groceries"}]
        st = {"monthlyBudget": 1000, "budgets": {"Groceries": 400}}
        with tempfile.TemporaryDirectory() as t:
            args = (write(t, "e.json", rows), "--safe", "--settings", write(t, "s.json", st), "--today", "2026-12-12")
            s = json.loads(run("summarize.py", *args, "--json"))
            md = run("summarize.py", *args)
        self.assertEqual([x["merchant"] for x in s["expected"]], ["Gym"])
        self.assertEqual((s["daysLeft"], s["left"], s["perDay"]), (20, 700.0, 35.0))
        self.assertEqual(s["categories"][0]["perDay"], 7.5)
        self.assertIn("$35.00 a day", md)

    def test_money_back(self):
        rows = [{"date": "2026-12-01", "merchant": "Zara", "amount": 80, "currency": "USD", "returnBy": "2026-12-15"},
                {"date": "2026-11-01", "merchant": "Gap", "amount": 40, "returnBy": "2026-12-01"},
                {"date": "2026-12-05", "merchant": "Nobu", "amount": 120, "currency": "USD", "share": 0.5,
                 "owed": [{"who": "Ana", "amount": 30}, {"who": "Ben", "amount": 30, "paid": True}]}]
        with tempfile.TemporaryDirectory() as t:
            b = json.loads(run("summarize.py", write(t, "e.json", rows), "--back", "--today", "2026-12-12", "--json"))
        self.assertEqual([(r["merchant"], r["daysLeft"]) for r in b["returns"]], [("Zara", 3)])
        self.assertEqual([(p["who"], p["total"]) for p in b["owed"]], [("Ana", 30.0)])


if __name__ == "__main__":
    unittest.main()
