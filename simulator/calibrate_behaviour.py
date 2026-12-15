"""Calibrate occupant behaviour of the simulator on two more real office datasets.

1. Sitting still (PIR misses a present person) - Aalborg offices (Melgaard et
   al., Data in Brief 2024): camera people count vs. PIR-based "room active"
   signal (10-minute hold), weekdays 07-19. Target: share of occupied time the
   PIR signal says "empty". The simulator's start chance and length of a
   sitting-still period are tuned so that the same measure, computed on the
   simulated building, matches the real one.
2. Window opening - Vienna single-occupancy offices O2-O4 (Mahdavi et al.,
   Sci. Data 2019), manual windows: openings per occupied hour and open time
   (10th and 90th percentile), per month and for the heating season Oct-Apr.
   The simulator uses the heating-season values all year (see vienna_windows).
3. Leaving the light on - Vienna offices + UCI Belgium office: share of
   departures after which the light is still fully on 15-30 minutes later.

4. Daily schedule - Aalborg camera data, 522 complete weekdays x offices:
   the SHAPE of arrival, leaving and lunch times (how much they vary around
   the typical time, as quantiles), lunch frequency and length, and other
   absences of 10+ minutes during the day. Danish offices start and finish
   earlier than Turkish ones, so the quantiles are centred on Turkish office
   hours: 08:30 start, 12:30 lunch, 17:30 end (public-sector hours
   08:30-12:30 / 13:00-17:30, the usual Turkish office day).

Results are written to simulator/calibration.json.

Usage: .venv/bin/python -m simulator.calibrate_behaviour
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CAL = Path(__file__).resolve().parent / "calibration.json"
AAL = ROOT / "data" / "raw" / "aalborg_offices" / "dataset__2023_02_27__2023_12_31.csv"
VIE = ROOT / "data" / "raw" / "vienna_offices"
UCI = ROOT / "data" / "raw" / "occupancy_detection"
VIENNA_OFFICES = ("o2", "o3", "o4")


def vienna(name: str) -> pd.DataFrame:
    x = pd.read_csv(VIE / name)
    x.index = pd.to_datetime(x.iloc[:, 0], format="%d/%m/%Y %H:%M")
    x = x.iloc[:, 1:]
    x.columns = [c.split(" ")[0] for c in x.columns]
    return x


def aalborg_pir_miss() -> float:
    cols = ["timestamp"] + [f"Room{r}:{c}" for r in "ABCDEF" for c in ("People__amount", "Room__active")]
    d = pd.read_csv(AAL, sep=";", na_values=["#N/A"], usecols=cols)
    d.index = pd.to_datetime(d.timestamp.str.slice(0, 19))
    d = d[~d.index.duplicated()]
    work = (d.index.day_of_week < 5) & (d.index.hour >= 7) & (d.index.hour < 19)
    occ = miss = 0
    for r in "ABCDEF":
        p, a = d[f"Room{r}:People__amount"], d[f"Room{r}:Room__active"]
        present = (p > 0) & a.notna() & work
        occ += present.sum()
        miss += (present & (a == 0)).sum()
    return miss / occ


def simulated_pir_miss(start_p: float, len_min: int, len_span: int, seeds=(42, 43), days=10) -> float:
    import simulator.building as B
    B.STILL.update(start_p=start_p, len_min=len_min, len_span=len_span)
    occ = miss = 0
    for seed in seeds:
        b, last = B.Building(seed=seed), {}
        for _ in range(days * 1440):
            b.step({})
            m = b.minute % 1440
            for rid, r in b.rooms.items():
                if r.motion:
                    last[rid] = b.minute
                if r.kind == "office" and r.occupied and b.is_workday and 7 * 60 <= m < 19 * 60:
                    occ += 1
                    miss += b.minute - last.get(rid, -99) >= 10    # PIR "room active" hold: 10 min
    return miss / occ


CONDITIONED_MONTHS = (10, 11, 12, 1, 2, 3, 4)   # Vienna heating season


def vienna_windows() -> dict:
    """Window use per month, plus "conditioned": the heating-season months pooled.
    The Vienna offices have no AC, so in summer people keep windows open for hours
    to cool down. In an air-conditioned office an open window wastes conditioned air
    in every season, like in the Vienna heating season, so the simulator uses the
    pooled heating-season behaviour all year."""
    win, occ = vienna("02_win.csv"), vienna("01_occ.csv")
    out = {}
    for month in list(range(1, 13)) + ["conditioned"]:
        opens = occ_h = 0
        durations = []
        for o in VIENNA_OFFICES:
            sel = (win.index.month.isin(CONDITIONED_MONTHS) if month == "conditioned"
                   else win.index.month == month)
            open_ = (win.loc[sel, [c for c in win.columns if c.startswith(o)]] < 1).any(axis=1)
            present = occ.loc[sel, o] > 0
            opens += (open_ & ~open_.shift(1, fill_value=False) & present).sum()
            occ_h += occ.loc[sel, o].sum() * 0.25           # occupancy = share of each 15-min slot
            run = 0
            for v in open_.to_numpy():
                if v:
                    run += 1
                elif run:
                    durations.append(run * 15)
                    run = 0
        p10, p90 = np.percentile(durations, [10, 90])
        out[str(month)] = {"opens_per_occupied_h": round(opens / occ_h, 4),
                           "open_min_p10": float(p10), "open_min_p90": float(p90), "n_openings": int(opens)}
    return out


def light_left_on() -> tuple[int, int]:
    occ, lig = vienna("01_occ.csv"), vienna("03_light.csv")
    left = total = 0
    for o in VIENNA_OFFICES:
        p = occ[o].to_numpy()
        light = lig[[c for c in lig.columns if c.startswith(o)]].max(axis=1).to_numpy()
        for i in range(1, len(p) - 2):
            if p[i - 1] > 0 and p[i] == 0 and p[i + 1] == 0 and light[i - 1] > 0:
                total += 1
                left += light[i + 1] >= 0.99      # still fully on 15-30 min after leaving
    df = pd.concat([pd.read_csv(UCI / f, index_col=0) for f in ("datatraining.txt", "datatest.txt", "datatest2.txt")])
    df["date"] = pd.to_datetime(df["date"])
    df = df.drop_duplicates("date").set_index("date").sort_index()
    for _, g in df[df.index.day_of_week < 5].groupby(df[df.index.day_of_week < 5].index.date):
        o = g[g.Occupancy == 1]
        if o.empty or g.index.max().hour < 20:
            continue
        t = o.index.max()
        after = g[(g.index > t + pd.Timedelta("25min")) & (g.index <= t + pd.Timedelta("35min"))]
        if not after.empty:
            total += 1
            left += bool((after.Light > 200).all())
    return left, total


TURKISH_HOURS = {"arrival": 8 * 60 + 30, "lunch": 12 * 60 + 30, "leave": 17 * 60 + 30}
QS = list(range(0, 101, 5))         # quantiles stored for sampling


def aalborg_schedule() -> dict:
    cols = ["timestamp"] + [f"Room{r}:People__amount" for r in "ABCDEF"]
    d = pd.read_csv(AAL, sep=";", na_values=["#N/A"], usecols=cols)
    d.index = pd.to_datetime(d.timestamp.str.slice(0, 19))
    d = d[~d.index.duplicated()]
    arr, lv, l_start, l_len, absn, ab_len = [], [], [], [], [], []
    days = lunch_days = 0
    for r in "ABCDEF":
        p = d[f"Room{r}:People__amount"]
        for day, g in p.groupby(p.index.date):
            if pd.Timestamp(day).day_of_week >= 5 or len(g) < 280 or g.isna().any():
                continue
            occ = (g > 0).astype(int)
            run = (occ.rolling(3).sum() == 3).to_numpy()    # presence of 15+ min (drops short visits)
            if not run.any():
                continue
            t = np.array([x.hour * 60 + x.minute for x in g.index])
            i = np.where(run)[0]
            i0, i1 = i[0] - 2, i[-1]
            arr.append(t[i0])
            lv.append(t[i1] + 5)
            days += 1
            o = occ.to_numpy()
            gaps, s = [], None
            for k in range(i0, i1 + 1):
                if not o[k] and s is None:
                    s = k
                if o[k] and s is not None:
                    gaps.append((t[s], (k - s) * 5))
                    s = None
            lunch = [x for x in gaps if 11 * 60 <= x[0] <= 14 * 60 and x[1] >= 15]
            lb = max(lunch, key=lambda x: x[1]) if lunch else None
            if lb:
                lunch_days += 1
                l_start.append(lb[0])
                l_len.append(lb[1])
            other = [x for x in gaps if x is not lb and x[1] >= 10]
            absn.append(len(other))
            ab_len += [x[1] for x in other]
    q = lambda v, centre: [float(x) for x in np.percentile(np.array(v) - np.median(v), QS) + centre]
    return {
        "source": "Aalborg offices (camera), shape centred on Turkish office hours 08:30 / 12:30 / 17:30",
        "n_days": days,
        "aalborg_median_arrival_min": float(np.median(arr)), "aalborg_median_leave_min": float(np.median(lv)),
        "aalborg_median_lunch_min": float(np.median(l_start)),
        "arrival_q": q(arr, TURKISH_HOURS["arrival"]), "leave_q": q(lv, TURKISH_HOURS["leave"]),
        "lunch_start_q": q(l_start, TURKISH_HOURS["lunch"]),
        "lunch_len_q": [float(x) for x in np.percentile(l_len, QS)],
        "lunch_probability": lunch_days / days,
        "absences_per_day": float(np.mean(absn)),
        "absence_len_q": [float(x) for x in np.percentile(ab_len, QS)],
    }


def main() -> None:
    cal = json.loads(CAL.read_text())

    sch = aalborg_schedule()
    for k in [k for k in cal if k.startswith(("arrival", "leave", "lunch", "n_days"))] + ["source"]:
        cal.pop(k, None)
    cal["schedule"] = sch
    hm = lambda m: f"{int(m) // 60:02d}:{int(m) % 60:02d}"
    print(f"Aalborg schedule from {sch['n_days']} office days: median arrival {hm(sch['aalborg_median_arrival_min'])}, "
          f"lunch {hm(sch['aalborg_median_lunch_min'])} ({sch['lunch_probability']:.0%} of days), "
          f"leave {hm(sch['aalborg_median_leave_min'])}; {sch['absences_per_day']:.1f} other absences a day")
    CAL.write_text(json.dumps(cal, indent=2))      # the still-sitting search below uses this schedule
    import importlib
    import simulator.building
    importlib.reload(simulator.building)

    target = aalborg_pir_miss()
    print(f"Aalborg: present but PIR says empty {target:.2%} of occupied time")
    best = None
    for start_p in (0.0008, 0.0010, 0.0013, 0.0016, 0.0020):
        for len_min, len_span in ((12, 15), (15, 15), (15, 10)):
            sim = simulated_pir_miss(start_p, len_min, len_span)
            if best is None or abs(sim - target) < abs(best[0] - target):
                best = (sim, start_p, len_min, len_span)
    sim, start_p, len_min, len_span = best
    cal["still"] = {"start_p": start_p, "len_min": len_min, "len_span": len_span,
                    "source": "Aalborg camera vs PIR", "target_share": round(float(target), 4),
                    "simulated_share": round(float(sim), 4)}
    print(f"  -> sit still: chance {start_p}/min, {len_min}-{len_min + len_span} min (simulated {sim:.2%})")

    cal["windows"] = vienna_windows()
    nov = cal["windows"]["conditioned"]
    print(f"Vienna windows, heating season Oct-Apr (used all year): {nov['opens_per_occupied_h']:.3f} openings per occupied hour, "
          f"open {nov['open_min_p10']:.0f}-{nov['open_min_p90']:.0f} min")

    left, total = light_left_on()
    cal["p_forget_light"] = round(left / total, 4)
    cal["p_forget_light_source"] = f"Vienna + UCI: light still on 15-30 min after {left} of {total} departures"
    print(f"Light left on after {left} of {total} departures -> {left / total:.1%}")

    CAL.write_text(json.dumps(cal, indent=2))
    print(f"Saved to {CAL.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
