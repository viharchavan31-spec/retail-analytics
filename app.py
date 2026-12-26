"""Query the warehouse for the selected business segment."""
import sqlite3
from contextlib import closing

from pipeline import DB, PRICES, REGIONS, build
from server import serve


def report(filters, db=DB):
    year = filters.get("year", "2025")
    if year not in ("2024", "2025"):
        raise ValueError("Unknown year")
    params = {"start": year + "-01-01", "end": year + "-12-31"}
    conditions = []
    for key, choices in (("region", REGIONS), ("category", PRICES)):
        value = filters.get(key, "All")
        if value != "All":
            if value not in choices:
                raise ValueError("Unknown filter")
            conditions.append(f"{key} = :{key}")
            params[key] = value
    segment = " AND ".join(conditions) or "1"
    with closing(sqlite3.connect(db)) as con:
        con.row_factory = sqlite3.Row

        def query(sql):
            return [dict(row) for row in con.execute(sql, params)]

        period = f"FROM orders WHERE {segment} AND day BETWEEN :start AND :end"
        total = query(f"""SELECT COALESCE(SUM(paise),0)/100.0 AS revenue, COUNT(*) AS orders,
                         COUNT(DISTINCT customer) AS customers {period}""")[0]
        categories = query(f"""SELECT category, SUM(paise)/100.0 AS revenue, SUM(units) AS units
                               {period} GROUP BY category ORDER BY revenue DESC""")
        monthly = query(f"""
          WITH RECURSIVE months(m) AS (
            SELECT date(:start,'-1 month')
            UNION ALL SELECT date(m,'+1 month') FROM months WHERE m<date(:end,'start of month')
          ), selected AS (
            SELECT day, customer, paise FROM orders WHERE {segment}
          ), sales AS (
            SELECT m, COALESCE(SUM(paise),0)/100.0 AS revenue, COUNT(day) AS orders,
                   COUNT(DISTINCT customer) AS buyers
            FROM months LEFT JOIN selected ON day>=m AND day<date(m,'+1 month') GROUP BY m
          ), history AS (
            SELECT *, LAG(revenue) OVER(ORDER BY m) AS prior FROM sales
          ), cohorts AS (
            SELECT m, customer, MAX(day) AS last_day,
                   MIN(day) AS first_day FROM months JOIN selected
            ON day>=date(m,'+1 month','-180 days') AND day<date(m,'+1 month')
            GROUP BY m,customer
          ), retention AS (
            SELECT m, COUNT(*) AS base,
                   SUM(last_day<date(m,'+1 month','-90 days')) AS lost
            FROM cohorts WHERE first_day<date(m,'+1 month','-90 days') GROUP BY m
          )
          SELECT m, revenue, orders, buyers, ROUND(100*(revenue-prior)/NULLIF(prior,0),1) AS growth,
                 CASE WHEN date(m,'+1 month','-180 days') >= '2024-01-01'
                      THEN ROUND(100.0*lost/NULLIF(base,0),1) END AS churn
          FROM history LEFT JOIN retention USING(m) WHERE m>=:start ORDER BY m
        """)
        return dict(total=total, monthly=monthly, categories=categories,
                    audit=dict(con.execute("SELECT * FROM audit")))


def api(method, data):
    if method != "GET":
        raise ValueError("Use GET")
    return report(data)


if __name__ == "__main__":
    if not DB.exists():
        build()
    serve(8102, api)
