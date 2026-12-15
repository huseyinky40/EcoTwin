"""Real-data check of the occupancy "second opinion".

The second opinion (backend/occupancy_ai.py) uses motion history and the
humidity trend. In the simulator, people raise humidity quite strongly, so the
humidity trend may look more useful there than in a real office. This script
checks that on real data.

Part A - UCI Occupancy data (real office, Candanedo & Feldheim 2016):
    train on the training file, test on the two test files (other days).
    Feature sets (light is NOT used: EcoTwin itself switches the lights):
      * humidity trend      : humidity change over 15 and 30 min + time of day
      * humidity + CO2 trend: as above + CO2 change over 15 and 30 min
Part B - the same humidity-trend features on the simulator (office rooms,
    weeks 1-2 train, week 4 test), and a sim-trained model applied to real data.
Part C - the second opinion WITHOUT humidity (motion history only), to see
    how much of its result depends on the humidity signal.

Metrics: balanced accuracy (fair when one class is rare), recall, precision, F1.
"Work hours" = weekdays 08:00-19:00, the hard part (nights/weekends are trivially empty).

Usage : .venv/bin/python -I ml/realdata_check.py
Output: ml/outputs/realdata_check.json
"""

from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.metrics import balanced_accuracy_score, f1_score, precision_score, recall_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend import config as C                     # noqa: E402
from backend.occupancy_ai import build_dataset       # noqa: E402
from simulator.building import Building              # noqa: E402

warnings.filterwarnings("ignore")
RAW = ROOT / "data" / "raw" / "occupancy_detection"
WEEK = 7 * 1440


def model() -> LGBMClassifier:
    return LGBMClassifier(n_estimators=200, learning_rate=0.05, num_leaves=15, random_state=42, verbose=-1)


def scores(y, p, work=None) -> dict:
    out = {}
    for name, mask in [("all", np.ones(len(y), bool)), ("work_hours", work)]:
        if mask is None:
            continue
        yy, pp = np.asarray(y)[mask], np.asarray(p)[mask]
        out[name] = {"balanced_accuracy": balanced_accuracy_score(yy, pp), "recall": recall_score(yy, pp, zero_division=0),
                     "precision": precision_score(yy, pp, zero_division=0), "f1": f1_score(yy, pp, zero_division=0),
                     "n": int(len(yy)), "occupied_share": float(np.mean(yy))}
    return out


# ------------------------------------------------------------------ Part A
def uci(name: str) -> pd.DataFrame:
    d = pd.read_csv(RAW / f"{name}.txt", parse_dates=["date"]).set_index("date")
    d = d.resample("1min").mean().interpolate()          # files are already ~1 per minute
    d["Occupancy"] = d.Occupancy.round().astype(int)
    m = d.index.hour * 60 + d.index.minute
    d["drh15"], d["drh30"] = d.Humidity.diff(15), d.Humidity.diff(30)
    d["dco2_15"], d["dco2_30"] = d.CO2.diff(15), d.CO2.diff(30)
    d["sin"], d["cos"] = np.sin(2 * np.pi * m / 1440), np.cos(2 * np.pi * m / 1440)
    d["work"] = (d.index.dayofweek < 5) & (d.index.hour >= 8) & (d.index.hour < 19)
    return d.dropna()


HUM = ["drh15", "drh30", "sin", "cos"]
HUM_CO2 = HUM + ["dco2_15", "dco2_30"]


def part_a() -> tuple[dict, pd.DataFrame]:
    tr = uci("datatraining")
    te = pd.concat([uci("datatest"), uci("datatest2")])
    res = {}
    for label, cols in [("humidity_trend", HUM), ("humidity_co2_trend", HUM_CO2)]:
        m = model().fit(tr[cols], tr.Occupancy)
        res[label] = scores(te.Occupancy, m.predict(te[cols]), te.work.values)
    # typical humidity rise in the first 30 min after people arrive
    arr = te.Occupancy.diff() == 1
    rise = [te.Humidity.iloc[i + 30] - te.Humidity.iloc[i] for i in np.flatnonzero(arr) if i + 30 < len(te)]
    res["humidity_rise_30min_after_arrival_pct"] = float(np.median(rise)) if rise else None
    return res, te


# ------------------------------------------------------------------ Part B
def sim_frame(weeks: int = 4) -> pd.DataFrame:
    b = Building(seed=C.SIM_SEED)
    rows = []
    for _ in range(weeks * WEEK):
        b.step()
        for rid, r in b.rooms.items():
            if r.kind == "office":
                rows.append((rid, b.minute, r.rh, int(r.occupied)))
    d = pd.DataFrame(rows, columns=["room", "minute", "Humidity", "Occupancy"])
    out = []
    for _, g in d.groupby("room"):
        g = g.sort_values("minute").copy()
        g["drh15"], g["drh30"] = g.Humidity.diff(15), g.Humidity.diff(30)
        tod = g.minute % 1440
        g["sin"], g["cos"] = np.sin(2 * np.pi * tod / 1440), np.cos(2 * np.pi * tod / 1440)
        day = (g.minute // 1440) % 7
        g["work"] = (day < 5) & (tod >= 8 * 60) & (tod < 19 * 60)
        out.append(g.dropna())
    return pd.concat(out)


def part_b(te_real: pd.DataFrame) -> dict:
    s = sim_frame()
    tr, te = s[s.minute < 2 * WEEK], s[s.minute >= 3 * WEEK]
    m = model().fit(tr[HUM], tr.Occupancy)
    arr = []
    for _, g in s.groupby("room"):
        g = g.reset_index(drop=True)
        for i in np.flatnonzero(g.Occupancy.diff() == 1):
            if i + 30 < len(g):
                arr.append(g.Humidity.iloc[i + 30] - g.Humidity.iloc[i])
    return {"sim_humidity_trend_on_sim": scores(te.Occupancy, m.predict(te[HUM]), te.work.values),
            "sim_trained_on_real_data": scores(te_real.Occupancy, m.predict(te_real[HUM]), te_real.work.values),
            "humidity_rise_30min_after_arrival_pct": float(np.median(arr))}


# ------------------------------------------------------------------ Part C
def part_c() -> dict:
    """Second opinion with and without the humidity features (sim, 15+ min without motion)."""
    b = Building(seed=C.SIM_SEED)
    n = 4 * WEEK + 1
    motion = {r: np.zeros(n, dtype=np.int8) for r in b.rooms}
    rh = {r: np.zeros(n) for r in b.rooms}
    occ = {r: np.zeros(n, dtype=np.int8) for r in b.rooms}
    for _ in range(4 * WEEK):
        b.step()
        for rid, room in b.rooms.items():
            motion[rid][b.minute], rh[rid][b.minute], occ[rid][b.minute] = room.motion, room.rh, room.occupied
    Xtr, ytr = build_dataset(motion, rh, occ, 0, 2 * WEEK)
    Xte, yte = build_dataset(motion, rh, occ, 3 * WEEK, 4 * WEEK, min_idle=15)
    keep = [i for i in range(Xtr.shape[1]) if i not in (4, 5)]      # 4, 5 = humidity change
    res = {}
    for label, cols in [("with_humidity", list(range(Xtr.shape[1]))), ("motion_history_only", keep)]:
        m = model().fit(Xtr[:, cols], ytr)
        res[label] = scores(yte, m.predict(Xte[:, cols]))["all"]
    return res


def main() -> None:
    a, te_real = part_a()
    res = {"uci_real": a, "simulator": part_b(te_real), "second_opinion_ablation": part_c()}
    (ROOT / "ml" / "outputs" / "realdata_check.json").write_text(json.dumps(res, indent=2))

    def line(label: str, s: dict) -> None:
        print(f"  {label:38s}" + "  ".join(f"{k}: bal.acc {100 * v['balanced_accuracy']:5.1f}%  recall {100 * v['recall']:5.1f}%  "
                                          f"prec {100 * v['precision']:5.1f}%" for k, v in s.items()))
    print("A) Real UCI office (test files)")
    line("humidity trend", a["humidity_trend"])
    line("humidity + CO2 trend", a["humidity_co2_trend"])
    print("B) Simulator")
    line("humidity trend (sim -> sim)", res["simulator"]["sim_humidity_trend_on_sim"])
    line("humidity trend (sim -> real)", res["simulator"]["sim_trained_on_real_data"])
    print(f"   humidity rise 30 min after arrival: real {a['humidity_rise_30min_after_arrival_pct']:.2f} %RH, "
          f"sim {res['simulator']['humidity_rise_30min_after_arrival_pct']:.2f} %RH")
    print("C) Second opinion, sim, moments with 15+ min without motion")
    for k, v in res["second_opinion_ablation"].items():
        print(f"  {k:22s} recall {100 * v['recall']:5.1f}%  precision {100 * v['precision']:5.1f}%  bal.acc {100 * v['balanced_accuracy']:5.1f}%")


if __name__ == "__main__":
    main()
