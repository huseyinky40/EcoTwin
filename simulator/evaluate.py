"""Compare one working week of the office floor without and with EcoTwin.

Both runs use the same seed, so people, weather and windows are identical;
only the controller differs. Results: energy (kWh), cost (TL), waste and
comfort indicators.

Usage: .venv/bin/python -m simulator.evaluate [--days 5] [--seed 42]
Output: ml/outputs/simulation_week.json
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from backend import config as C
from backend.rules import RuleEngine
from simulator.building import Building

OUT = Path(__file__).resolve().parents[1] / "ml" / "outputs"


def run(days: int, seed: int, smart: bool) -> dict:
    b = Building(seed=seed)
    engine = RuleEngine() if smart else None
    kwh = cost = 0.0
    kwh_band = Counter()
    waste_light_empty = waste_ac_window = 0      # room-minutes
    dark_while_occupied = cold_while_occupied = 0
    decisions = []
    commands: dict = {}
    for _ in range(days * 1440):
        b.step(commands)
        band = C.tariff_band(b.hour)
        for rid, room in b.rooms.items():
            e = room.power_kw / 60.0
            kwh += e
            kwh_band[band] += e
            cost += e * C.PRICE[band]
            if room.light and not room.occupied:
                waste_light_empty += 1
            if room.ac and room.window:
                waste_ac_window += 1
            if room.occupied and not room.light and room.daylight < C.DARK_LUX:
                dark_while_occupied += 1
            if room.occupied and room.t_op < C.COMFORT_MIN_C:
                cold_while_occupied += 1
        if engine:
            commands, new = engine.decide([b.telemetry(rid) for rid in b.rooms])
            decisions += new
    return {
        "kwh": kwh, "cost_tl": cost, "kwh_by_band": dict(kwh_band),
        "light_on_in_empty_room_h": waste_light_empty / 60,
        "ac_on_with_window_open_h": waste_ac_window / 60,
        "occupied_dark_minutes": dark_while_occupied,
        "occupied_below_20C_h": cold_while_occupied / 60,
        "n_decisions": len(decisions),
        "decisions_by_rule": dict(Counter(d["rule"] for d in decisions)),
        "example_decisions": decisions[:8],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=5)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    base = run(a.days, a.seed, smart=False)
    smart = run(a.days, a.seed, smart=True)
    res = {
        "days": a.days, "seed": a.seed, "rooms": len(C.ROOMS),
        "baseline": base, "ecotwin": smart,
        "energy_saving_pct": 100 * (1 - smart["kwh"] / base["kwh"]),
        "cost_saving_pct": 100 * (1 - smart["cost_tl"] / base["cost_tl"]),
        "cost_saving_tl": base["cost_tl"] - smart["cost_tl"],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "simulation_week.json").write_text(json.dumps(res, indent=2))

    print(f"{a.days} days, {len(C.ROOMS)} rooms, seed {a.seed}")
    print(f"{'':28s}{'Baseline':>12s}{'EcoTwin':>12s}")
    for key, label in [("kwh", "Energy (kWh)"), ("cost_tl", "Cost (TL)"),
                       ("light_on_in_empty_room_h", "Light on, empty room (h)"),
                       ("ac_on_with_window_open_h", "AC on, window open (h)"),
                       ("occupied_dark_minutes", "Occupied but dark (min)"),
                       ("occupied_below_20C_h", "Occupied below 20 C (h)")]:
        print(f"{label:28s}{base[key]:12.1f}{smart[key]:12.1f}")
    print(f"Energy saving: {res['energy_saving_pct']:.1f}%   Cost saving: "
          f"{res['cost_saving_pct']:.1f}% ({res['cost_saving_tl']:.0f} TL)")
    print("Decisions by rule:", smart["decisions_by_rule"])
    for d in smart["example_decisions"][:5]:
        print(f"  {d['clock']} {d['name']:10s} {d['rule']} {d['action']:8s} - {d['reason']}")


if __name__ == "__main__":
    main()
