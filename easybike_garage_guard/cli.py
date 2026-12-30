# SPDX-License-Identifier: MIT
"""Command line interface."""
from __future__ import annotations
import argparse, csv, json, sys
from .core import audit_rows, row_from_dict

LABELS = {
 "en": {"title":"EasyBike Garage Guard — garage ledger audit","vehicle":"Vehicle",
   "verdict":"Verdict","due":"rent due","collected":"collected","arrears":"arrears",
   "kwh":"charging kWh","cost":"charging cost","take":"driver take-home",
   "flags":"flags","totals":"TOTALS","none":"none"},
 "bn": {"title":"ইজিবাইক গ্যারেজ গার্ড — গ্যারেজ হিসাব অডিট","vehicle":"গাড়ি",
   "verdict":"রায়","due":"ভাড়া বাকি হিসাব","collected":"আদায়","arrears":"বকেয়া",
   "kwh":"চার্জিং ইউনিট","cost":"চার্জিং খরচ","take":"চালকের হাতে থাকে",
   "flags":"সতর্কতা","totals":"মোট","none":"নেই"},
}

def _money(x): return f"Tk {x:,.2f}"

def render_text(result, lang="en"):
    L = LABELS.get(lang, LABELS["en"])
    lines = [L["title"], "=" * 52]
    for vid in sorted(result["vehicles"]):
        v = result["vehicles"][vid]
        lines.append(
            f"{L['vehicle']} {vid} [{v.verdict}] rented={v.rented_days} idle={v.idle_days} "
            f"repair={v.repair_days}")
        lines.append(
            f"  {L['due']} {_money(v.rent_due)} | {L['collected']} {_money(v.rent_collected)} "
            f"| {L['arrears']} {_money(v.arrears)}")
        lines.append(
            f"  {L['kwh']} {v.charging_kwh:.2f} | {L['cost']} {_money(v.charging_cost)} "
            f"| {L['take']} {_money(v.driver_take_home)}")
        lines.append(f"  {L['flags']}: {', '.join(v.flags) if v.flags else L['none']}")
    t = result["totals"]
    lines.append("-" * 52)
    lines.append(
        f"{L['totals']}: vehicles={t['vehicles']} {L['due']} {_money(t['rent_due'])} "
        f"{L['collected']} {_money(t['rent_collected'])} {L['arrears']} {_money(t['arrears'])} "
        f"collection={t['collection_rate_pct']}%")
    lines.append(
        f"{L['kwh']} {t['charging_kwh']:.2f} | {L['cost']} {_money(t['charging_cost'])} "
        f"| {L['take']} {_money(t['driver_take_home'])}")
    return "\n".join(lines)

def render_json(result):
    data = {"totals": result["totals"],
      "vehicles": {vid: {"verdict": v.verdict, "rented_days": v.rented_days,
        "idle_days": v.idle_days, "repair_days": v.repair_days,
        "rent_due": round(v.rent_due,2), "rent_collected": round(v.rent_collected,2),
        "arrears": round(v.arrears,2), "charging_kwh": round(v.charging_kwh,2),
        "charging_cost": round(v.charging_cost,2),
        "driver_take_home": round(v.driver_take_home,2), "flags": v.flags}
        for vid, v in sorted(result["vehicles"].items())},
      "drivers": result["drivers"]}
    return json.dumps(data, ensure_ascii=False, indent=2)

def render_csv(result):
    out = ["vehicle_id,verdict,rented_days,idle_days,repair_days,rent_due,rent_collected,arrears,charging_kwh,charging_cost,driver_take_home,flags"]
    for vid in sorted(result["vehicles"]):
        v = result["vehicles"][vid]
        out.append(f"{vid},{v.verdict},{v.rented_days},{v.idle_days},{v.repair_days},"
                   f"{v.rent_due:.2f},{v.rent_collected:.2f},{v.arrears:.2f},"
                   f"{v.charging_kwh:.2f},{v.charging_cost:.2f},{v.driver_take_home:.2f},"
                   f"{'|'.join(v.flags)}")
    return "\n".join(out)

def main(argv=None):
    parser = argparse.ArgumentParser(prog="easybike-garage-guard",
        description="Offline audit of a battery-rickshaw / easybike garage ledger CSV.")
    sub = parser.add_subparsers(dest="command", required=True)
    audit = sub.add_parser("audit", help="Audit a daily garage CSV")
    audit.add_argument("csv_path")
    audit.add_argument("--format", choices=["text","json","csv"], default="text")
    audit.add_argument("--lang", choices=["en","bn"], default="en")
    audit.add_argument("--low-share", type=float, default=40.0,
                       help="Flag rented days where driver keeps under this %% of earnings")
    audit.add_argument("--battery-life-months", type=float, default=18.0)
    audit.add_argument("--strict", action="store_true",
                       help="Exit 2 when arrears or double-rented rows exist")
    args = parser.parse_args(argv)
    with open(args.csv_path, newline="", encoding="utf-8-sig") as fh:
        rows = [row_from_dict(d) for d in csv.DictReader(fh)]
    result = audit_rows(rows, low_share_pct=args.low_share,
                        battery_life_months=args.battery_life_months)
    if args.format == "json":
        print(render_json(result))
    elif args.format == "csv":
        print(render_csv(result))
    else:
        print(render_text(result, args.lang))
    if args.strict and (result["totals"]["arrears"] > 0 or result["totals"]["double_rented"] > 0):
        return 2
    return 0

if __name__ == "__main__":
    sys.exit(main())
