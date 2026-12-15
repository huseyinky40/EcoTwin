"""EcoTwin AI: predict whether a room will be used soon, from motion history only.

Question answered for every room and minute:
    "Will there be motion in this room within the next HORIZON minutes?"

The model only sees what the PIR sensors recorded in the past (no hidden
simulator truth). Features:
    * time of day (sine/cosine), day of week, weekend flag, room type
    * minutes since the last motion, motion count in the last 15 minutes
    * was the room used in the same time window yesterday / one week ago?
A LightGBM classifier learns the daily patterns of each room. EcoTwin uses the
prediction to pre-heat a room before people arrive and to keep the AC on
during short absences such as lunch.

Adaptive version: one classifier per horizon (30, 60 and 90 minutes). The rule
engine first estimates how long the room needs to warm up from its current
temperature and then asks the classifier with the matching horizon, so a room
that is already fairly warm is not heated too early.
"""

from __future__ import annotations

import numpy as np
from lightgbm import LGBMClassifier

from backend import config as C

HORIZON = 90          # minutes ahead (longest horizon, also used for the history features)
HORIZONS = (30, 60, 90)
FEATURES = ["tod_sin", "tod_cos", "weekday", "weekend", "meeting_room", "since_motion",
            "motion_15", "used_yesterday", "used_last_week"]
_ROOM_KIND = {rid: kind for rid, _, kind in C.ROOMS}


def _window_any(motion: np.ndarray, start: int, length: int) -> int:
    if start < 0:
        return 0
    return int(motion[start:start + length].any())


def features_at(motion: np.ndarray, t: int, room: str, last_motion: int,
                abs_minute: int | None = None) -> list[float]:
    """Features for position t of `motion` (motion[t] is the latest known value).
    `abs_minute` is the real simulation minute of position t (defaults to t);
    it is needed when `motion` is only the recent part of the history."""
    m = t if abs_minute is None else abs_minute
    tod = m % 1440
    day = m // 1440
    return [
        np.sin(2 * np.pi * tod / 1440), np.cos(2 * np.pi * tod / 1440),
        day % 7, int(day % 7 >= 5), int(_ROOM_KIND.get(room) == "meeting"),
        min(t - last_motion, 1440) if last_motion >= 0 else 1440,
        int(motion[max(0, t - 14):t + 1].sum()),
        _window_any(motion, t - 1440 + 1, HORIZON),
        _window_any(motion, t - 7 * 1440 + 1, HORIZON),
    ]


def build_dataset(motion_by_room: dict[str, np.ndarray], start: int = 7 * 1440,
                  step: int = 5, horizon: int = HORIZON) -> tuple[np.ndarray, np.ndarray]:
    """Training rows from recorded motion (one row every `step` minutes)."""
    X, y = [], []
    for room, motion in motion_by_room.items():
        last = -1
        idx = np.flatnonzero(motion)
        for t in range(start, len(motion) - HORIZON, step):
            pos = np.searchsorted(idx, t, side="right") - 1
            last = int(idx[pos]) if pos >= 0 else -1
            X.append(features_at(motion, t, room, last))
            y.append(int(motion[t + 1:t + 1 + horizon].any()))
    return np.array(X, dtype=float), np.array(y)


def train(motion_by_room: dict[str, np.ndarray], horizon: int = HORIZON) -> LGBMClassifier:
    X, y = build_dataset(motion_by_room, horizon=horizon)
    model = LGBMClassifier(n_estimators=300, learning_rate=0.05, num_leaves=31,
                           random_state=42, verbose=-1)
    model.fit(X, y)
    return model


def train_multi(motion_by_room: dict[str, np.ndarray]) -> dict[int, LGBMClassifier]:
    """One classifier per horizon in HORIZONS."""
    return {h: train(motion_by_room, h) for h in HORIZONS}


class OnlinePredictor:
    """Keeps the motion history of each room and predicts arrival probabilities live."""

    def __init__(self, model, history: dict[str, np.ndarray] | None = None):
        # `model` is one classifier (90-min horizon) or a dict {horizon: classifier}
        self.model = model
        self.motion: dict[str, list[int]] = {r: list(h) for r, h in (history or {}).items()}
        self.last_motion: dict[str, int] = {}
        for r, h in self.motion.items():
            nz = np.flatnonzero(h)
            self.last_motion[r] = int(nz[-1]) if len(nz) else -1

    def update(self, readings: list[dict], predict: bool = True) -> dict:
        """Add one minute of telemetry. Returns per room P(use within 90 min), or
        {horizon: P} per room if the predictor holds one model per horizon
        (an empty dict if predict=False, which only records the history)."""
        rows, rooms = [], []
        for t in readings:
            hist = self.motion.setdefault(t["room"], [])
            minute = t["minute"]
            while len(hist) < minute:               # fill gaps (e.g. first call)
                hist.append(0)
            hist.append(int(t["motion"]))
            if t["motion"]:
                self.last_motion[t["room"]] = minute
            if not predict:
                continue
            arr = np.asarray(hist[-(7 * 1440 + HORIZON + 5):], dtype=np.int8)
            offset = len(hist) - len(arr)
            last = self.last_motion.get(t["room"], -1)
            rows.append(features_at(arr, minute - offset, t["room"],
                                    last - offset if last >= 0 else -1, abs_minute=minute))
            rooms.append(t["room"])
        if not rows:
            return {}
        X = np.array(rows, dtype=float)
        if isinstance(self.model, dict):
            probs = {h: m.predict_proba(X)[:, 1].round(3) for h, m in self.model.items()}
            return {r: {h: float(probs[h][i]) for h in probs} for i, r in enumerate(rooms)}
        probs = self.model.predict_proba(X)[:, 1]
        return dict(zip(rooms, probs.round(3)))
