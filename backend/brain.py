"""EcoTwin back end ("the brain").

Listens to all room telemetry over MQTT, stores it in SQLite, runs the rule
engine once per simulated minute, sends commands back to the rooms and
publishes every decision with its reason.

Rooms of the simulated office floor (R01-R10) are evaluated once per simulated
minute. The Wokwi ESP32 board's room (WK10) is linked to the Manager room (R10):
the simulator uses its motion sensor and window switch there, and the light and
AC chosen for R10 are sent back to its relays. The LED panel of the board
(WK1-WK9) mirrors the light and AC of rooms R01-R09. A Wokwi room that is not
linked would be evaluated at once for every message (time counted in seconds).

Topics
  in : ecotwin/<room>/telemetry
  out: ecotwin/<room>/cmd           {"light": 0/1, "ac": 0/1}
       ecotwin/system/decision      one decision-log entry

Usage: .venv/bin/python -m backend.brain [--db data/ecotwin.db]
"""

from __future__ import annotations

import os

# The AI models predict only a few rows per simulated minute. With the default
# OpenMP settings their worker threads busy-wait on every core between calls,
# which slows down everything else on the computer (e.g. the Wokwi simulator in
# the browser). One thread is fast enough. Must be set before the models load.
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("KMP_BLOCKTIME", "0")

import argparse
import json
import sqlite3
import threading
import time
from pathlib import Path

import paho.mqtt.client as mqtt

from backend import config as C
from backend.rules import RuleEngine
from backend.ai_preheat import OnlinePredictor
from backend.occupancy_ai import OnlineOccupancy
from backend.scheduler import asap, plan
from backend.forecast import forecast_next
from backend.validate import parse_telemetry

from threadpoolctl import threadpool_limits

threadpool_limits(1)        # also for OpenMP runtimes that were loaded before the line above

ROOT = Path(__file__).resolve().parents[1]

SCHEMA = """
CREATE TABLE IF NOT EXISTS telemetry (
    minute INTEGER, clock TEXT, room TEXT, temp REAL, rh REAL, lux REAL,
    motion INTEGER, window INTEGER, light INTEGER, ac INTEGER, power_w REAL,
    PRIMARY KEY (minute, room));
CREATE TABLE IF NOT EXISTS decisions (
    minute INTEGER, clock TEXT, room TEXT, name TEXT, rule TEXT,
    action TEXT, reason TEXT, power_kw REAL);
CREATE TABLE IF NOT EXISTS device_telemetry (
    ts REAL, clock TEXT, room TEXT, temp REAL, rh REAL, lux REAL,
    motion INTEGER, window INTEGER, light INTEGER, ac INTEGER, power_w REAL);
CREATE TABLE IF NOT EXISTS forecast (
    hour INTEGER PRIMARY KEY, clock_hour INTEGER, kwh REAL, made_at INTEGER);
CREATE TABLE IF NOT EXISTS flex_status (
    minute INTEGER PRIMARY KEY, clock TEXT, loads TEXT, power_w REAL);
CREATE TABLE IF NOT EXISTS flex_plan (
    plan_minute INTEGER, fid TEXT, name TEXT, slot INTEGER, clock_hour INTEGER, on_ INTEGER);
CREATE TABLE IF NOT EXISTS ai_pred (
    room TEXT PRIMARY KEY, minute INTEGER, p REAL);
CREATE TABLE IF NOT EXISTS occ_pred (
    room TEXT PRIMARY KEY, minute INTEGER, p REAL);
CREATE TABLE IF NOT EXISTS device_mirror (
    room TEXT PRIMARY KEY, src TEXT, light INTEGER, ac INTEGER, ts REAL);
CREATE TABLE IF NOT EXISTS device_decisions (
    ts REAL, clock TEXT, room TEXT, name TEXT, rule TEXT, action TEXT, reason TEXT);
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "ecotwin.db"))
    ap.add_argument("--reset", action="store_true", help="delete old data at start")
    ap.add_argument("--no-ai", action="store_true", help="run with rules only")
    a = ap.parse_args()

    Path(a.db).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(a.db, check_same_thread=False)
    db.executescript(SCHEMA)
    if a.reset:
        db.executescript("DELETE FROM telemetry; DELETE FROM decisions; DELETE FROM ai_pred; DELETE FROM occ_pred; "
                         "DELETE FROM flex_status; DELETE FROM flex_plan; DELETE FROM forecast; "
                         "DELETE FROM device_telemetry; DELETE FROM device_decisions; DELETE FROM device_mirror;")
        db.commit()
    engine = RuleEngine()
    device_engine = RuleEngine(vacancy=C.DEVICE_VACANCY_S, ac_vacancy=C.DEVICE_AC_VACANCY_S,
                               unit="s", arrival=True)
    n_rooms = len(C.ROOMS)

    # AI pre-heating model (trained by backend/train_preheat.py)
    model_path = ROOT / C.PREHEAT_MODEL
    model = None
    if model_path.exists() and not a.no_ai:
        import joblib
        model = joblib.load(model_path)
        print(f"AI pre-heating model loaded (threshold p >= {C.PREHEAT_P})", flush=True)
    else:
        print("AI pre-heating is OFF (no model or --no-ai)", flush=True)
    predictor: list[OnlinePredictor | None] = [None]
    fc_path = ROOT / "backend" / "models" / "forecast_model.joblib"
    fc_model = None
    if fc_path.exists():
        import joblib
        fc_model = joblib.load(fc_path)      # our own locally trained model file (trusted)
        print("Energy forecast model loaded", flush=True)
    # AI second opinion: is a room still occupied although the PIR is silent?
    occ_path = ROOT / "backend" / "models" / "occupancy_model.joblib"
    occupancy: OnlineOccupancy | None = None
    if occ_path.exists() and not a.no_ai:
        import joblib
        occupancy = OnlineOccupancy(joblib.load(occ_path))   # our own locally trained model (trusted)
        print(f"AI occupancy second opinion loaded (occupied if p >= {C.OCCUPIED_P})", flush=True)

    def load_history(first_minute: int) -> OnlinePredictor:
        """Replay the motion history of the building up to `first_minute`.
        In a real building this history would come from the BMS database."""
        import numpy as np
        from simulator.building import Building
        b = Building(seed=C.SIM_SEED)
        hist = {rid: np.zeros(first_minute, dtype=np.int8) for rid in b.rooms}
        while b.minute < first_minute - 1:
            b.step()
            for rid, r in b.rooms.items():
                hist[rid][b.minute] = int(r.motion)
        print(f"AI history loaded: {first_minute // 1440} days of motion data", flush=True)
        return OnlinePredictor(model, hist)
    buffer: dict[int, dict[str, dict]] = {}     # minute -> room -> telemetry
    lock = threading.Lock()

    def handle_device(client, t: dict) -> None:
        """Wokwi ESP32 rooms: real time, one decision round per message."""
        now = time.time()
        t["minute"] = int(now)                       # seconds for this engine
        t["clock"] = time.strftime("%H:%M:%S")
        t["name"] = C.DEVICE_ROOMS[t["room"]]
        if t["room"] in C.DEVICE_LINK:
            # linked to a room of the virtual building: the simulator uses its sensors
            # and EcoTwin decides there; only store the reading (online status)
            db.execute("INSERT INTO device_telemetry VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                       (now, t["clock"], t["room"], t["temp"], t["rh"], t["lux"], t["motion"],
                        t["window"], t["light"], t["ac"], 0))
            db.commit()
            return
        power = (C.LIGHT_KW if t["light"] else 0) + (C.AC_KW if t["ac"] else 0)
        db.execute("INSERT INTO device_telemetry VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                   (now, t["clock"], t["room"], t["temp"], t["rh"], t["lux"], t["motion"],
                    t["window"], t["light"], t["ac"], power * 1000))
        commands, decisions = device_engine.decide([t])
        for rid, cmd in commands.items():
            client.publish(f"{C.TOPIC_ROOT}/{rid}/cmd", json.dumps(cmd), qos=1)
        for d in decisions:
            db.execute("INSERT INTO device_decisions VALUES (?,?,?,?,?,?,?)",
                       (now, d["clock"], d["room"], d["name"], d["rule"], d["action"], d["reason"]))
            client.publish(f"{C.TOPIC_ROOT}/system/decision", json.dumps(d))
            print(f"{d['clock']}  {d['name']:12s} {d['rule']}  {d['action']:9s} {d['reason']}", flush=True)
        db.commit()

    mirror = {"state": {}, "resent": 0.0}            # Wokwi mirror room -> (light, ac)
    mirrored = {src: dev for dev, src in C.DEVICE_MIRROR.items()}

    def send_mirror(client, dev: str, want: tuple[int, int]) -> None:
        client.publish(f"{C.TOPIC_ROOT}/{dev}/cmd", json.dumps({"light": want[0], "ac": want[1]}), qos=1)

    def update_mirror(client, t: dict) -> None:
        """Copy the light and AC of a virtual-building room to its LEDs on the Wokwi board."""
        dev = mirrored[t["room"]]
        want = (int(t["light"]), int(t["ac"]))
        if mirror["state"].get(dev) != want:
            mirror["state"][dev] = want
            send_mirror(client, dev, want)
            db.execute("INSERT OR REPLACE INTO device_mirror VALUES (?,?,?,?,?)",
                       (dev, t["room"], want[0], want[1], time.time()))
        if time.time() - mirror["resent"] > C.MIRROR_RESEND_S:   # e.g. the board was restarted
            mirror["resent"] = time.time()
            for d, w in mirror["state"].items():
                send_mirror(client, d, w)

    sim_rooms = {rid for rid, _, _ in C.ROOMS}
    flex = {"plan": {}, "start": -1}

    def log_decision(client, d: dict) -> None:
        db.execute("INSERT INTO decisions VALUES (?,?,?,?,?,?,?,?)",
                   (d["minute"], d["clock"], d["room"], d["name"], d["rule"],
                    d["action"], d["reason"], d["power_kw"]))
        client.publish(f"{C.TOPIC_ROOT}/system/decision", json.dumps(d))
        print(f"{d['clock']}  {d['name']:10s} {d['rule']}  {d['action']:9s} {d['reason']}", flush=True)

    def hourly_history() -> dict[int, float]:
        rows = db.execute("SELECT minute / 60, SUM(power_w) / 60000.0 FROM telemetry "
                          "GROUP BY minute / 60").fetchall()
        return {int(h): float(kwh) for h, kwh in rows}

    def update_forecast(m: int) -> list[float] | None:
        """Forecast the next 24 hours of room energy (kWh per hour) and store it."""
        if fc_model is None:
            return None
        h0 = m // 60
        hist = {h: v for h, v in hourly_history().items() if h < h0}
        fc = forecast_next(fc_model, hist, h0)
        db.executemany("INSERT OR REPLACE INTO forecast VALUES (?,?,?,?)",
                       [(h0 + k, (h0 + k) % 24, v, m) for k, v in enumerate(fc)])
        return fc

    def make_flex_plan(client, m: int, clock: str) -> None:
        """Daily tariff plan for the flexible loads (MILP), made at PLAN_HOUR."""
        fc = update_forecast(m)
        rows = db.execute("SELECT minute, SUM(power_w) FROM telemetry WHERE minute > ? AND minute <= ? "
                          "GROUP BY minute", (m - 1440, m)).fetchall()
        per_hour: dict[int, list[float]] = {}
        for minute, w in rows:                     # yesterday's room power -> forecast
            per_hour.setdefault(((minute - (m - 1440)) // 60) % 24, []).append(w / 1000)
        known = [sum(v) / len(v) for v in per_hour.values()]
        fill = sum(known) / len(known) if known else 0.0
        base = [sum(per_hour[k]) / len(per_hour[k]) if k in per_hour else fill for k in range(24)]
        if fc is not None:
            base = fc                              # kWh per hour = average kW in that hour
        sched, status = plan(base)
        if not sched:
            print(f"{clock}  Tariff plan failed ({status})", flush=True)
            return
        flex["plan"], flex["start"] = sched, m
        hours = [(C.PLAN_HOUR + k) % 24 for k in range(24)]
        price = [C.PRICE[C.tariff_band(h)] for h in hours]
        base_sched = asap()
        db.execute("DELETE FROM flex_plan")
        for fid, row in sched.items():
            spec = C.FLEX_LOADS[fid]
            db.executemany("INSERT INTO flex_plan VALUES (?,?,?,?,?,?)",
                           [(m, fid, spec["name"], k, hours[k], row[k]) for k in range(24)])
            cost = sum(spec["power"] * price[k] for k in range(24) if row[k])
            cost0 = sum(spec["power"] * price[k] for k in range(24) if base_sched[fid][k])
            run = [f"{hours[k]:02d}" for k in range(24) if row[k]]
            log_decision(client, {
                "minute": m, "clock": clock, "room": fid, "name": spec["name"], "rule": "R6",
                "action": "PLAN " + ",".join(run) + "h",
                "reason": f"Tariff plan: {cost:.0f} TL instead of {cost0:.0f} TL if started at once",
                "power_kw": 0.0})

    def flex_commands(client, m: int) -> None:
        if not flex["plan"]:
            return
        k = (m - flex["start"]) // 60
        cmd = {fid: (row[k] if 0 <= k < 24 else 0) for fid, row in flex["plan"].items()}
        client.publish(f"{C.TOPIC_ROOT}/flex/cmd", json.dumps(cmd), qos=1)

    def handle_flex_status(msg) -> None:
        try:
            f = json.loads(msg.payload)
        except (ValueError, UnicodeDecodeError):
            return
        if (not isinstance(f, dict) or not isinstance(f.get("minute"), int)
                or not isinstance(f.get("loads"), dict) or not set(f["loads"]) <= set(C.FLEX_LOADS)
                or not isinstance(f.get("power_w"), (int, float))):
            return
        with lock:
            db.execute("INSERT OR REPLACE INTO flex_status VALUES (?,?,?,?)",
                       (f["minute"], str(f.get("clock", ""))[:16], json.dumps(f["loads"]), f["power_w"]))

    def on_message(client, userdata, msg):
        try:
            process(client, msg)
        except Exception as exc:                      # never let one bad message stop the brain
            print(f"Dropped message on {msg.topic}: {exc!r}", flush=True)

    def process(client, msg):
        if msg.topic == f"{C.TOPIC_ROOT}/flex/telemetry":
            handle_flex_status(msg)
            return
        t = parse_telemetry(msg.payload, set(C.DEVICE_ROOMS) | sim_rooms)
        if t is None:
            print(f"Dropped invalid message on {msg.topic}", flush=True)
            return
        with lock:
            if t["room"] in C.DEVICE_ROOMS:
                handle_device(client, t)
                return
            if not all(k in t for k in ("minute", "clock", "name", "power_w")):
                return
            db.execute(
                "INSERT OR REPLACE INTO telemetry VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (t["minute"], t["clock"], t["room"], t["temp"], t["rh"], t["lux"],
                 t["motion"], t["window"], t["light"], t["ac"], t["power_w"]))
            buffer.setdefault(t["minute"], {})[t["room"]] = t
            if t["room"] in mirrored:
                update_mirror(client, t)
            ready = sorted(m for m, rooms in buffer.items() if len(rooms) == n_rooms)
            for m in ready:
                readings = list(buffer.pop(m).values())
                preds = None
                if model is not None:
                    if predictor[0] is None:
                        predictor[0] = load_history(m)
                    preds = predictor[0].update(readings)
                    db.executemany("INSERT OR REPLACE INTO ai_pred VALUES (?,?,?)",
                                   [(rid, m, float(p)) for rid, p in preds.items()])
                occ = None
                if occupancy is not None:
                    occ = occupancy.update(readings)
                    db.executemany("INSERT OR REPLACE INTO occ_pred VALUES (?,?,?)",
                                   [(rid, m, float(p)) for rid, p in occ.items()])
                commands, decisions = engine.decide(readings, preds, occupancy=occ)
                for rid, cmd in commands.items():
                    client.publish(f"{C.TOPIC_ROOT}/{rid}/cmd", json.dumps(cmd), qos=1)
                for d in decisions:
                    log_decision(client, d)
                # tariff planning of the flexible loads (also updates the forecast)
                if m % 1440 == C.PLAN_HOUR * 60 and (m // 1440) % 7 < 5:
                    make_flex_plan(client, m, readings[0]["clock"])
                elif m % 60 == 0:
                    update_forecast(m)
                flex_commands(client, m)
                # tell the simulator that minute m is done (its commands were sent first)
                client.publish(f"{C.TOPIC_ROOT}/system/ack", json.dumps({"minute": m}), qos=1)
            db.commit()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="ecotwin-brain")
    client.on_message = on_message
    client.connect(C.BROKER_HOST, C.BROKER_PORT)
    client.subscribe(f"{C.TOPIC_ROOT}/+/telemetry")   # includes ecotwin/flex/telemetry
    print(f"EcoTwin brain listening on {C.BROKER_HOST}:{C.BROKER_PORT}, saving to {a.db}")
    try:
        client.loop_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
