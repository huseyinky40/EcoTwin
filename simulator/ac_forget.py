"""Scenario test: how much does the result depend on how often people leave the AC on?

There is no measured value for split-AC offices, so the model uses 10 % and this
script shows 5 % and 15 % next to it. Same set-up as simulator/experiments.py:
test week 4 (November), 10 random buildings (seeds 42-51), baseline vs. rules
only vs. the full EcoTwin system.

Usage : .venv/bin/python -m simulator.ac_forget
Output: ml/outputs/ac_forget.json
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
SHARES = (0.05, 0.10, 0.15)
MODES = ("baseline", "rules_only", "ecotwin_tariff")
TEST_WEEK = 3


def _job(args):
    warnings.filterwarnings("ignore")
    mode, seed, share = args
    return args, run(mode, TEST_WEEK, seed, {"p_forget_ac": share})


def main() -> None:
    jobs = [(m, s, f) for f in SHARES for m in MODES for s in SEEDS]
    with Pool() as pool:
        out = dict(pool.map(_job, jobs))
    res = {"seeds": SEEDS, "test_week": TEST_WEEK + 1, "scenarios": {}}
    print(f"Test week 4 (November), {len(SEEDS)} buildings, mean ± sd")
    print(f"{'AC left on':>10s} {'mode':>15s} {'energy %':>12s} {'cost % (bill)':>14s} "
          f"{'cost % (ctrl)':>14s} {'TL/week':>8s} {'cold h':>7s}")
    for f in SHARES:
        base = {s: out[("baseline", s, f)] for s in SEEDS}
        sc = {"baseline_kwh": float(np.mean([b["energy_kwh"] for b in base.values()])),
              "baseline_cold_h": float(np.mean([b["occupied_below_20C_h"] for b in base.values()]))}
        print(f"{f:10.0%} {'baseline':>15s} {'':>12s} {'':>14s} {'':>14s} {'':>8s} {sc['baseline_cold_h']:7.1f}")
        for m in MODES[1:]:
            r = {s: out[(m, s, f)] for s in SEEDS}
            e = [100 * (1 - r[s]["energy_kwh"] / base[s]["energy_kwh"]) for s in SEEDS]
            c = [100 * (1 - r[s]["cost_tl"] / base[s]["cost_tl"]) for s in SEEDS]
            cc = [100 * (1 - (r[s]["cost_tl"] - r[s]["plug_cost_tl"]) / (base[s]["cost_tl"] - base[s]["plug_cost_tl"]))
                  for s in SEEDS]
            tl = [base[s]["cost_tl"] - r[s]["cost_tl"] for s in SEEDS]
            cold = float(np.mean([r[s]["occupied_below_20C_h"] for s in SEEDS]))
            sc[m] = {"energy_pct": [float(np.mean(e)), float(np.std(e, ddof=1))],
                     "cost_pct": [float(np.mean(c)), float(np.std(c, ddof=1))],
                     "controlled_cost_pct": [float(np.mean(cc)), float(np.std(cc, ddof=1))],
                     "tl_per_week": float(np.mean(tl)), "cold_h": cold}
            print(f"{'':10s} {m:>15s} {np.mean(e):6.1f} ± {np.std(e, ddof=1):3.1f} {np.mean(c):8.1f} ± {np.std(c, ddof=1):3.1f} "
                  f"{np.mean(cc):8.1f} ± {np.std(cc, ddof=1):3.1f} {np.mean(tl):8.0f} {cold:7.1f}")
        res["scenarios"][f"{f:.2f}"] = sc
    (ROOT / "ml" / "outputs" / "ac_forget.json").write_text(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
