"""Train and test the occupancy "second opinion" model.

Weeks 1-2 of the simulated office floor are used for training, week 4 for the
test. Only moments in which the PIR has been silent for 15+ minutes are tested,
because these are the moments in which EcoTwin would switch a room off.

Usage: .venv/bin/python -m backend.train_occupancy
"""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import accuracy_score, precision_score, recall_score

from backend import config as C
from backend.occupancy_ai import build_dataset, train
from simulator.building import Building

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "backend" / "models" / "occupancy_model.joblib"
WEEK = 7 * 1440


def record(weeks: int) -> tuple[dict, dict, dict]:
    b = Building(seed=C.SIM_SEED)
    n = weeks * WEEK + 1
    motion = {r: np.zeros(n, dtype=np.int8) for r in b.rooms}
    rh = {r: np.zeros(n) for r in b.rooms}
    occ = {r: np.zeros(n, dtype=np.int8) for r in b.rooms}
    for _ in range(weeks * WEEK):
        b.step()
        for rid, room in b.rooms.items():
            motion[rid][b.minute], rh[rid][b.minute], occ[rid][b.minute] = room.motion, room.rh, room.occupied
    return motion, rh, occ


def main() -> None:
    motion, rh, occ = record(4)
    model = train(motion, rh, occ, 0, 2 * WEEK)
    X, y = build_dataset(motion, rh, occ, 3 * WEEK, 4 * WEEK, min_idle=15)
    p = model.predict_proba(X)[:, 1] >= 0.5
    res = {
        "test": "week 4, moments with no motion for 15+ minutes",
        "n_moments": int(len(y)), "truly_occupied_share": float(y.mean()),
        "accuracy": float(accuracy_score(y, p)),
        "recall_occupied": float(recall_score(y, p)),          # still people that are caught
        "precision_occupied": float(precision_score(y, p)),
        "pir_only_accuracy": float(1 - y.mean()),              # PIR alone says 'empty' every time
    }
    print(f"Moments with 15+ min without motion (week 4): {res['n_moments']}, "
          f"really occupied: {100 * res['truly_occupied_share']:.1f}%")
    print(f"PIR alone ('empty'):  accuracy {100 * res['pir_only_accuracy']:.1f}%, catches 0% of still people")
    print(f"PIR + AI second opinion: accuracy {100 * res['accuracy']:.1f}%, catches "
          f"{100 * res['recall_occupied']:.1f}% of still people, precision {100 * res['precision_occupied']:.1f}%")
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODEL)
    (ROOT / "ml" / "outputs" / "occupancy_live.json").write_text(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
