"""Which information do the three EcoTwin AI models rely on?

Method: permutation importance on the test week (week 4, never seen in training).
One piece of information (a feature, or a group such as sine+cosine of the time
of day) is shuffled between the test rows, so the model can no longer use it.
The more the model's score drops, the more the model relies on that information.
Repeated 10 times; the mean and standard deviation of the drop are reported.

Models (the same files the live system loads from backend/models/):
  * AI pre-heating        : "will this room be used within 90 min?"   score: ROC AUC
  * AI second opinion     : "still occupied although no motion?"      score: ROC AUC
                            (moments with 15+ min without motion during working
                             hours 08-19; nights are trivially empty)
  * 24-hour energy forecast: hourly building energy                    score: RMSE
                            (one hour ahead with the real past values)

Usage : .venv/bin/python -I ml/feature_importance.py
Output: ml/outputs/feature_importance.json, ml/outputs/figures/feature_importance.pdf/.png
"""

from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend import config as C                                    # noqa: E402
from backend import ai_preheat, forecast, occupancy_ai              # noqa: E402
from backend.train_forecast import simulate_hourly                  # noqa: E402
from simulator.building import Building                             # noqa: E402

warnings.filterwarnings("ignore")
MODELS = ROOT / "backend" / "models"
WEEK = 7 * 1440
REPEATS = 10

# feature groups: label -> column indices
PREHEAT_GROUPS = {
    "Time of day": [0, 1], "Day of week / weekend": [2, 3], "Meeting room or office": [4],
    "Minutes since last motion": [5], "Motion in the last 15 min": [6],
    "Room used at this time yesterday": [7], "Room used at this time last week": [8],
}
# (motion in the last 15 min is left out: the tested moments have none by definition)
OCC_GROUPS = {
    "Minutes since last motion": [0], "Motion in the last 30 min": [2], "Motion in the last 60 min": [3],
    "Humidity change (15/30 min)": [4, 5], "Time of day": [6, 7], "Meeting room or office": [8],
}
FC_GROUPS = {
    "Hour of day": [0], "Day of week / weekend": [1, 2], "Same hour yesterday": [3],
    "Same hour last week": [4], "Yesterday's average": [5],
}


def permutation(score, X: np.ndarray, groups: dict, higher_is_better: bool) -> dict:
    """Mean/sd of the score loss when each group of columns is shuffled."""
    rng = np.random.default_rng(42)
    base = score(X)
    out = {}
    for label, cols in groups.items():
        losses = []
        for _ in range(REPEATS):
            Xp = X.copy()
            idx = rng.permutation(len(X))
            Xp[:, cols] = X[idx][:, cols]            # shuffle the group together
            s = score(Xp)
            losses.append(base - s if higher_is_better else s - base)
        out[label] = {"mean": float(np.mean(losses)), "sd": float(np.std(losses))}
    return {"base_score": float(base), "loss": out}


def preheat() -> dict:
    model = joblib.load(ROOT / C.PREHEAT_MODEL)              # our own locally trained model (trusted)
    b = Building(seed=C.SIM_SEED)
    days = 28
    motion = {r: np.zeros(days * 1440 + 1, dtype=np.int8) for r in b.rooms}
    for _ in range(days * 1440):
        b.step()
        for rid, r in b.rooms.items():
            motion[rid][b.minute] = int(r.motion)
    X, y = ai_preheat.build_dataset(motion, start=3 * WEEK, step=5)
    return permutation(lambda Z: roc_auc_score(y, model.predict_proba(Z)[:, 1]), X, PREHEAT_GROUPS, True)


def second_opinion() -> dict:
    model = joblib.load(MODELS / "occupancy_model.joblib")   # our own locally trained model (trusted)
    b = Building(seed=C.SIM_SEED)
    n = 4 * WEEK + 1
    motion = {r: np.zeros(n, dtype=np.int8) for r in b.rooms}
    rh = {r: np.zeros(n) for r in b.rooms}
    occ = {r: np.zeros(n, dtype=np.int8) for r in b.rooms}
    for _ in range(4 * WEEK):
        b.step()
        for rid, room in b.rooms.items():
            motion[rid][b.minute], rh[rid][b.minute], occ[rid][b.minute] = room.motion, room.rh, room.occupied
    X, y = occupancy_ai.build_dataset(motion, rh, occ, 3 * WEEK, 4 * WEEK, min_idle=15)
    tod = np.arctan2(X[:, 6], X[:, 7]) % (2 * np.pi) / (2 * np.pi) * 1440   # back from sin/cos
    work = (tod >= 8 * 60) & (tod < 19 * 60)
    X, y = X[work], y[work]
    return permutation(lambda Z: roc_auc_score(y, model.predict_proba(Z)[:, 1]), X, OCC_GROUPS, True)


def energy_forecast() -> dict:
    bundle = joblib.load(MODELS / "forecast_model.joblib")   # our own locally trained model (trusted)
    hourly = simulate_hourly(4)
    hist = {h: float(v) for h, v in enumerate(hourly)}
    hours = range(3 * 7 * 24, 4 * 7 * 24)
    X = np.array([forecast.features(hist, h, bundle["profile"]) for h in hours], dtype=float)
    y = hourly[3 * 7 * 24:]
    return permutation(lambda Z: float(np.sqrt(np.mean((bundle["model"].predict(Z) - y) ** 2))), X, FC_GROUPS, False)


def figure(res: dict) -> None:
    BLUE, INK2, GRIDC = "#2a78d6", "#52514e", "#e4e3df"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.edgecolor": INK2, "savefig.bbox": "tight",
                         "savefig.dpi": 200})
    panels = [("preheat", "AI pre-heating\n(will the room be used in 90 min?)", "Drop in ROC AUC (points)", 100),
              ("second_opinion", "AI second opinion, working hours\n(still occupied without motion?)", "Drop in ROC AUC (points)", 100),
              ("forecast", "24-hour energy forecast", "Increase in error, RMSE (%)", None)]
    fig, axes = plt.subplots(1, 3, figsize=(10.5, 2.9))
    for ax, (key, title, xlabel, scale) in zip(axes, panels):
        r = res[key]
        items = sorted(r["loss"].items(), key=lambda kv: kv[1]["mean"])
        f = scale if scale else 100 / r["base_score"]        # RMSE -> % of the normal error
        vals = [max(0.0, v["mean"] * f) for _, v in items]
        errs = [v["sd"] * f for _, v in items]
        ax.barh([k for k, _ in items], vals, xerr=errs, color=BLUE, height=0.6,
                error_kw={"ecolor": INK2, "lw": 0.8, "capsize": 2})
        ax.set_title(title, fontsize=8.5)
        ax.set_xlabel(xlabel)
        ax.grid(axis="x", color=GRIDC)
        ax.set_axisbelow(True)
    fig.text(0.5, -0.04, "Longer bar = the model gets worse when this information is hidden (shuffled) "
             "= the model relies on it more. Test week 4, 10 repeats (error bar = sd).",
             ha="center", fontsize=7.5, color=INK2)
    fig.tight_layout()
    (ROOT / "ml" / "outputs" / "figures").mkdir(exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(ROOT / "ml" / "outputs" / "figures" / f"feature_importance.{ext}")


def main() -> None:
    res = {"method": "permutation importance on test week 4, 10 repeats",
           "preheat": preheat(), "second_opinion": second_opinion(), "forecast": energy_forecast()}
    (ROOT / "ml" / "outputs" / "feature_importance.json").write_text(json.dumps(res, indent=2))
    for key, unit in [("preheat", "AUC"), ("second_opinion", "AUC"), ("forecast", "RMSE kWh")]:
        r = res[key]
        print(f"\n{key} (normal score: {unit} {r['base_score']:.3f})")
        for k, v in sorted(r["loss"].items(), key=lambda kv: -kv[1]["mean"]):
            print(f"  {k:34s} {v['mean']:+.4f} ± {v['sd']:.4f}")
    figure(res)


if __name__ == "__main__":
    main()
