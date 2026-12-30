# SPDX-License-Identifier: MIT
"""Core audit logic. All money/rates come from the garage's own CSV rows.

No rent, tariff, fare or battery price is hardcoded as a market fact: every
taka figure is supplied by the user in the input file or CLI options.
"""
from __future__ import annotations
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional

BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")

def parse_number(value) -> Optional[float]:
    """Parse a number accepting Bangla digits, commas and a taka sign."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().translate(BN_DIGITS)
    text = text.replace(",", "").replace("৳", "").replace("Tk", "").strip()
    if text in ("", "-", "—"):
        return None
    try:
        return float(text)
    except ValueError:
        return None

def _yes(value) -> bool:
    return str(value or "").strip().lower() in ("yes", "y", "true", "1", "হ্যাঁ", "ha")

@dataclass
class Row:
    date: str
    vehicle_id: str
    driver: str
    status: str
    daily_rent: float
    rent_paid: float
    driver_earnings: float
    charging_kwh: Optional[float]
    tariff: Optional[float]
    metered: bool
    charging_paid_by: str
    battery_age_months: Optional[float]
    battery_replacement: Optional[float]
    battery_fund_saved: Optional[float]
    flags: List[str] = field(default_factory=list)

    @property
    def rent_due(self) -> float:
        return self.daily_rent if self.status == "rented" else 0.0

    @property
    def arrears(self) -> float:
        return max(0.0, self.rent_due - self.rent_paid)

    @property
    def charging_cost(self) -> float:
        if self.charging_kwh is None or self.tariff is None:
            return 0.0
        return self.charging_kwh * self.tariff

    @property
    def driver_take_home(self) -> float:
        charge = self.charging_cost if self.charging_paid_by == "driver" else 0.0
        return self.driver_earnings - self.rent_paid - charge

    @property
    def driver_share_pct(self) -> Optional[float]:
        if self.driver_earnings <= 0:
            return None
        return 100.0 * self.driver_take_home / self.driver_earnings

def row_from_dict(d: Dict[str, str]) -> Row:
    status = str(d.get("status") or "rented").strip().lower()
    if status not in ("rented", "idle", "repair"):
        status = "rented"
    paid_by = str(d.get("charging_paid_by") or "garage").strip().lower()
    if paid_by not in ("driver", "garage"):
        paid_by = "garage"
    return Row(
        date=str(d.get("date") or "").strip(),
        vehicle_id=str(d.get("vehicle_id") or "").strip(),
        driver=str(d.get("driver") or "").strip(),
        status=status,
        daily_rent=parse_number(d.get("daily_rent_taka")) or 0.0,
        rent_paid=parse_number(d.get("rent_paid_taka")) or 0.0,
        driver_earnings=parse_number(d.get("driver_earnings_taka")) or 0.0,
        charging_kwh=parse_number(d.get("charging_kwh")),
        tariff=parse_number(d.get("tariff_taka_per_kwh")),
        metered=_yes(d.get("metered")),
        charging_paid_by=paid_by,
        battery_age_months=parse_number(d.get("battery_age_months")),
        battery_replacement=parse_number(d.get("battery_replacement_taka")),
        battery_fund_saved=parse_number(d.get("battery_fund_saved_taka")),
    )

@dataclass
class VehicleSummary:
    vehicle_id: str
    rented_days: int = 0
    idle_days: int = 0
    repair_days: int = 0
    rent_due: float = 0.0
    rent_collected: float = 0.0
    arrears: float = 0.0
    charging_kwh: float = 0.0
    charging_cost: float = 0.0
    driver_earnings: float = 0.0
    driver_take_home: float = 0.0
    flags: List[str] = field(default_factory=list)

    @property
    def collection_rate_pct(self) -> Optional[float]:
        if self.rent_due <= 0:
            return None
        return 100.0 * self.rent_collected / self.rent_due

    @property
    def verdict(self) -> str:
        serious = {"DOUBLE_RENTED", "BATTERY_OLD", "ARREARS"}
        if serious & set(self.flags):
            return "ACTION"
        if self.flags:
            return "WATCH"
        return "OK"

def audit_rows(rows: Iterable[Row], low_share_pct: float = 40.0,
               battery_life_months: float = 18.0) -> Dict:
    rows = list(rows)
    # Double-rented: same vehicle rented to two rows on the same date.
    seen: Dict = defaultdict(int)
    for r in rows:
        if r.status == "rented":
            seen[(r.date, r.vehicle_id)] += 1
    for r in rows:
        if r.status == "rented" and seen[(r.date, r.vehicle_id)] > 1:
            r.flags.append("DOUBLE_RENTED")
        if r.arrears > 0:
            r.flags.append("ARREARS")
        if r.status == "idle":
            r.flags.append("IDLE")
        if r.status == "repair":
            r.flags.append("REPAIR")
        if r.status == "rented" and (r.charging_kwh is None or r.charging_kwh == 0):
            r.flags.append("MISSING_KWH")
        if (r.charging_kwh or 0) > 0 and not r.metered:
            r.flags.append("UNMETERED_CHARGING")
        if (r.charging_kwh or 0) > 0 and r.tariff is None:
            r.flags.append("MISSING_TARIFF")
        share = r.driver_share_pct
        if r.status == "rented" and share is not None and share < low_share_pct:
            r.flags.append("LOW_DRIVER_SHARE")
        if r.battery_age_months is not None and r.battery_age_months >= battery_life_months:
            r.flags.append("BATTERY_OLD")
        if (r.battery_age_months is not None and r.battery_replacement
                and r.battery_fund_saved is not None and battery_life_months > 0):
            expected = r.battery_replacement * min(1.0, r.battery_age_months / battery_life_months)
            if r.battery_fund_saved < expected:
                r.flags.append("BATTERY_FUND_GAP")
    vehicles: Dict[str, VehicleSummary] = {}
    drivers: Dict[str, Dict] = {}
    for r in rows:
        v = vehicles.setdefault(r.vehicle_id, VehicleSummary(r.vehicle_id))
        if r.status == "rented":
            v.rented_days += 1
        elif r.status == "idle":
            v.idle_days += 1
        else:
            v.repair_days += 1
        v.rent_due += r.rent_due
        v.rent_collected += r.rent_paid
        v.arrears += r.arrears
        v.charging_kwh += r.charging_kwh or 0.0
        v.charging_cost += r.charging_cost
        v.driver_earnings += r.driver_earnings
        v.driver_take_home += r.driver_take_home
        for f in r.flags:
            if f not in v.flags:
                v.flags.append(f)
        if r.driver:
            d = drivers.setdefault(r.driver, {"driver": r.driver, "days": 0,
                "earnings": 0.0, "rent_paid": 0.0, "arrears": 0.0, "take_home": 0.0})
            d["days"] += 1
            d["earnings"] += r.driver_earnings
            d["rent_paid"] += r.rent_paid
            d["arrears"] += r.arrears
            d["take_home"] += r.driver_take_home
    totals = {
        "rows": len(rows),
        "vehicles": len(vehicles),
        "rent_due": round(sum(v.rent_due for v in vehicles.values()), 2),
        "rent_collected": round(sum(v.rent_collected for v in vehicles.values()), 2),
        "arrears": round(sum(v.arrears for v in vehicles.values()), 2),
        "charging_kwh": round(sum(v.charging_kwh for v in vehicles.values()), 2),
        "charging_cost": round(sum(v.charging_cost for v in vehicles.values()), 2),
        "driver_earnings": round(sum(v.driver_earnings for v in vehicles.values()), 2),
        "driver_take_home": round(sum(v.driver_take_home for v in vehicles.values()), 2),
        "idle_days": sum(v.idle_days for v in vehicles.values()),
        "repair_days": sum(v.repair_days for v in vehicles.values()),
        "double_rented": sum(1 for r in rows if "DOUBLE_RENTED" in r.flags),
        "unmetered_rows": sum(1 for r in rows if "UNMETERED_CHARGING" in r.flags),
    }
    totals["collection_rate_pct"] = (
        round(100.0 * totals["rent_collected"] / totals["rent_due"], 1)
        if totals["rent_due"] > 0 else None)
    return {"rows": rows, "vehicles": vehicles, "drivers": drivers, "totals": totals}
