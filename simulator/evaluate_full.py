"""Full EcoTwin evaluation on the test week (week 4, never seen by the AI model).

Scenarios (same people, weather and windows in all of them):
  baseline        : no EcoTwin; flexible loads start as soon as they are requested
  rules_only      : rules R1-R3 only, no AI (used by simulator/experiments.py)
  ecotwin         : rules + AI pre-heating; flexible loads still start at once
  ecotwin_tariff  : rules + AI pre-heating + daily MILP plan for the flexible loads
All EcoTwin scenarios use the AI occupancy "second opinion"; the extra scenario
  ecotwin_tariff_no2nd : as ecotwin_tariff but without the second opinion
shows its effect.

Usage: .venv/bin/python -m simulator.evaluate_full
Output: ml/outputs/evaluation_full.json
"""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np

from backend import config as C
from backend.ai_preheat import OnlinePredictor
from backend.occupancy_ai import OnlineOccupancy
from backend.rules import RuleEngine
from backend.scheduler import plan
from simulator.building import Building

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "ml" / "outputs"
WEEK = 7 * 1440


def run(mode: str, week: int = 3, seed: int = C.SIM_SEED, params: dict | None = None) -> dict:
    """params (optional overrides): vacancy, ac_vacancy, preheat_p, occupied_p (rules / AI)
    month (Istanbul weather of that month, default November), t_out_mean and
    p_forget_light / p_forget_ac (share of occupants who leave devices on)."""
    p = params or {}
    b = Building(seed=seed)
    b.set_month(p.get("month", b.month))
    b.t_out_mean = p.get("t_out_mean", b.t_out_mean)
    b.p_forget_light = p.get("p_forget_light", b.p_forget_light)
    b.p_forget_ac = p.get("p_forget_ac", b.p_forget_ac)
    engine = (RuleEngine(p.get("vacancy", C.VACANCY_MIN), p.get("ac_vacancy", C.AC_VACANCY_MIN))
              if mode != "baseline" else None)
    if engine:
        engine.occupied_p = p.get("occupied_p", C.OCCUPIED_P)
    # joblib file is our own model, trained locally by backend/train_preheat.py (trusted)
    ai = engine is not None and mode != "rules_only"
    predictor = OnlinePredictor(joblib.load(ROOT / C.PREHEAT_MODEL)) if ai else None
    occ = (OnlineOccupancy(joblib.load(ROOT / "backend" / "models" / "occupancy_model.joblib"))
           if ai and not mode.endswith("no2nd") else None)
    b.flex_auto = not mode.startswith("ecotwin_tariff")
    dark_min = 0
    start, end = week * WEEK, week * WEEK + 5 * 1440
    # Rooms are counted Mon 00:00 - Fri 24:00. Flexible loads requested on Friday
    # evening may run until Saturday 08:00, so they are counted until then.
    flex_end = end + 8 * 60
    room_kw = np.zeros(flex_end + 1)      # room power per minute (for the base-load forecast)
    flex_plan, plan_start = {}, -1
    totals = dict(kwh=0.0, cost=0.0, flex_kwh=0.0, flex_cost=0.0, flex_peak_kwh=0.0, plug_kwh=0.0, plug_cost=0.0, cold_min=0, hot_min=0, occ_min=0)
    hourly = {}
    commands: dict = {}
    unmet0 = None
    for _ in range(flex_end):
        b.step(commands)
        room_kw[b.minute] = sum(r.power_kw for r in b.rooms.values())
        band = C.tariff_band(b.hour)
        if start < b.minute <= flex_end:              # flexible loads
            if unmet0 is None:
                unmet0 = b.flex_unmet_min
            totals["kwh"] += b.flex_power_kw / 60
            totals["cost"] += b.flex_power_kw / 60 * C.PRICE[band]
            totals["flex_kwh"] += b.flex_power_kw / 60
            totals["flex_cost"] += b.flex_power_kw / 60 * C.PRICE[band]
            if band == "peak":
                totals["flex_peak_kwh"] += b.flex_power_kw / 60
        if start < b.minute <= end:                   # rooms
            total_kw = room_kw[b.minute] + b.flex_power_kw
            totals["kwh"] += room_kw[b.minute] / 60
            totals["cost"] += room_kw[b.minute] / 60 * C.PRICE[band]
            plug = sum(r.plug_kw for r in b.rooms.values())
            totals["plug_kwh"] += plug / 60
            totals["plug_cost"] += plug / 60 * C.PRICE[band]
            hourly[b.minute // 60] = hourly.get(b.minute // 60, 0.0) + total_kw / 60
            for rid, r in b.rooms.items():
                totals["occ_min"] += r.occupied
                totals["cold_min"] += r.occupied and r.t_op < C.COMFORT_MIN_C
                totals["hot_min"] += r.occupied and r.t_op > C.COMFORT_MAX_C
                dark_min += r.occupied and not r.light and r.daylight < C.DARK_LUX
        commands = {}
        if engine:
            readings = [b.telemetry(rid) for rid in b.rooms]
            preds = (predictor.update(readings, predict=b.minute >= start - 180) or None) if predictor else None
            occ_p = occ.update(readings) if occ else None
            commands, _ = engine.decide(readings, preds, threshold=p.get("preheat_p", C.PREHEAT_P), occupancy=occ_p)
        if mode.startswith("ecotwin_tariff"):
            m = b.minute % 1440
            if m == C.PLAN_HOUR * 60 and b.is_workday and b.minute >= 1440:
                # forecast: yesterday's hourly room power for the next 24 hours
                y0 = b.minute - 1440
                base = [float(room_kw[y0 + 60 * k: y0 + 60 * (k + 1)].mean()) for k in range(24)]
                flex_plan, status = plan(base)
                plan_start = b.minute
            if flex_plan:
                k = (b.minute - plan_start) // 60
                commands["FLEX"] = {fid: (row[k] if 0 <= k < 24 else 0) for fid, row in flex_plan.items()}
    return {
        "energy_kwh": totals["kwh"], "cost_tl": totals["cost"],
        "co2_kg": totals["kwh"] * C.CO2_KG_PER_KWH,
        "plug_energy_kwh": totals["plug_kwh"], "plug_cost_tl": totals["plug_cost"],
        "flex_energy_kwh": totals["flex_kwh"], "flex_cost_tl": totals["flex_cost"],
        "flex_energy_in_peak_pct": 100 * totals["flex_peak_kwh"] / max(totals["flex_kwh"], 1e-9),
        "peak_hourly_kw": max(hourly.values()),
        "occupied_below_20C_h": totals["cold_min"] / 60,
        "occupied_above_26C_h": totals["hot_min"] / 60,
        "occupied_in_dark_min": dark_min,
        "flex_unmet_min": b.flex_unmet_min - (unmet0 or 0),
    }


def ctrl(r: dict, total: str, plug: str) -> float:
    """Energy or cost of the loads EcoTwin controls (total minus computers)."""
    return r[total] - r[plug]


def main() -> None:
    modes = ("baseline", "ecotwin", "ecotwin_tariff", "ecotwin_tariff_no2nd")
    res = {m: run(m) for m in modes}
    print("Test week 4 (Mon-Fri), 10 rooms + 4 flexible loads")
    print(f"{'':28s}" + "".join(f"{m:>22s}" for m in modes))
    for k, label in [("energy_kwh", "Energy (kWh)"), ("cost_tl", "Cost (TL)"), ("co2_kg", "CO2 (kg)"),
                     ("plug_energy_kwh", "  of which computers (kWh)"),
                     ("flex_energy_kwh", "  of which flexible (kWh)"),
                     ("flex_cost_tl", "  of which flexible (TL)"), ("flex_energy_in_peak_pct", "Flexible energy in peak %"),
                     ("peak_hourly_kw", "Highest hourly load (kW)"), ("occupied_below_20C_h", "Occupied <20C (h)"),
                     ("occupied_above_26C_h", "Occupied >26C (h)"),
                     ("occupied_in_dark_min", "Occupied in the dark (min)"),
                     ("flex_unmet_min", "Missed flexible minutes")]:
        print(f"{label:28s}" + "".join(f"{res[m][k]:22.1f}" for m in modes))
    b = res["baseline"]
    for m in modes[1:]:
        print(f"{m:15s}: energy saving {100 * (1 - res[m]['energy_kwh'] / b['energy_kwh']):5.1f}%, "
              f"cost saving {100 * (1 - res[m]['cost_tl'] / b['cost_tl']):5.1f}% "
              f"({b['cost_tl'] - res[m]['cost_tl']:.0f} TL/week, "
              f"{b['co2_kg'] - res[m]['co2_kg']:.0f} kg CO2/week)")
        print(f"{'':15s}  controlled loads only (without computers): energy "
              f"{100 * (1 - ctrl(res[m], 'energy_kwh', 'plug_energy_kwh') / ctrl(b, 'energy_kwh', 'plug_energy_kwh')):5.1f}%, cost "
              f"{100 * (1 - ctrl(res[m], 'cost_tl', 'plug_cost_tl') / ctrl(b, 'cost_tl', 'plug_cost_tl')):5.1f}%")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "evaluation_full.json").write_text(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
