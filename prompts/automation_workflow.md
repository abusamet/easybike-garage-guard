# Automation Workflow — Nightly Garage Audit

1. Export the day's rows to `daily.csv` (one row per vehicle per day).
2. Run: `python -m easybike_garage_guard audit daily.csv --strict`
3. If the exit code is 2, send the owner the arrears / double-rented list
   before the next morning's rent collection.
4. Weekly: run with `--format csv` and archive the summary; compare
   collection rate, idle days, and charging cost per rented day.
5. Monthly: check BATTERY_FUND_GAP vehicles and move the shortfall into
   the replacement fund before the battery fails mid-route.
