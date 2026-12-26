import sqlite3
import tempfile
import unittest
from pathlib import Path

from app import report
from pipeline import build


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.db = Path(cls.temp.name) / "test.db"
        cls.audit = build(Path(cls.temp.name) / "orders.csv", cls.db)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_pipeline(self):
        a = self.audit
        self.assertTrue(all(a.values()))
        with sqlite3.connect(self.db) as db:
            n, unique = db.execute("SELECT COUNT(*), COUNT(DISTINCT id) FROM orders").fetchone()
        self.assertEqual(n, unique)
        self.assertEqual(n, a["raw"] - a["dropped"] - a["duplicates"])

    def test_rollups(self):
        for f in [{}, {"region":"West", "category":"Sports", "year":"2024"}]:
            r = report(f, self.db)
            self.assertEqual(len(r["monthly"]), 12)
            for dimension in ["monthly", "categories"]:
                self.assertEqual(sum(t["revenue"] for t in r[dimension]), r["total"]["revenue"])
            self.assertEqual(sum(t["orders"] for t in r["monthly"]), r["total"]["orders"])

    def test_growth(self):
        dec = report({"year":"2024"}, self.db)["monthly"][-1]
        jan = report({}, self.db)["monthly"][0]
        self.assertEqual(jan["growth"], round(100*(jan["revenue"]/dec["revenue"]-1),1))

    def test_inactivity(self):
        self.assertIsNone(report({"year":"2024"}, self.db)["monthly"][0]["churn"])
        with sqlite3.connect(self.db) as db:
            def customers(start, end):
                return {r[0] for r in db.execute(
                    "SELECT customer FROM orders WHERE day>=? AND day<?", (start, end))}
            base = customers("2025-07-05", "2025-10-03")
            active = customers("2025-10-03", "2026-01-01")
        self.assertEqual(report({}, self.db)["monthly"][-1]["churn"],
                         round(100*len(base-active)/len(base),1))

    def test_filter_validation(self):
        with self.assertRaises(ValueError):
            report({"category":"Unknown"}, self.db)


if __name__ == "__main__":
    unittest.main()
