"""EcoTwin AI "second opinion": is a room still occupied although the PIR is silent?

PIR sensors miss people who sit still. Before EcoTwin switches a room off
because of missing motion, this classifier checks other evidence:
    * motion history (minutes since the last motion, motion in the last 15/30/60 min)
    * humidity trend over the last 15 and 30 minutes (people raise humidity)
    * time of day and room type
Devices that EcoTwin itself switches (lights, AC) are NOT used as evidence,
to avoid the circular "the light is on, so somebody must be there" error.

Labels come from the ground-truth occupancy of the simulated building, in the
same way the UCI Occupancy data set used time-stamped photos as ground truth.
"""

from __future__ import annotations

from collections import deque

import numpy as np
from lightgbm import LGBMClassifier

from backend import config as C

WINDOW = 61
_KIND = {rid: kind for rid, _, kind in C.ROOMS}


def features(motion: np.ndarray, rh: np.ndarray, minute: int, room: str) -> list[float]:
    """motion/rh: the last WINDOW values (index -1 = now)."""
    nz = np.flatnonzero(motion)
    since = (len(motion) - 1 - nz[-1]) if len(nz) else 120
    tod = minute % 1440
    return [
        min(since, 120), motion[-15:].sum(), motion[-30:].sum(), motion[-60:].sum(),
        rh[-1] - rh[-16] if len(rh) >= 16 else 0.0, rh[-1] - rh[-31] if len(rh) >= 31 else 0.0,
        np.sin(2 * np.pi * tod / 1440), np.cos(2 * np.pi * tod / 1440),
        int(_KIND.get(room) == "meeting"),
    ]


def build_dataset(motion: dict, rh: dict, occupied: dict, start: int, end: int,
                  min_idle: int = 5, step: int = 1) -> tuple[np.ndarray, np.ndarray]:
    """Rows only where the PIR has been silent for at least `min_idle` minutes:
    these are the moments in which the second opinion matters."""
    X, y = [], []
    for room in motion:
        m, h, o = motion[room], rh[room], occupied[room]
        for t in range(max(start, WINDOW), end, step):
            seg = m[t - WINDOW + 1:t + 1]
            if seg[-min_idle:].any():
                continue
            X.append(features(seg, h[t - WINDOW + 1:t + 1], t, room))
            y.append(int(o[t]))
    return np.array(X, dtype=float), np.array(y)


def train(motion: dict, rh: dict, occupied: dict, start: int, end: int) -> LGBMClassifier:
    X, y = build_dataset(motion, rh, occupied, start, end)
    model = LGBMClassifier(n_estimators=200, learning_rate=0.05, num_leaves=15,
                           random_state=42, verbose=-1)
    model.fit(X, y)
    return model


class OnlineOccupancy:
    """Keeps the last hour of motion and humidity per room and gives P(occupied)."""

    def __init__(self, model: LGBMClassifier):
        self.model = model
        self.motion: dict[str, deque] = {}
        self.rh: dict[str, deque] = {}

    def update(self, readings: list[dict]) -> dict[str, float]:
        rows, rooms = [], []
        for t in readings:
            m = self.motion.setdefault(t["room"], deque(maxlen=WINDOW))
            h = self.rh.setdefault(t["room"], deque(maxlen=WINDOW))
            m.append(int(t["motion"]))
            h.append(float(t["rh"]) if t.get("rh") is not None else (h[-1] if h else 40.0))
            rows.append(features(np.array(m), np.array(h), t["minute"], t["room"]))
            rooms.append(t["room"])
        if not rows:
            return {}
        p = self.model.predict_proba(np.array(rows, dtype=float))[:, 1]
        return {r: float(v) for r, v in zip(rooms, p)}
