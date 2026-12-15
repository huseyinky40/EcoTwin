"""Sensitivity analysis: how do the chosen settings change savings and comfort?

One setting is changed at a time; all others keep their default values
(backend/config.py). Full EcoTwin system (rules + AI + tariff plan), test week 4,
5 random buildings (seeds 42-46) per value.

Settings:
  vacancy     : minutes without motion before lights go off   (default 15)
  ac_vacancy  : minutes without motion before the AC goes off  (default 40)
  preheat_p   : AI probability needed to start pre-heating      (default 0.8)
  occupied_p  : AI probability needed to keep a "still" room on (default 0.5)

Usage : .venv/bin/python -m simulator.sensitivity
Output: ml/outputs/sensitivity.json, ml/outputs/figures/sensitivity.pdf/.png
"""

from __future__ import annotations

import json
import math
import warnings
from multiprocessing import Pool
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from backend import config as C
from simulator.evaluate_full import run

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "ml" / "outputs"
SEEDS = list(range(42, 47))
GRID = {
    "vacancy": [5, 10, 15, 20, 30],
    "ac_vacancy": [20, 30, 40, 60, 90],
    "preheat_p": [0.5, 0.6, 0.7, 0.8, 0.9, 0.95],
    "occupied_p": [0.3, 0.5, 0.7, 0.9],
}
DEFAULT = {"vacancy": C.VACANCY_MIN, "ac_vacancy": C.AC_VACANCY_MIN,
           "preheat_p": C.PREHEAT_P, "occupied_p": C.OCCUPIED_P}
LABEL = {"vacancy": "Light-off delay (min)", "ac_vacancy": "AC-off delay (min)",
         "preheat_p": "Pre-heating threshold (p)", "occupied_p": "Second-opinion threshold (p)"}


def _job(args):
    warnings.filterwarnings("ignore")
    mode, seed, name, value = args
    return args, run(mode, 3, seed, {name: value} if name else None)


def main() -> None:
    jobs = [("baseline", s, None, None) for s in SEEDS]
    jobs += [("ecotwin_tariff", s, n, v) for n, vals in GRID.items() for v in vals for s in SEEDS]
    with Pool() as pool:
        out = pool.map(_job, jobs)
    base = {a[1]: r for a, r in out if a[0] == "baseline"}
    res = {"seeds": SEEDS, "default": DEFAULT, "baseline_mean": {
        k: float(np.mean([base[s][k] for s in SEEDS])) for k in ("energy_kwh", "cost_tl", "occupied_below_20C_h", "occupied_in_dark_min")},
        "settings": {}}
    for name, vals in GRID.items():
        rows = []
        for v in vals:
            rr = {a[1]: r for a, r in out if a[2] == name and a[3] == v}
            rows.append({
                "value": v,
                "energy_saving_pct": float(np.mean([100 * (1 - rr[s]["energy_kwh"] / base[s]["energy_kwh"]) for s in SEEDS])),
                "cost_saving_pct": float(np.mean([100 * (1 - rr[s]["cost_tl"] / base[s]["cost_tl"]) for s in SEEDS])),
                "cold_h": float(np.mean([rr[s]["occupied_below_20C_h"] for s in SEEDS])),
                "dark_min": float(np.mean([rr[s]["occupied_in_dark_min"] for s in SEEDS])),
            })
        res["settings"][name] = rows
    (OUT / "sensitivity.json").write_text(json.dumps(res, indent=2))

    bm = res["baseline_mean"]
    print(f"Baseline (mean of seeds {SEEDS[0]}-{SEEDS[-1]}): cold {bm['occupied_below_20C_h']:.1f} h, dark {bm['occupied_in_dark_min']:.1f} min")
    for name, rows in res["settings"].items():
        print(f"\n{LABEL[name]} (default {DEFAULT[name]})")
        print(f"  {'value':>6s} {'energy %':>9s} {'cost %':>8s} {'cold h':>8s} {'dark min':>9s}")
        for r in rows:
            mark = " <- default" if r["value"] == DEFAULT[name] else ""
            print(f"  {r['value']:>6g} {r['energy_saving_pct']:9.1f} {r['cost_saving_pct']:8.1f} {r['cold_h']:8.1f} {r['dark_min']:9.1f}{mark}")
    figure(res)


def figure(res: dict) -> None:
    """Cost saving (same 10-point scale in every panel) and the comfort measure
    that the setting affects: dark minutes (lights) or cold hours (heating)."""
    BLUE, ORANGE, INK2, GRIDC = "#2a78d6", "#eb6834", "#52514e", "#e4e3df"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.grid": True, "grid.color": GRIDC,
                         "axes.edgecolor": INK2, "savefig.bbox": "tight", "savefig.dpi": 200})
    comfort = {"vacancy": ("dark_min", "Occupied in the dark (min)", "occupied_in_dark_min"),
               "ac_vacancy": ("cold_h", "Occupied below 20 °C (h)", "occupied_below_20C_h"),
               "preheat_p": ("cold_h", "Occupied below 20 °C (h)", "occupied_below_20C_h"),
               "occupied_p": ("dark_min", "Occupied in the dark (min)", "occupied_in_dark_min")}
    # same 10-point cost scale in every panel; comfort axes start at 0 and share one top per measure
    all_cost = [r["cost_saving_pct"] for rows in res["settings"].values() for r in rows]
    cost_lo = 5 * math.floor((sum(all_cost) / len(all_cost) - 5) / 5)
    top = {}
    for name, rows in res["settings"].items():
        key, _, bkey = comfort[name]
        top[key] = max(top.get(key, 0), *(r[key] for r in rows), res["baseline_mean"][bkey])
    fig, axes = plt.subplots(1, 4, figsize=(10, 2.5))
    for ax, (name, rows) in zip(axes, res["settings"].items()):
        key, label, bkey = comfort[name]
        x = [r["value"] for r in rows]
        ax.plot(x, [r["cost_saving_pct"] for r in rows], "o-", color=BLUE, ms=3)
        ax.set_ylim(cost_lo, cost_lo + 10)
        ax.set_xlabel(LABEL[name])
        ax.axvline(res["default"][name], color=INK2, lw=0.8, ls=":")
        ax2 = ax.twinx()
        ax2.plot(x, [r[key] for r in rows], "s--", color=ORANGE, ms=3)
        ax2.axhline(res["baseline_mean"][bkey], color=ORANGE, lw=0.8, alpha=0.4)
        ax2.set_ylim(0, 1.25 * top[key] + 1)
        ax2.set_ylabel(label, color=ORANGE, fontsize=7)
        ax2.spines["right"].set_visible(True)
        ax2.grid(False)
    axes[0].set_ylabel("Cost saving (%)", color=BLUE)
    fig.text(0.5, 1.02, "Blue: cost saving (left axis).  Orange: comfort problem (right axis; faint line = baseline).  "
             "Dotted: default value.", ha="center", fontsize=8, color=INK2)
    fig.tight_layout()
    (OUT / "figures").mkdir(exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(OUT / "figures" / f"sensitivity.{ext}")

if __name__ == "__main__":
    import sys
    if "--figure-only" in sys.argv:       # redraw from ml/outputs/sensitivity.json
        figure(json.loads((OUT / "sensitivity.json").read_text()))
    else:
        main()
