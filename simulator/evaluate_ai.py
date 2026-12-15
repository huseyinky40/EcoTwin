"""Evaluate AI pre-heating on a week the model has never seen.

Weeks 1-2 : motion history used to train the arrival predictor
Week 3    : validation week, used to choose the probability threshold
Week 4    : test week: Baseline vs Rules only vs Rules + AI (fixed 90-min horizon)
            vs Rules + adaptive AI (horizon chosen from the room temperature)

Usage: .venv/bin/python -m simulator.evaluate_ai [--seed 42]
Output: ml/outputs/ai_preheat.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score

from backend import config as C
from backend.ai_preheat import HORIZON, OnlinePredictor, build_dataset, train, train_multi
from backend.rules import RuleEngine
from simulator.building import Building

OUT = Path(__file__).resolve().parents[1] / "ml" / "outputs"
WEEK = 7 * 1440


def record_motion(seed: int, days: int) -> dict[str, np.ndarray]:
    b = Building(seed=seed)
    motion = {rid: np.zeros(days * 1440 + 1, dtype=np.int8) for rid in b.rooms}
    for _ in range(days * 1440):
        b.step()
        for rid, r in b.rooms.items():
            motion[rid][b.minute] = int(r.motion)
    return motion


def run_week(seed: int, week: int, mode: str, model=None, threshold: float = 0.5) -> dict:
    """mode: baseline | rules | ai | ai_adaptive. Counts only Mon-Fri of the given week (0-based)."""
    b = Building(seed=seed)
    engine = RuleEngine() if mode != "baseline" else None
    predictor = OnlinePredictor(model) if mode.startswith("ai") else None
    start, end = week * WEEK, week * WEEK + 5 * 1440
    kwh = cost = cold = occupied = 0.0
    commands: dict = {}
    for _ in range(end):
        b.step(commands)
        counting = start < b.minute <= end
        if counting:
            band = C.tariff_band(b.hour)
            for room in b.rooms.values():
                e = room.power_kw / 60
                kwh += e
                cost += e * C.PRICE[band]
                if room.occupied:
                    occupied += 1
                    if room.t_op < C.COMFORT_MIN_C:
                        cold += 1
        if engine:
            readings = [b.telemetry(rid) for rid in b.rooms]
            preds = None
            if predictor:
                preds = predictor.update(readings, predict=b.minute >= start - 180)
                preds = preds or None
            commands, _ = engine.decide(readings, preds, threshold)
    return {"kwh": kwh, "cost_tl": cost, "cold_h": cold / 60,
            "cold_share_pct": 100 * cold / max(occupied, 1)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()

    motion = record_motion(a.seed, 28)
    train_part = {r: m[:2 * WEEK + 1] for r, m in motion.items()}
    model = train(train_part)

    # Classifier quality on the test week (rows every 5 minutes, all rooms)
    test_X, test_y = build_dataset({r: m[: 4 * WEEK + 1] for r, m in motion.items()}, start=3 * WEEK)
    proba = model.predict_proba(test_X)[:, 1]
    clf = {"auc": float(roc_auc_score(test_y, proba)),
           "accuracy": float(accuracy_score(test_y, proba >= 0.5)),
           "f1": float(f1_score(test_y, proba >= 0.5)), "n_rows": int(len(test_y))}
    print(f"Arrival predictor on test week: AUC {clf['auc']:.3f}, accuracy {clf['accuracy']:.3f}, F1 {clf['f1']:.3f}")

    models = {"ai": model, "ai_adaptive": train_multi(train_part)}

    # Choose the threshold of each AI variant on the validation week (week 3, index 2):
    # the cheapest threshold whose comfort is at least as good as the baseline.
    base_val = run_week(a.seed, 2, "baseline")
    best, choices = {}, {}
    for mode, mdl in models.items():
        choices[mode] = {}
        for th in (0.5, 0.6, 0.7, 0.8, 0.9):
            r = run_week(a.seed, 2, mode, mdl, th)
            choices[mode][th] = r
            print(f"  validation {mode:11s} th={th}: cost {r['cost_tl']:.0f} TL, cold {r['cold_h']:.1f} h "
                  f"(baseline {base_val['cost_tl']:.0f} TL, {base_val['cold_h']:.1f} h)")
        ok = [th for th, r in choices[mode].items() if r["cold_h"] <= base_val["cold_h"]]
        best[mode] = (min(ok, key=lambda th: choices[mode][th]["cost_tl"]) if ok
                      else min(choices[mode], key=lambda th: choices[mode][th]["cold_h"]))
    print(f"Chosen thresholds: {best}")

    # Final test on week 4 (index 3)
    modes = ("baseline", "rules", "ai", "ai_adaptive")
    res = {m: run_week(a.seed, 3, m, models.get(m), best.get(m, 0.5)) for m in modes}
    print("\nTest week (never seen by the model), 10 rooms, Mon-Fri")
    print(f"{'':22s}" + "".join(f"{m:>13s}" for m in modes))
    for k, label in [("kwh", "Energy (kWh)"), ("cost_tl", "Cost (TL)"), ("cold_h", "Occupied <20C (h)"),
                     ("cold_share_pct", "Occupied time <20C %")]:
        print(f"{label:22s}" + "".join(f"{res[m][k]:13.1f}" for m in modes))
    for m in modes[1:]:
        print(f"{m:12s}: energy saving {100 * (1 - res[m]['kwh'] / res['baseline']['kwh']):.1f}%, "
              f"cost saving {100 * (1 - res[m]['cost_tl'] / res['baseline']['cost_tl']):.1f}%")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "ai_preheat.json").write_text(json.dumps(
        {"seed": a.seed, "horizon_min": HORIZON, "classifier_test_week": clf, "thresholds": best,
         "validation": {m: {str(k): v for k, v in c.items()} for m, c in choices.items()},
         "validation_baseline": base_val, "test_week": res}, indent=2))


if __name__ == "__main__":
    main()
