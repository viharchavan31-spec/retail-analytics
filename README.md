# Ledgerline • Sales & Customer Analytics

Explore two years of synthetic retail transactions by year, region and product category. Switch between monthly revenue, order count and customer inactivity. Select a bar for exact figures, review the monthly table or export the filtered results to CSV.

## Quick start

Use Python 3.11 or later with its standard SQLite support. No third-party Python packages are needed. Double-click `Run.cmd` on Windows or run the following from this directory.

```sh
python app.py
```

Open [Ledgerline](http://127.0.0.1:8102) and leave the terminal open. Press Ctrl+C to stop. Run `python -m unittest -v` to check the pipeline and queries against a fresh temporary database.

## Data and analysis

The included `orders.csv` is synthetic. A seeded generator in `pipeline.py` simulates 2024–25 transactions, recurring customers, seasonal demand, missing values and extreme prices. No real customer data is included. Each row represents one order in one product category. Currency is INR.

The first launch builds a SQLite database. Run `python pipeline.py` to rebuild from the CSV. If the file is absent the pipeline generates it again. A rebuild replaces the local orders and audit tables.

| Step | Result with bundled data |
| --- | ---: |
| Input rows | 16,381 |
| Missing or invalid identifiers and fields removed | 51 |
| Duplicate order IDs removed | 40 |
| Missing prices imputed | 161 |
| Price outliers replaced | 77 |
| Orders retained | 16,290 |

The pipeline uses the category median for missing prices and prices beyond 1.5 interquartile ranges from the quartiles. Outliers in real data may represent valid premium products, so this assumption needs review before applying it to a different dataset. Monetary totals are stored as integer paise.

SQL groups orders by month and category. A recursive calendar includes months with zero sales. LAG retrieves the previous month including December of the prior year when available. Annual customers are distinct customer IDs across the filtered year.

**Churn proxy** uses adjacent 90-day windows at each month-end. Among customers active in the older window, it reports the percentage absent from the newer one. This measures inactivity in the filtered segment. A returning customer may appear again. Months without 180 days of history or a baseline display a dash.

## Findings from the simulated data

In 2025, November led with ₹90,59,264 in sales across 1,201 orders. October sales grew 74.9% over September. Technology generated ₹2,88,03,081 over the year. December inactivity was 11.6%. Seasonal peaks reflect the simulation assumptions and should not be treated as market evidence.

## Structure

- `pipeline.py` generates, cleans and loads orders.
- `app.py` runs parameterized SQLite queries and assembles dashboard results.
- `server.py` serves the API and static files on loopback.
- `index.html`, `style.css` and `app.js` contain the responsive interface, interactive chart and CSV download.
