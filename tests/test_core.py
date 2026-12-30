# SPDX-License-Identifier: MIT
import csv, json, pathlib, subprocess, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from easybike_garage_guard.core import audit_rows, parse_number, row_from_dict
from easybike_garage_guard.cli import main, render_csv, render_json, render_text

ROOT = pathlib.Path(__file__).resolve().parents[1]

def row(**kw):
    base = {"date":"2026-12-27","vehicle_id":"EB-01","driver":"Driver A","status":"rented",
      "daily_rent_taka":"450","rent_paid_taka":"450","driver_earnings_taka":"900",
      "charging_kwh":"6.5","tariff_taka_per_kwh":"12","metered":"yes",
      "charging_paid_by":"garage","battery_age_months":"10",
      "battery_replacement_taka":"60000","battery_fund_saved_taka":"40000"}
    base.update(kw); return row_from_dict(base)

def test_parse_bangla_digits():
    assert parse_number("৪৫০") == 450
    assert parse_number("1,250.50") == 1250.50
    assert parse_number("") is None
    assert parse_number("abc") is None

def test_clean_row_no_flags():
    r = audit_rows([row()])
    assert r["vehicles"]["EB-01"].verdict == "OK"
    assert r["totals"]["arrears"] == 0

def test_arrears_flag_and_total():
    r = audit_rows([row(rent_paid_taka="300")])
    assert "ARREARS" in r["rows"][0].flags
    assert r["totals"]["arrears"] == 150
    assert r["vehicles"]["EB-01"].verdict == "ACTION"

def test_double_rented_same_day():
    r = audit_rows([row(), row(driver="Driver B")])
    assert r["totals"]["double_rented"] == 2

def test_same_vehicle_different_days_ok():
    r = audit_rows([row(), row(date="2026-12-28")])
    assert r["totals"]["double_rented"] == 0

def test_idle_and_repair_no_rent_due():
    r = audit_rows([row(status="idle", rent_paid_taka="0", driver_earnings_taka="0", charging_kwh=""),
                    row(status="repair", rent_paid_taka="0", driver_earnings_taka="0", charging_kwh="")])
    assert r["totals"]["rent_due"] == 0
    assert r["totals"]["idle_days"] == 1 and r["totals"]["repair_days"] == 1

def test_unmetered_charging_flag():
    r = audit_rows([row(metered="no")])
    assert "UNMETERED_CHARGING" in r["rows"][0].flags

def test_missing_kwh_and_tariff():
    r = audit_rows([row(charging_kwh="", tariff_taka_per_kwh="")])
    assert "MISSING_KWH" in r["rows"][0].flags
    r2 = audit_rows([row(tariff_taka_per_kwh="")])
    assert "MISSING_TARIFF" in r2["rows"][0].flags
    assert r2["totals"]["charging_cost"] == 0

def test_charging_cost_and_driver_paid():
    r = audit_rows([row(charging_paid_by="driver")])
    assert r["totals"]["charging_cost"] == 78.0
    assert r["rows"][0].driver_take_home == 900 - 450 - 78

def test_low_driver_share():
    r = audit_rows([row(driver_earnings_taka="700", daily_rent_taka="500", rent_paid_taka="500")])
    assert "LOW_DRIVER_SHARE" in r["rows"][0].flags  # keeps 200/700 = 28.6%

def test_battery_old_and_fund_gap():
    r = audit_rows([row(battery_age_months="20", battery_fund_saved_taka="20000",
                        battery_replacement_taka="65000")])
    assert "BATTERY_OLD" in r["rows"][0].flags
    assert "BATTERY_FUND_GAP" in r["rows"][0].flags

def test_battery_fund_on_track():
    r = audit_rows([row()])  # 10/18 of 60000 = 33333 expected, saved 40000
    assert "BATTERY_FUND_GAP" not in r["rows"][0].flags

def test_collection_rate():
    r = audit_rows([row(), row(date="2026-12-28", rent_paid_taka="0")])
    assert r["totals"]["collection_rate_pct"] == 50.0

def test_driver_totals():
    r = audit_rows([row(), row(date="2026-12-28")])
    assert r["drivers"]["Driver A"]["days"] == 2
    assert r["drivers"]["Driver A"]["take_home"] == 900

def test_example_csv_totals():
    with open(ROOT/"examples/daily.csv", encoding="utf-8") as fh:
        rows = [row_from_dict(d) for d in csv.DictReader(fh)]
    r = audit_rows(rows)
    assert r["totals"]["vehicles"] == 3
    assert r["totals"]["rent_due"] == 1400
    assert r["totals"]["arrears"] == 150
    assert r["totals"]["unmetered_rows"] == 1

def test_renderers():
    r = audit_rows([row(rent_paid_taka="300")])
    assert "EB-01" in render_text(r)
    assert "গ্যারেজ" in render_text(r, "bn")
    assert json.loads(render_json(r))["totals"]["arrears"] == 150
    assert render_csv(r).splitlines()[1].startswith("EB-01,ACTION")

def test_cli_strict_exit(capsys):
    assert main(["audit", str(ROOT/"examples/daily.csv")]) == 0
    assert main(["audit", str(ROOT/"examples/daily.csv"), "--strict"]) == 2
    assert "TOTALS" in capsys.readouterr().out

def test_cli_json(capsys):
    assert main(["audit", str(ROOT/"examples/daily.csv"), "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out)["totals"]["arrears"] == 150

def test_module_entrypoint():
    out = subprocess.run([sys.executable, "-m", "easybike_garage_guard", "audit",
                          "examples/daily.csv"], cwd=ROOT, capture_output=True, text=True)
    assert out.returncode == 0 and "EB-02" in out.stdout
