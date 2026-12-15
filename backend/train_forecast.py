"""Train and test the 24-hour building energy forecast.

1. Simulate four weeks of the office floor under EcoTwin control (rules + AI)
   and record the hourly energy of the rooms.
2. Train on weeks 1-2, test on week 4 (never seen): every midnight the model
   forecasts the next 24 hours; compare with "same as yesterday" (persistence).
3. Save the model to backend/models/forecast_model.joblib.

Usage: .venv/bin/python -m backend.train_forecast
"""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np

from backend import config as C
from backend.ai_preheat import OnlinePredictor
from backend.forecast import forecast_next, train
from backend.rules import RuleEngine
from simulator.building import Building

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "backend" / "models" / "forecast_model.joblib"


def simulate_hourly(weeks: int) -> np.ndarray:
    b = Building(seed=C.SIM_SEED)
    engine = RuleEngine()
    # our own locally trained model file (trusted)
    predictor = OnlinePredictor(joblib.load(ROOT / C.PREHEAT_MODEL))
    hourly = np.zeros(weeks * 7 * 24)
    commands: dict = {}
    for _ in range(weeks * 7 * 1440):
        b.step(commands)
        h = (b.minute - 1) // 60
        if h < len(hourly):
            hourly[h] += sum(r.power_kw for r in b.rooms.values()) / 60
        readings = [b.telemetry(rid) for rid in b.rooms]
        commands, _ = engine.decide(readings, predictor.update(readings) or None)
    return hourly


def metrics(y: np.ndarray, p: np.ndarray) -> dict:
    rmse = float(np.sqrt(np.mean((y - p) ** 2)))
    return {"MAE_kWh": float(np.mean(np.abs(y - p))), "CV_RMSE_pct": 100 * rmse / float(np.mean(y)),
            "NMBE_pct": 100 * float(np.sum(y - p)) / (len(y) * float(np.mean(y)))}


def main() -> None:
    hourly = simulate_hourly(4)
    model = train(hourly[: 2 * 7 * 24])
    hist = {h: float(v) for h, v in enumerate(hourly)}
    y, p_model, p_persist = [], [], []
    for day in range(21, 28):                       # week 4, forecast made at midnight
        start = day * 24
        past = {h: v for h, v in hist.items() if h < start}
        p_model += forecast_next(model, past, start)
        p_persist += [hist[h - 24] for h in range(start, start + 24)]
        y += [hist[h] for h in range(start, start + 24)]
    y, p_model, p_persist = map(np.array, (y, p_model, p_persist))
    res = {"model": metrics(y, p_model), "persistence_yesterday": metrics(y, p_persist),
           "test": "week 4, 24-hour-ahead forecast made at each midnight"}
    for name, m in res.items():
        if isinstance(m, dict):
            print(f"{name:22s} MAE {m['MAE_kWh']:.2f} kWh/h, CV(RMSE) {m['CV_RMSE_pct']:.1f}%, NMBE {m['NMBE_pct']:.1f}%")
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODEL)      # live model: weeks 1-2 (live demo starts in unseen week 3)
    (ROOT / "ml" / "outputs" / "forecast_live.json").write_text(json.dumps(res, indent=2))
    print(f"Saved {MODEL.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
