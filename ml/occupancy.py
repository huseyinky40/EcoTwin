"""EcoTwin - preliminary experiment 2: room occupancy detection.

Dataset : UCI Occupancy Detection (Candanedo & Feldheim, 2016).
          Training set + two independent test sets recorded on other days
          (Test 1: office door mostly closed, Test 2: door mostly open).
Task    : classify a 1-minute sensor snapshot as occupied (1) / empty (0).
Question: can the cheap sensors in the EcoTwin mock-up (temperature,
          humidity, light - no CO2 sensor) detect occupancy as well as a
          full sensor set that includes CO2?
Models  : Logistic Regression, Random Forest, LightGBM.

Outputs : ml/outputs/occupancy_metrics.json
          ml/outputs/figures/occ_*.pdf (+ .png previews)

Usage   : .venv/bin/python -I ml/occupancy.py
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "occupancy_detection"
OUT = ROOT / "ml" / "outputs"
FIG = ROOT / "ml" / "outputs" / "figures"
SEED = 42

BLUE, ORANGE = "#2a78d6", "#eb6834"
INK, INK2, GRID, SHADE = "#0b0b0b", "#52514e", "#e4e3df", "#cde2fb"
plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "axes.edgecolor": INK2,
    "axes.labelcolor": INK,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 0.6,
    "xtick.color": INK2,
    "ytick.color": INK2,
    "legend.frameon": False,
    "lines.linewidth": 1.6,
    "savefig.bbox": "tight",
    "savefig.dpi": 200,
})

FEATURE_SETS = {
    "All sensors (T, RH, Light, CO2)": ["Temperature", "Humidity", "Light", "CO2", "HumidityRatio"],
    "EcoTwin hardware (T, RH, Light)": ["Temperature", "Humidity", "Light"],
    "No light sensor (T, RH, CO2)": ["Temperature", "Humidity", "CO2"],
    "Climate only (T, RH)": ["Temperature", "Humidity"],
}


def save(fig: plt.Figure, name: str) -> None:
    fig.savefig(FIG / f"{name}.pdf")
    fig.savefig(FIG / f"{name}.png")
    plt.close(fig)


def load(name: str) -> pd.DataFrame:
    df = pd.read_csv(RAW / name, index_col=0)
    df["date"] = pd.to_datetime(df["date"])
    return df.set_index("date").sort_index()


def make_models() -> dict:
    return {
        "Logistic Regression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)),
        "Random Forest": RandomForestClassifier(n_estimators=300, n_jobs=-1, random_state=SEED),
        "LightGBM": LGBMClassifier(n_estimators=300, learning_rate=0.05, random_state=SEED, verbose=-1),
    }


def fig_signals(df: pd.DataFrame) -> None:
    """Light and CO2 over three days with occupied periods shaded."""
    d = df.loc[df.index.min(): df.index.min() + pd.Timedelta(days=3)]
    fig, axes = plt.subplots(2, 1, figsize=(6.2, 3.6), sharex=True)
    occ = d["Occupancy"].to_numpy()
    edges = np.flatnonzero(np.diff(np.r_[0, occ, 0]))
    for ax, col, label in ((axes[0], "Light", "Light (lux)"), (axes[1], "CO2", "CO$_2$ (ppm)")):
        for start, stop in zip(edges[::2], edges[1::2]):
            ax.axvspan(d.index[start], d.index[min(stop, len(d) - 1)], color=SHADE, lw=0)
        ax.plot(d.index, d[col], color=BLUE)
        ax.set_ylabel(label)
        ax.set_ylim(bottom=0)
    axes[0].text(0.99, 0.92, "Shaded = room occupied", transform=axes[0].transAxes,
                 ha="right", va="top", fontsize=8, color=INK2)
    axes[1].xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d %b\n%H:%M"))
    save(fig, "occ_signals")


def fig_feature_sets(acc: dict[str, dict[str, float]], model: str) -> None:
    labels = list(FEATURE_SETS)
    t1 = [acc[l]["Test 1"] * 100 for l in labels]
    t2 = [acc[l]["Test 2"] * 100 for l in labels]
    y = np.arange(len(labels))
    fig, ax = plt.subplots(figsize=(6.2, 3.0))
    h = 0.36
    ax.barh(y + h / 2 + 0.01, t1, height=h, color=BLUE, label="Test 1 (door closed)")
    ax.barh(y - h / 2 - 0.01, t2, height=h, color=ORANGE, label="Test 2 (door open)")
    for yi, a, b in zip(y, t1, t2):
        ax.text(a + 0.4, yi + h / 2, f"{a:.1f}", va="center", fontsize=7.5, color=INK)
        ax.text(b + 0.4, yi - h / 2, f"{b:.1f}", va="center", fontsize=7.5, color=INK)
    ax.set_yticks(y, labels)
    ax.invert_yaxis()
    lo = min(t1 + t2)
    ax.set_xlim(max(0, np.floor(lo / 10) * 10 - 5), 104)
    ax.set_xlabel(f"Accuracy (%) - {model}")
    ax.grid(axis="y", visible=False)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2)
    save(fig, "occ_feature_sets")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)

    train = load("datatraining.txt")
    tests = {"Test 1": load("datatest.txt"), "Test 2": load("datatest2.txt")}

    results: dict = {}
    for fs_name, cols in FEATURE_SETS.items():
        for m_name, model in make_models().items():
            model.fit(train[cols], train["Occupancy"])
            res = {}
            for t_name, t in tests.items():
                pred = model.predict(t[cols])
                res[t_name] = {
                    "accuracy": float(accuracy_score(t["Occupancy"], pred)),
                    "f1": float(f1_score(t["Occupancy"], pred)),
                    "confusion": confusion_matrix(t["Occupancy"], pred).tolist(),
                }
            results.setdefault(fs_name, {})[m_name] = res

    # Model with the best mean accuracy over both test sets on the EcoTwin feature set.
    eco = "EcoTwin hardware (T, RH, Light)"
    best_model = max(results[eco], key=lambda m: np.mean(
        [results[eco][m][t]["accuracy"] for t in tests]))
    acc_best = {fs: {t: results[fs][best_model][t]["accuracy"] for t in tests} for fs in FEATURE_SETS}

    summary = {
        "dataset": "UCI Occupancy Detection (id 357)",
        "n_train": int(len(train)),
        "n_test": {k: int(len(v)) for k, v in tests.items()},
        "occupied_share": {
            "train": float(train["Occupancy"].mean()),
            **{k: float(v["Occupancy"].mean()) for k, v in tests.items()},
        },
        "feature_sets": FEATURE_SETS,
        "best_model_on_ecotwin_set": best_model,
        "results": results,
    }
    (OUT / "occupancy_metrics.json").write_text(json.dumps(summary, indent=2))

    fig_signals(train)
    fig_feature_sets(acc_best, best_model)

    print(f"Train {len(train)} | Test1 {len(tests['Test 1'])} | Test2 {len(tests['Test 2'])}")
    print(f"{'Feature set':34s} {'Model':20s} {'Acc T1':>7s} {'F1 T1':>6s} {'Acc T2':>7s} {'F1 T2':>6s}")
    for fs, by_model in results.items():
        for m, r in by_model.items():
            print(f"{fs:34s} {m:20s} {r['Test 1']['accuracy']*100:7.2f} {r['Test 1']['f1']:6.3f} "
                  f"{r['Test 2']['accuracy']*100:7.2f} {r['Test 2']['f1']:6.3f}")
    print(f"Best model on EcoTwin set: {best_model}")


if __name__ == "__main__":
    main()
