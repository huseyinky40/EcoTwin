"""Final experiments: are the EcoTwin savings robust?

The test week (week 4) is simulated for 10 different random buildings (seeds).
Each seed gives other people, arrival times, lunches, meetings, windows and
forgetful occupants. The AI models were trained only on weeks 1-2 of seed 42,
so seeds 43-51 are buildings the models have never seen.

Scenarios (cumulative, to show what each part adds):
  baseline       : no EcoTwin
  rules_only     : rules R1-R3 (vacancy, daylight, window)
  ecotwin        : rules + AI pre-heating + AI occupancy second opinion
  ecotwin_tariff : as ecotwin + daily tariff plan for the flexible loads
  ecotwin_tariff_no2nd : ecotwin_tariff without the second opinion (ablation)

Results: mean, standard deviation, min and max over the seeds, and a yearly
estimate (50 working weeks, November-like weather - a rough upper estimate,
because less heating is needed in spring and autumn).

Usage: .venv/bin/python -m simulator.experiments
Output: ml/outputs/experiments.json
"""

from __future__ import annotations

import json
import warnings
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from simulator.evaluate_full import run

ROOT = Path(__file__).resolve().parents[1]
SEEDS = list(range(42, 52))
MODES = ("baseline", "rules_only", "ecotwin", "ecotwin_tariff", "ecotwin_tariff_no2nd")
TEST_WEEK = 3            # 0-based index -> week 4
WEEKS_PER_YEAR = 50
KEYS = ("energy_kwh", "cost_tl", "plug_energy_kwh", "plug_cost_tl", "co2_kg", "peak_hourly_kw", "occupied_below_20C_h", "occupied_above_26C_h",
        "occupied_in_dark_min", "flex_unmet_min")


def _job(args: tuple[str, int]) -> tuple[str, int, dict]:
    warnings.filterwarnings("ignore")
    mode, seed = args
    return mode, seed, run(mode, TEST_WEEK, seed)


def stats(values: list[float]) -> dict:
    a = np.array(values, dtype=float)
    return {"mean": float(a.mean()), "sd": float(a.std(ddof=1)), "min": float(a.min()), "max": float(a.max())}


def main() -> None:
    with Pool() as pool:
        out = pool.map(_job, [(m, s) for m in MODES for s in SEEDS])
    raw = {m: {s: r for mm, s, r in out if mm == m} for m in MODES}

    res = {"seeds": SEEDS, "test_week": TEST_WEEK + 1, "weeks_per_year": WEEKS_PER_YEAR,
           "absolute": {}, "savings": {}, "yearly": {}, "raw": {m: {str(s): v for s, v in d.items()} for m, d in raw.items()}}
    for m in MODES:
        res["absolute"][m] = {k: stats([raw[m][s][k] for s in SEEDS]) for k in KEYS}
    base = raw["baseline"]
    for m in MODES[1:]:
        e = [100 * (1 - raw[m][s]["energy_kwh"] / base[s]["energy_kwh"]) for s in SEEDS]
        c = [100 * (1 - raw[m][s]["cost_tl"] / base[s]["cost_tl"]) for s in SEEDS]
        tl = [base[s]["cost_tl"] - raw[m][s]["cost_tl"] for s in SEEDS]
        # same, counting only the loads EcoTwin controls (computers left out)
        ec = [100 * (1 - (raw[m][s]["energy_kwh"] - raw[m][s]["plug_energy_kwh"])
                     / (base[s]["energy_kwh"] - base[s]["plug_energy_kwh"])) for s in SEEDS]
        cc = [100 * (1 - (raw[m][s]["cost_tl"] - raw[m][s]["plug_cost_tl"])
                     / (base[s]["cost_tl"] - base[s]["plug_cost_tl"])) for s in SEEDS]
        kwh = [base[s]["energy_kwh"] - raw[m][s]["energy_kwh"] for s in SEEDS]
        co2 = [base[s]["co2_kg"] - raw[m][s]["co2_kg"] for s in SEEDS]
        res["savings"][m] = {"energy_pct": stats(e), "cost_pct": stats(c),
                             "controlled_energy_pct": stats(ec), "controlled_cost_pct": stats(cc),
                             "tl_per_week": stats(tl),
                             "kwh_per_week": stats(kwh), "co2_kg_per_week": stats(co2),
                             "seeds_with_cost_saving": int(sum(x > 0 for x in tl))}
        res["yearly"][m] = {"kwh": WEEKS_PER_YEAR * float(np.mean(kwh)),
                            "tl": WEEKS_PER_YEAR * float(np.mean(tl)),
                            "co2_t": WEEKS_PER_YEAR * float(np.mean(co2)) / 1000}

    def ms(d: dict, f: str = ".1f") -> str:
        return f"{d['mean']:{f}} ± {d['sd']:{f}}"

    print(f"Test week 4, {len(SEEDS)} random buildings (seeds {SEEDS[0]}-{SEEDS[-1]}), mean ± sd")
    print(f"{'':26s}" + "".join(f"{m:>24s}" for m in MODES))
    for k, label in [("energy_kwh", "Energy (kWh/week)"), ("cost_tl", "Cost (TL/week)"),
                     ("co2_kg", "CO2 (kg/week)"), ("peak_hourly_kw", "Highest hourly load (kW)"),
                     ("occupied_below_20C_h", "Occupied <20C (h)"), ("occupied_above_26C_h", "Occupied >26C (h)"),
                     ("occupied_in_dark_min", "Occupied in dark (min)"), ("flex_unmet_min", "Missed flex minutes")]:
        print(f"{label:26s}" + "".join(f"{ms(res['absolute'][m][k]):>24s}" for m in MODES))
    print()
    for m in MODES[1:]:
        s = res["savings"][m]
        y = res["yearly"][m]
        print(f"{m:21s} energy {ms(s['energy_pct'])}%  cost {ms(s['cost_pct'])}% "
              f"(min {s['cost_pct']['min']:.1f}%, {s['seeds_with_cost_saving']}/{len(SEEDS)} seeds save)  "
              f"-> per year ~{y['kwh']:,.0f} kWh, {y['tl']:,.0f} TL, {y['co2_t']:.1f} t CO2")
        print(f"{'':21s} controlled loads only: energy {ms(s['controlled_energy_pct'])}%  cost {ms(s['controlled_cost_pct'])}%")
    (ROOT / "ml" / "outputs" / "experiments.json").write_text(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
