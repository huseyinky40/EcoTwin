"""Train the AI pre-heating model and save it for the live system.

The model learns from the motion history of weeks 1-2 of the simulated
office floor (sensor data only) and is saved to backend/models/.

Usage: .venv/bin/python -m backend.train_preheat
"""

from __future__ import annotations

from pathlib import Path

import joblib

from backend import config as C
from backend.ai_preheat import train
from simulator.evaluate_ai import record_motion

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    days = C.TRAIN_WEEKS * 7
    motion = record_motion(C.SIM_SEED, days)
    model = train(motion)
    out = ROOT / C.PREHEAT_MODEL
    out.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, out)
    print(f"Trained on {days} days of motion history of {len(motion)} rooms -> {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
