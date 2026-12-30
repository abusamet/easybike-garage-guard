<p align="center"><img src="assets/banner.svg" alt="EasyBike Garage Guard banner" width="100%"></p>

# EasyBike Garage Guard

**Offline audit for Bangladesh battery-rickshaw (easybike) garages: daily-rent arrears, charging units and cost, unmetered charging, driver take-home share, and the battery replacement fund — from one CSV.**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![CI](https://github.com/abusamet/easybike-garage-guard/actions/workflows/ci.yml/badge.svg)](https://github.com/abusamet/easybike-garage-guard/actions/workflows/ci.yml)
[![Version](https://img.shields.io/badge/version-0.1.0-blue.svg)](CHANGELOG.md)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg)](pyproject.toml)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

## Why This Exists

Most battery rickshaws in Dhaka are rented from a garage, not owned by the
driver, and charging, daily rent, and battery replacement are tracked in a
paper khata — if at all. Arrears pile up silently, charging units go
unmetered and unbilled, a vehicle can be promised to two drivers on the same
day, and the battery dies with no replacement fund saved. This tool turns
the garage's own daily rows into a checkable audit. Every rent, tariff, and
battery figure comes from your CSV — nothing is hardcoded as a market rate.

## Key Features

- **Rent arrears** per vehicle and per driver, with collection rate.
- **Double-rented detection** — same vehicle rented twice on one date.
- **Charging audit** — kWh and cost from your tariff, `UNMETERED_CHARGING`,
  `MISSING_KWH`, and `MISSING_TARIFF` flags instead of guessed numbers.
- **Driver take-home share** — flags rented days where the driver keeps
  under a configurable share of earnings (`--low-share`, default 40%).
- **Idle / repair days** counted separately; no rent is due on those days.
- **Battery watch** — `BATTERY_OLD` past your stated life and
  `BATTERY_FUND_GAP` when savings trail the age-proportional target.
- Bangla digits accepted in numbers; reports in English or Bangla
  (`--lang bn`), plus JSON and CSV. `--strict` exits 2 on arrears or
  double-rented rows, for nightly automation.

## Architecture

<p align="center"><img src="assets/architecture.svg" alt="Architecture: daily CSV to audit core to verdicts to reports" width="100%"></p>

`easybike_garage_guard/core.py` parses rows and computes flags, vehicle and
driver summaries, and garage totals. `easybike_garage_guard/cli.py` renders
text/JSON/CSV. Standard library only — no dependencies, no network.

## Quick Start

```bash
git clone https://github.com/abusamet/easybike-garage-guard.git
cd easybike-garage-guard
python3 -m easybike_garage_guard audit examples/daily.csv
```

Verified output on the bundled fictional example:

```text
EasyBike Garage Guard — garage ledger audit
====================================================
Vehicle EB-01 [ACTION] rented=2 idle=0 repair=0
  rent due Tk 900.00 | collected Tk 750.00 | arrears Tk 150.00
  charging kWh 12.70 | charging cost Tk 152.40 | driver take-home Tk 970.00
  flags: ARREARS
Vehicle EB-02 [ACTION] rented=1 idle=1 repair=0
  rent due Tk 500.00 | collected Tk 500.00 | arrears Tk 0.00
  charging kWh 7.00 | charging cost Tk 84.00 | driver take-home Tk 200.00
  flags: UNMETERED_CHARGING, LOW_DRIVER_SHARE, BATTERY_OLD, BATTERY_FUND_GAP, IDLE
Vehicle EB-03 [WATCH] rented=0 idle=0 repair=1
  rent due Tk 0.00 | collected Tk 0.00 | arrears Tk 0.00
  charging kWh 0.00 | charging cost Tk 0.00 | driver take-home Tk 0.00
  flags: REPAIR
----------------------------------------------------
TOTALS: vehicles=3 rent due Tk 1,400.00 collected Tk 1,250.00 arrears Tk 150.00 collection=89.3%
charging kWh 19.70 | charging cost Tk 236.40 | driver take-home Tk 1,170.00
```

More options:

```bash
python3 -m easybike_garage_guard audit examples/daily.csv --lang bn
python3 -m easybike_garage_guard audit examples/daily.csv --format json
python3 -m easybike_garage_guard audit examples/daily.csv --strict   # exit 2 here: arrears exist
python3 -m pytest -q   # 19 tests
```

### CSV columns

`date, vehicle_id, driver, status (rented|idle|repair), daily_rent_taka,
rent_paid_taka, driver_earnings_taka, charging_kwh, tariff_taka_per_kwh,
metered (yes|no), charging_paid_by (garage|driver), battery_age_months,
battery_replacement_taka, battery_fund_saved_taka`

## Agentic Prompts & Automation

- [`prompts/system_agent.md`](prompts/system_agent.md) — system prompt for
  an AI assistant that explains the audit without inventing rates.
- [`prompts/automation_workflow.md`](prompts/automation_workflow.md) —
  nightly `--strict` run and weekly/monthly review workflow.

## Limitations

- A ledger audit, not legal or regulatory advice about rickshaw
  registration, routes, fares, or electricity connections.
- It can only check the rows you record; unrecorded cash stays invisible.
- Battery life and the low-share threshold are your settings, not facts
  about your fleet — tune `--battery-life-months` and `--low-share`.

## Roadmap

- Arrears aging buckets (1–7 / 8–30 / 30+ days).
- Charging cost per rented day trend by week.
- Optional per-driver statement export.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Sample data must stay fictional.

## License

MIT — Copyright (c) 2026 Abu Samet Ibna Haque. See [LICENSE](LICENSE).
