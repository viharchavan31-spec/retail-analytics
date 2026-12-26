"""Generate reproducible demo orders, clean them, and build a SQLite warehouse."""
import csv
from datetime import date, timedelta
from pathlib import Path
from random import Random
import sqlite3
from statistics import median, quantiles
import math

BASE = Path(__file__).resolve().parent
DB = BASE / "retail.db"
CSV = BASE / "orders.csv"
PRICES = {"Technology": 10900, "Home": 3200, "Apparel": 1400, "Sports": 2100, "Beauty": 900}
REGIONS = ("North", "West", "East", "South")
FIELDS = ["order_id", "day", "customer", "region", "category", "units", "unit_price"]


def generate(path):
    rng = Random(310)
    with path.open("w", newline="", encoding="utf8") as out:
        writer = csv.writer(out)
        writer.writerow(FIELDS)
        number = 0
        for offset in range(731):
            day = date(2024, 1, 1) + timedelta(days=offset)
            peak = 1.7 if day.month in (10, 11) else 1.25 if day.month == 12 else 1
            for _ in range(round((rng.randint(9, 22) + offset / 90) * peak)):
                number += 1
                customer = rng.randint(1 + offset, 950 + offset)
                category = rng.choices(list(PRICES), weights=[12, 20, 30, 15, 23])[0]
                price = round(PRICES[category] * rng.uniform(.6, 1.4))
                row = [number, day, f"C{customer:04}", REGIONS[customer % 4], category,
                       rng.randint(1, 4), price]
                if number % 101 == 0:
                    row[-1] = ""
                elif number % 211 == 0:
                    row[-1] *= 100
                if number % 317 == 0:
                    row[2] = ""
                writer.writerow(row)
                if number % 401 == 0:
                    writer.writerow(row)


def clean(rows):
    audit = dict(raw=0, dropped=0, duplicates=0, imputed=0, outliers=0)
    seen, valid = set(), []
    prices = {cat: [] for cat in PRICES}
    for row in rows:
        audit["raw"] += 1
        try:
            oid = int(row["order_id"])
            day = date.fromisoformat(row["day"]).isoformat()
            customer, region, cat = (row[k].strip() for k in ("customer", "region", "category"))
            units = int(row["units"])
            price = float(row["unit_price"]) if row["unit_price"].strip() else None
            if not customer or region not in REGIONS or cat not in prices or units < 1:
                raise ValueError
            if price is not None and (not math.isfinite(price) or price <= 0):
                raise ValueError
        except (KeyError, ValueError, AttributeError, TypeError):
            audit["dropped"] += 1
            continue
        if oid in seen:
            audit["duplicates"] += 1
            continue
        seen.add(oid)
        valid.append((oid, day, customer, region, cat, units, price))
        if price:
            prices[cat].append(price)
    bounds = {}
    for cat, group in prices.items():
        if group:
            lo, _, hi = quantiles(group, method="inclusive") if len(group) > 1 else [group[0]] * 3
            bounds[cat] = (median(group), lo - 1.5 * (hi - lo), hi + 1.5 * (hi - lo))
    result = []
    for oid, day, customer, region, cat, units, price in valid:
        if cat not in bounds:
            audit["dropped"] += 1
            continue
        typical, low, high = bounds[cat]
        if price is None:
            audit["imputed"] += 1
            price = typical
        elif not low <= price <= high:
            audit["outliers"] += 1
            price = typical
        result.append((oid, day, customer, region, cat, units, round(price * 100) * units))
    return result, audit


def build(path=CSV, db=DB):
    if not path.exists():
        generate(path)
    with path.open(encoding="utf-8-sig") as f:
        orders, audit = clean(csv.DictReader(f))
    with sqlite3.connect(db) as con:
        con.execute("BEGIN")
        con.execute("DROP TABLE IF EXISTS orders")
        con.execute("DROP TABLE IF EXISTS audit")
        con.execute("""CREATE TABLE orders(id INTEGER PRIMARY KEY, day TEXT, customer TEXT,
                     region TEXT, category TEXT, units INTEGER, paise INTEGER)""")
        con.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?)", orders)
        con.execute("CREATE INDEX order_dates ON orders(day)")
        con.execute("CREATE TABLE audit(name TEXT, n INTEGER)")
        con.executemany("INSERT INTO audit VALUES (?,?)", audit.items())
    return audit


if __name__ == "__main__":
    print(build())
