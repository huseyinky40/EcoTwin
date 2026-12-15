"""EcoTwin energy forecast: building energy use for each of the next 24 hours.

Target  : energy used by the rooms of the office floor in one hour (kWh).
Features: hour of day, day of week, weekend flag, the same hour yesterday,
          the same hour one week ago, and yesterday's average hourly use.
Model   : histogram gradient boosting (scikit-learn); it accepts missing lag
          values, so it also works on the first days of a new installation.

Used by the live system to show the expected consumption of the day and to give
the tariff planner a forecast of the non-flexible load.
"""

from __future__ import annotations

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor

FEATURES = ["hour", "weekday", "weekend", "lag24", "lag168", "yesterday_mean"]


def typical_profile(hourly_kwh: np.ndarray) -> np.ndarray:
    """Average energy per (weekday, hour) of the training data, shape (7, 24)."""
    prof = np.zeros((7, 24))
    cnt = np.zeros((7, 24))
    for h, v in enumerate(hourly_kwh):
        prof[(h // 24) % 7, h % 24] += v
        cnt[(h // 24) % 7, h % 24] += 1
    return prof / np.maximum(cnt, 1)


def _get(history: dict[int, float], h: int, profile: np.ndarray | None) -> float:
    """Value of hour h; if it is unknown (e.g. a new installation) use the typical profile."""
    if h in history:
        return history[h]
    if profile is not None and h >= 0:
        return float(profile[(h // 24) % 7, h % 24])
    return np.nan


def features(history: dict[int, float], h: int, profile: np.ndarray | None = None) -> list[float]:
    """Features for absolute hour h (hours since Monday 00:00 of week 1)."""
    day = h // 24
    y_start = (day - 1) * 24
    yest = [_get(history, k, profile) for k in range(y_start, y_start + 24)]
    yest = [v for v in yest if not np.isnan(v)]
    return [h % 24, day % 7, int(day % 7 >= 5), _get(history, h - 24, profile),
            _get(history, h - 168, profile), float(np.mean(yest)) if yest else np.nan]


def train(hourly_kwh: np.ndarray) -> dict:
    """hourly_kwh[h] = energy of absolute hour h. Returns {"model", "profile"}."""
    profile = typical_profile(hourly_kwh)
    hist = {h: float(v) for h, v in enumerate(hourly_kwh)}
    X = [features(hist, h, profile) for h in range(24, len(hourly_kwh))]
    y = hourly_kwh[24:]
    model = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, random_state=42)
    model.fit(np.array(X, dtype=float), y)
    return {"model": model, "profile": profile}


def forecast_next(bundle: dict, history: dict[int, float], start_hour: int, n: int = 24) -> list[float]:
    """Forecast hours start_hour .. start_hour+n-1. Forecasts are fed back as
    history for later hours (recursive forecasting), so 24 hours ahead works."""
    model, profile = bundle["model"], bundle["profile"]
    hist = dict(history)
    out = []
    for h in range(start_hour, start_hour + n):
        pred = max(0.0, float(model.predict(np.array([features(hist, h, profile)], dtype=float))[0]))
        out.append(pred)
        hist.setdefault(h, pred)
    return out
