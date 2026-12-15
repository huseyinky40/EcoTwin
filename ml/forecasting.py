"""EcoTwin - preliminary experiment 1: hourly building energy forecasting.

Dataset : UCI Appliances Energy Prediction (Candanedo et al., 2017).
Task    : predict the energy used in hour t (appliances + lights, Wh) using only
          information available at the end of hour t-1 (one-step-ahead forecast).
Split   : chronological, first 80 % train / last 20 % test (no shuffling,
          so the model never sees the future).
Models  : Persistence and Seasonal-naive baselines, Ridge regression,
          Random Forest, LightGBM - each trained on two feature sets:
            A = past energy (lags, rolling stats) + calendar
            B = A + previous-hour room/weather sensor readings
          Comparing A and B shows the effect of seasonal covariate shift
          (the test period is warmer than anything seen in training).
Metrics : MAE, RMSE, CV(RMSE), NMBE (ASHRAE Guideline 14 style) and R^2.

Outputs : ml/outputs/forecasting_metrics.json
          ml/outputs/figures/fc_*.pdf (+ .png previews)

Usage   : .venv/bin/python -I ml/forecasting.py
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
import matplotlib.dates

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "raw" / "appliances_energy" / "energydata_complete.csv"
OUT = ROOT / "ml" / "outputs"
FIG = ROOT / "ml" / "outputs" / "figures"
SEED = 42

# --- chart style (validated palette, print-friendly) ----------------------
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"
plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "axes.edgecolor": INK2,
    "axes.labelcolor": INK,
    "axes.titlesize": 10,
    "axes.titleweight": "bold",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 0.6,
    "xtick.color": INK2,
    "ytick.color": INK2,
    "legend.frameon": False,
    "lines.linewidth": 2,
    "savefig.bbox": "tight",
    "savefig.dpi": 200,
})


def save(fig: plt.Figure, name: str) -> None:
    fig.savefig(FIG / f"{name}.pdf")
    fig.savefig(FIG / f"{name}.png")
    plt.close(fig)


# --- metrics -------------------------------------------------------------
def metrics(y: np.ndarray, yhat: np.ndarray) -> dict[str, float]:
    rmse = float(np.sqrt(mean_squared_error(y, yhat)))
    mean = float(np.mean(y))
    return {
        "MAE_Wh": float(mean_absolute_error(y, yhat)),
        "RMSE_Wh": rmse,
        "CV_RMSE_pct": 100.0 * rmse / mean,
        "NMBE_pct": 100.0 * float(np.sum(y - yhat)) / (len(y) * mean),
        "R2": float(r2_score(y, yhat)),
    }


# --- data ----------------------------------------------------------------
def load_hourly() -> pd.DataFrame:
    raw = pd.read_csv(DATA, parse_dates=["date"]).set_index("date").sort_index()
    raw["energy"] = raw["Appliances"] + raw["lights"]  # Wh per 10-min interval
    sensor_cols = [c for c in raw.columns if c.startswith(("T", "RH_"))] + [
        "Press_mm_hg", "Windspeed", "Visibility",
    ]
    hourly = pd.DataFrame({"energy": raw["energy"].resample("h").sum()})
    hourly = hourly.join(raw[sensor_cols].resample("h").mean())
    # Drop incomplete first/last hours (fewer than 6 readings).
    counts = raw["energy"].resample("h").count()
    return hourly[counts == 6]


def build_features(h: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    y = h["energy"]
    X = pd.DataFrame(index=h.index)
    for lag in (1, 2, 3, 24, 168):
        X[f"lag_{lag}h"] = y.shift(lag)
    X["roll_mean_24h"] = y.shift(1).rolling(24).mean()
    X["roll_std_24h"] = y.shift(1).rolling(24).std()
    X["hour"] = h.index.hour
    X["dayofweek"] = h.index.day_of_week
    X["is_weekend"] = (h.index.day_of_week >= 5).astype(int)
    X["hour_sin"] = np.sin(2 * np.pi * X["hour"] / 24)
    X["hour_cos"] = np.cos(2 * np.pi * X["hour"] / 24)
    # Sensor readings from the previous hour (known at forecast time).
    for col in h.columns.drop("energy"):
        X[f"{col}_prev"] = h[col].shift(1)
    data = X.join(y).dropna()
    return data.drop(columns="energy"), data["energy"]


# --- figures -------------------------------------------------------------
def fig_daily_profile(h: pd.DataFrame) -> None:
    df = h[["energy"]].copy()
    df["hour"] = df.index.hour
    df["weekend"] = df.index.day_of_week >= 5
    prof = df.groupby(["weekend", "hour"])["energy"].mean().unstack(0)
    fig, ax = plt.subplots(figsize=(6.2, 2.9))
    ax.plot(prof.index, prof[False], color=BLUE, label="Weekday")
    ax.plot(prof.index, prof[True], color=ORANGE, label="Weekend")
    # Direct labels at each curve's own peak (no collision at the line ends).
    wd_hr = int(prof[False].idxmax())
    we_hr = int(prof[True].loc[6:14].idxmax())
    ax.annotate("Weekday evening peak", (wd_hr, prof[False].max()),
                xytext=(wd_hr, prof[False].max() + 70), ha="center", fontsize=8, color=INK)
    ax.annotate("Weekend late-morning peak", (we_hr, prof[True].loc[we_hr]),
                xytext=(we_hr, prof[True].loc[we_hr] + 70), ha="center", fontsize=8, color=INK)
    ax.set_xlim(0, 23)
    ax.set_xticks(range(0, 24, 3))
    ax.set_xlabel("Hour of day")
    ax.set_ylabel("Mean energy use (Wh per hour)")
    ax.set_ylim(0, 1400)
    ax.legend(loc="upper left")
    save(fig, "fc_daily_profile")


def fig_daily_totals(h: pd.DataFrame) -> None:
    daily = h["energy"].resample("D").sum() / 1000.0
    fig, ax = plt.subplots(figsize=(6.2, 2.4))
    ax.plot(daily.index, daily.values, color=BLUE, linewidth=1.6)
    ax.set_ylabel("Daily energy (kWh)")
    ax.set_ylim(bottom=0)
    fig.autofmt_xdate()
    save(fig, "fc_daily_totals")


def fig_test_week(idx: pd.DatetimeIndex, y: np.ndarray, yhat: np.ndarray, name: str) -> None:
    n = 24 * 7
    fig, ax = plt.subplots(figsize=(6.2, 2.8))
    ax.plot(idx[:n], y[:n], color=BLUE, label="Measured")
    ax.plot(idx[:n], yhat[:n], color=ORANGE, label=f"Forecast ({name})")
    ax.set_ylabel("Energy (Wh per hour)")
    ax.set_ylim(bottom=0)
    ax.legend(loc="upper left", ncol=2)
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d %b"))
    save(fig, "fc_test_week")


def fig_importance(model, cols: list[str]) -> None:
    imp = pd.Series(model.feature_importances_, index=cols, dtype=float)
    imp = (imp / imp.sum() * 100).sort_values().tail(10)
    fig, ax = plt.subplots(figsize=(6.2, 3.0))
    ax.barh(imp.index, imp.values, color=BLUE, height=0.6)
    for i, v in enumerate(imp.values):
        ax.text(v + 0.3, i, f"{v:.1f}%", va="center", fontsize=8, color=INK)
    ax.set_xlim(0, imp.max() * 1.15)
    ax.set_xlabel("Relative feature importance (%)")
    ax.grid(axis="y", visible=False)
    save(fig, "fc_feature_importance")


def fig_walk_forward(weeks: pd.DatetimeIndex, weekly: dict[str, list[float]]) -> None:
    fig, ax = plt.subplots(figsize=(6.2, 2.8))
    for (name, vals), color in zip(weekly.items(), (BLUE, ORANGE)):
        ax.plot(weeks, vals, color=color, marker="o", markersize=4, label=name)
    ax.set_ylabel("Weekly CV(RMSE) (%)")
    ax.set_xlabel("Start of forecast week (model retrained before each week)")
    ax.set_ylim(0, 100)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2)
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d %b"))
    save(fig, "fc_walk_forward")


# --- walk-forward (rolling-origin) evaluation -----------------------------
def walk_forward(X: pd.DataFrame, y: pd.Series, cols: list[str] | None, make_model,
                 start: int, step: int = 168) -> tuple[np.ndarray, np.ndarray, list[int]]:
    """Retrain on all data before each week, then forecast that week.

    This mirrors how EcoTwin will run: the model is refreshed every week with
    the newest data and only ever predicts hours it has not seen.
    If make_model is None, the persistence baseline (lag_1h) is used.
    """
    y_true, y_pred, starts = [], [], []
    for t0 in range(start, len(X), step):
        t1 = min(t0 + step, len(X))
        if make_model is None:
            pred = X["lag_1h"].iloc[t0:t1].to_numpy()
        else:
            model = make_model().fit(X[cols].iloc[:t0], y.iloc[:t0])
            pred = model.predict(X[cols].iloc[t0:t1])
        y_true.append(y.iloc[t0:t1].to_numpy())
        y_pred.append(pred)
        starts.append(t0)
    return np.concatenate(y_true), np.concatenate(y_pred), starts


# --- main ----------------------------------------------------------------
def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)

    h = load_hourly()
    X, y = build_features(h)
    split = int(len(X) * 0.8)
    X_tr, X_te, y_tr, y_te = X.iloc[:split], X.iloc[split:], y.iloc[:split], y.iloc[split:]

    feature_sets = {
        "A": [c for c in X.columns if c.startswith(("lag", "roll", "hour", "day", "is_weekend"))],
        "B": list(X.columns),
    }
    preds: dict[str, np.ndarray] = {
        "Persistence (t-1)": X_te["lag_1h"].to_numpy(),
        "Seasonal naive (t-24)": X_te["lag_24h"].to_numpy(),
    }

    def make_models() -> dict:
        return {
            "Ridge regression": make_pipeline(StandardScaler(), Ridge(alpha=1.0)),
            "Random Forest": RandomForestRegressor(
                n_estimators=400, min_samples_leaf=3, n_jobs=-1, random_state=SEED),
            "LightGBM": LGBMRegressor(
                n_estimators=600, learning_rate=0.03, num_leaves=31, min_child_samples=20,
                subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
                random_state=SEED, verbose=-1),
        }

    fitted = {}
    for fs, cols in feature_sets.items():
        for name, model in make_models().items():
            key = f"{name} [{fs}]"
            model.fit(X_tr[cols], y_tr)
            preds[key] = model.predict(X_te[cols])
            fitted[key] = (model, cols)

    results = {name: metrics(y_te.to_numpy(), p) for name, p in preds.items()}
    best = min(fitted, key=lambda n: results[n]["CV_RMSE_pct"])
    best_tree = min((k for k in fitted if not k.startswith("Ridge")),
                    key=lambda n: results[n]["CV_RMSE_pct"])

    # Walk-forward: start after 6 weeks of history, retrain weekly until the end.
    wf_start = 24 * 7 * 6
    wf_models = {
        "Persistence (t-1)": (None, None),
        "Ridge regression [A]": (lambda: make_models()["Ridge regression"], feature_sets["A"]),
        "Random Forest [A]": (lambda: make_models()["Random Forest"], feature_sets["A"]),
        "LightGBM [A]": (lambda: make_models()["LightGBM"], feature_sets["A"]),
        "Random Forest [B]": (lambda: make_models()["Random Forest"], feature_sets["B"]),
    }
    wf_results, wf_weekly = {}, {}
    for name, (factory, cols) in wf_models.items():
        yt, yp, starts = walk_forward(X, y, cols, factory, wf_start)
        wf_results[name] = metrics(yt, yp)
        wf_weekly[name] = [
            metrics(yt[i * 168:(i + 1) * 168], yp[i * 168:(i + 1) * 168])["CV_RMSE_pct"]
            for i in range(len(starts))
        ]
    wf_best = min((n for n in wf_results if not n.startswith("Persistence")),
                  key=lambda n: wf_results[n]["CV_RMSE_pct"])
    wf_weeks = X.index[starts]

    summary = {
        "dataset": "UCI Appliances Energy Prediction (id 374)",
        "target": "hourly appliances+lights energy (Wh)",
        "period": [str(h.index.min()), str(h.index.max())],
        "n_hours_total": int(len(h)),
        "n_train": int(len(X_tr)),
        "n_test": int(len(X_te)),
        "train_period": [str(X_tr.index.min()), str(X_tr.index.max())],
        "test_period": [str(X_te.index.min()), str(X_te.index.max())],
        "mean_hourly_energy_test_Wh": float(y_te.mean()),
        "feature_sets": {k: v for k, v in feature_sets.items()},
        "best_model": best,
        "importance_model": best_tree,
        "results": results,
        "walk_forward": {
            "description": "expanding window, model retrained before every 168-hour week",
            "first_forecast_hour": str(X.index[wf_start]),
            "n_weeks": len(wf_weeks),
            "n_hours": int(len(X) - wf_start),
            "best_model": wf_best,
            "results": wf_results,
            "weekly_cv_rmse_pct": {k: [round(v, 2) for v in vals] for k, vals in wf_weekly.items()},
            "week_starts": [str(t) for t in wf_weeks],
        },
    }
    (OUT / "forecasting_metrics.json").write_text(json.dumps(summary, indent=2))

    fig_daily_profile(h)
    fig_daily_totals(h)
    fig_test_week(X_te.index, y_te.to_numpy(), preds[best], best)
    fig_importance(*fitted[best_tree])
    fig_walk_forward(wf_weeks, {"Persistence (t-1)": wf_weekly["Persistence (t-1)"],
                                wf_best: wf_weekly[wf_best]})

    print(f"Hours: {len(h)} | train {len(X_tr)} | test {len(X_te)} | "
          f"features A={len(feature_sets['A'])} B={len(feature_sets['B'])}")
    print(f"{'Model':28s} {'MAE':>8s} {'RMSE':>8s} {'CV(RMSE)%':>10s} {'NMBE%':>7s} {'R2':>6s}")
    for name, m in results.items():
        print(f"{name:28s} {m['MAE_Wh']:8.1f} {m['RMSE_Wh']:8.1f} {m['CV_RMSE_pct']:10.1f} "
              f"{m['NMBE_pct']:7.1f} {m['R2']:6.3f}")
    print(f"Best learned model: {best}")
    print(f"\nWalk-forward: {len(wf_weeks)} weeks from {X.index[wf_start]} (weekly retraining)")
    for name, m in wf_results.items():
        print(f"{name:28s} {m['MAE_Wh']:8.1f} {m['RMSE_Wh']:8.1f} {m['CV_RMSE_pct']:10.1f} "
              f"{m['NMBE_pct']:7.1f} {m['R2']:6.3f}")
    print(f"Best walk-forward model: {wf_best}")


if __name__ == "__main__":
    main()
