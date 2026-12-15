"""Season test: EcoTwin savings in every month of the year, and a yearly estimate.

Each month uses the Istanbul weather of that month (simulator/climate.json):
MGM 1950-2025 mean, mean daily maximum and minimum temperature, and the PVGIS
sunlight of the real days of a typical year. Baseline vs. rules only vs. the
full EcoTwin system, test week 4, 10 random buildings (seeds 42-51) per month.
The AC heats and cools (automatic mode).

Limits (stated in the report):
  * The AI models were trained on November data.

Yearly estimate = sum over months of (weekly saving x working weeks in the month),
with 50 working weeks per year spread evenly over the 12 months.

Usage : .venv/bin/python -m simulator.seasons
Output: ml/outputs/seasons.json, ml/outputs/figures/seasons.pdf/.png
"""

from __future__ import annotations

import json
import warnings
from multiprocessing import Pool
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from simulator.building import CLIMATE
from simulator.evaluate_full import run

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "ml" / "outputs"
SEEDS = list(range(42, 52))
# MGM, Istanbul, monthly mean temperature (C), measurement period 1950-2025
MONTH_T = {mo: CLIMATE[str(i + 1)]["t_mean"] for i, mo in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])}
MONTH_NO = {mo: i + 1 for i, mo in enumerate(MONTH_T)}
WEEKS_PER_MONTH = 50 / 12


def _job(args):
    warnings.filterwarnings("ignore")
    mode, seed, month = args
    return args, run(mode, 3, seed, {"month": MONTH_NO[month]})


def main() -> None:
    jobs = [(m, s, mo) for mo in MONTH_T for m in ("baseline", "rules_only", "ecotwin_tariff") for s in SEEDS]
    with Pool() as pool:
        out = pool.map(_job, jobs)
    r = {(a[0], a[1], a[2]): v for a, v in out}
    res = {"seeds": SEEDS, "source": "MGM Istanbul temperature 1950-2025 + PVGIS TMY sunlight",
           "months": {}, "year": {}}
    tot = {"rules_kwh": 0.0, "base_kwh": 0.0, "base_tl": 0.0, "kwh": 0.0, "tl": 0.0, "co2_kg": 0.0, "plug_kwh": 0.0, "plug_tl": 0.0}
    for mo, t in MONTH_T.items():
        b = {k: np.mean([r[("baseline", s, mo)][k] for s in SEEDS]) for k in ("energy_kwh", "cost_tl", "co2_kg", "occupied_below_20C_h", "occupied_above_26C_h", "plug_energy_kwh", "plug_cost_tl")}
        e = {k: np.mean([r[("ecotwin_tariff", s, mo)][k] for s in SEEDS]) for k in ("energy_kwh", "cost_tl", "co2_kg", "occupied_below_20C_h", "occupied_above_26C_h")}
        ru = {k: np.mean([r[("rules_only", s, mo)][k] for s in SEEDS]) for k in ("energy_kwh", "cost_tl", "occupied_below_20C_h", "occupied_above_26C_h")}
        res["months"][mo] = {
            "t_out_mean": t, "baseline_kwh": float(b["energy_kwh"]), "ecotwin_kwh": float(e["energy_kwh"]),
            "baseline_tl": float(b["cost_tl"]), "ecotwin_tl": float(e["cost_tl"]),
            "energy_saving_pct": float(100 * (1 - e["energy_kwh"] / b["energy_kwh"])),
            "cost_saving_pct": float(100 * (1 - e["cost_tl"] / b["cost_tl"])),
            "tl_saved_per_week": float(b["cost_tl"] - e["cost_tl"]),
            "cold_h_baseline": float(b["occupied_below_20C_h"]), "cold_h_ecotwin": float(e["occupied_below_20C_h"]),
            "hot_h_baseline": float(b["occupied_above_26C_h"]), "hot_h_ecotwin": float(e["occupied_above_26C_h"]),
            "rules_kwh": float(ru["energy_kwh"]), "rules_tl": float(ru["cost_tl"]),
            "rules_energy_saving_pct": float(100 * (1 - ru["energy_kwh"] / b["energy_kwh"])),
            "cold_h_rules": float(ru["occupied_below_20C_h"]), "hot_h_rules": float(ru["occupied_above_26C_h"]),
        }
        tot["base_kwh"] += WEEKS_PER_MONTH * b["energy_kwh"]
        tot["base_tl"] += WEEKS_PER_MONTH * b["cost_tl"]
        tot["rules_kwh"] += WEEKS_PER_MONTH * (b["energy_kwh"] - ru["energy_kwh"])
        tot["plug_kwh"] += WEEKS_PER_MONTH * b["plug_energy_kwh"]   # same in both modes
        tot["plug_tl"] += WEEKS_PER_MONTH * b["plug_cost_tl"]
        tot["kwh"] += WEEKS_PER_MONTH * (b["energy_kwh"] - e["energy_kwh"])
        tot["tl"] += WEEKS_PER_MONTH * (b["cost_tl"] - e["cost_tl"])
        tot["co2_kg"] += WEEKS_PER_MONTH * (b["co2_kg"] - e["co2_kg"])
    res["year"] = {"baseline_kwh": float(tot["base_kwh"]), "baseline_tl": float(tot["base_tl"]),
                   "kwh_saved": float(tot["kwh"]), "tl_saved": float(tot["tl"]), "co2_t_saved": float(tot["co2_kg"] / 1000),
                   "energy_saving_pct": float(100 * tot["kwh"] / tot["base_kwh"]),
                   "cost_saving_pct": float(100 * tot["tl"] / tot["base_tl"]),
                   "baseline_computers_kwh": float(tot["plug_kwh"]),
                   "rules_kwh_saved": float(tot["rules_kwh"]),
                   "rules_energy_saving_pct": float(100 * tot["rules_kwh"] / tot["base_kwh"]),
                   "controlled_energy_saving_pct": float(100 * tot["kwh"] / (tot["base_kwh"] - tot["plug_kwh"])),
                   "controlled_cost_saving_pct": float(100 * tot["tl"] / (tot["base_tl"] - tot["plug_tl"]))}
    (OUT / "seasons.json").write_text(json.dumps(res, indent=2))

    print(f"{'month':>5s} {'T out':>6s} {'base kWh':>9s} {'energy % rules/Eco':>19s} {'cost % Eco':>11s} {'TL/week':>8s} "
          f"{'cold h base/rules/Eco':>22s} {'hot h base/rules/Eco':>21s}")
    for mo, m in res["months"].items():
        print(f"{mo:>5s} {m['t_out_mean']:6.1f} {m['baseline_kwh']:9.1f} {m['rules_energy_saving_pct']:10.1f}/{m['energy_saving_pct']:<8.1f} "
              f"{m['cost_saving_pct']:11.1f} {m['tl_saved_per_week']:8.0f} "
              f"{m['cold_h_baseline']:10.1f}/{m['cold_h_rules']:.1f}/{m['cold_h_ecotwin']:<6.1f} "
              f"{m['hot_h_baseline']:9.1f}/{m['hot_h_rules']:.1f}/{m['hot_h_ecotwin']:.1f}")
    y = res["year"]
    print(f"\nYear (50 working weeks): saves {y['kwh_saved']:,.0f} kWh ({y['energy_saving_pct']:.1f}%), "
          f"{y['tl_saved']:,.0f} TL ({y['cost_saving_pct']:.1f}%), {y['co2_t_saved']:.2f} t CO2")
    print(f"  rules only: saves {y['rules_kwh_saved']:,.0f} kWh ({y['rules_energy_saving_pct']:.1f}%)")
    cold = {k: sum(m[f"cold_h_{k}"] + m[f"hot_h_{k}"] for m in res["months"].values()) * WEEKS_PER_MONTH
            for k in ("baseline", "rules", "ecotwin")}
    res["year"]["uncomfortable_h"] = cold
    (OUT / "seasons.json").write_text(json.dumps(res, indent=2))
    print("  occupied hours outside 20-26 C per year (all rooms): "
          + ", ".join(f"{k} {v:,.0f}" for k, v in cold.items()))
    print(f"  controlled loads only (without computers): energy {y['controlled_energy_saving_pct']:.1f}%, "
          f"cost {y['controlled_cost_saving_pct']:.1f}%")
    figure(res)


def figure(res: dict) -> None:
    BLUE, ORANGE, INK2, GRIDC = "#2a78d6", "#eb6834", "#52514e", "#e4e3df"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.grid": True, "grid.color": GRIDC,
                         "axes.edgecolor": INK2, "savefig.bbox": "tight", "savefig.dpi": 200})
    months = list(res["months"])
    x = np.arange(len(months))
    fig, ax = plt.subplots(figsize=(6.5, 2.6))
    ax.bar(x - 0.2, [res["months"][m]["baseline_tl"] for m in months], 0.4, color="#b9b8b3", label="Baseline")
    ax.bar(x + 0.2, [res["months"][m]["ecotwin_tl"] for m in months], 0.4, color=BLUE, label="EcoTwin (full system)")
    ax.set_xticks(x, months)
    ax.set_ylabel("Cost per working week (TL)")
    ax2 = ax.twinx()
    ax2.plot(x, [res["months"][m]["cost_saving_pct"] for m in months], "o-", color=ORANGE, ms=3, label="Cost saving (%)")
    ax2.set_ylabel("Cost saving (%)", color=ORANGE)
    ax2.set_ylim(0, None)
    ax2.spines["right"].set_visible(True)
    ax2.grid(False)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 1.18))
    (OUT / "figures").mkdir(exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(OUT / "figures" / f"seasons.{ext}")

    # comfort vs energy: rules only and EcoTwin per month
    GREY = "#b9b8b3"
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(8, 2.6))
    for key, col, lab in (("baseline", GREY, "Baseline"), ("rules", ORANGE, "Rules only"), ("ecotwin", BLUE, "EcoTwin")):
        a1.plot(x, [res["months"][m][f"cold_h_{key}"] + res["months"][m][f"hot_h_{key}"] for m in months],
                "o-", color=col, ms=3, label=lab)
    a1.set_xticks(x, [m[0] for m in months])
    a1.set_ylabel("Occupied hours outside 20-26 °C\n(per week, 10 rooms)")
    a1.legend(frameon=False)
    a2.plot(x, [res["months"][m]["rules_energy_saving_pct"] for m in months], "o-", color=ORANGE, ms=3, label="Rules only")
    a2.plot(x, [res["months"][m]["energy_saving_pct"] for m in months], "o-", color=BLUE, ms=3, label="EcoTwin")
    a2.axhline(0, color=INK2, lw=0.8)
    a2.set_xticks(x, [m[0] for m in months])
    a2.set_ylabel("Energy saving vs baseline (%)")
    a2.legend(frameon=False)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(OUT / "figures" / f"seasons_comfort.{ext}")


if __name__ == "__main__":
    main()
