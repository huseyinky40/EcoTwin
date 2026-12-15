"""Run the building simulator live over MQTT.

Every simulated minute it publishes one telemetry message per room to
    ecotwin/<room>/telemetry
and it applies the commands that the EcoTwin back end sends to
    ecotwin/<room>/cmd     e.g. {"light": 0, "ac": 1}

Usage:  .venv/bin/python -m simulator.run_live [--speed 60] [--start "Mon 07:30"]
        --speed = simulated minutes per real second (60 -> one hour per minute)
"""

from __future__ import annotations

import argparse
import json
import threading
import time

import paho.mqtt.client as mqtt

from backend import config as C
from backend.validate import parse_telemetry
from simulator.building import Building

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def parse_start(text: str) -> int:
    day, hm = text.split()
    h, m = hm.split(":")
    return DAYS.index(day) * 1440 + int(h) * 60 + int(m)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--speed", type=float, default=60.0, help="simulated minutes per real second")
    ap.add_argument("--start", default="Mon 07:30")
    ap.add_argument("--week", type=int, default=2,
                    help="week to start in (0-based); the AI model was trained on weeks 0-1")
    ap.add_argument("--minutes", type=int, default=0, help="stop after this many simulated minutes (0 = run forever)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--flex-auto", action="store_true",
                    help="flexible loads start at once (no EcoTwin tariff planning)")
    a = ap.parse_args()

    start = a.week * 7 * 1440 + parse_start(a.start)
    b = Building(seed=a.seed)
    while b.minute < start:          # fast-forward without control
        b.step()
    b.flex_auto = a.flex_auto        # otherwise the loads follow the EcoTwin tariff plan

    # live Wokwi rooms linked to rooms of the building: last message and last motion
    link = {dev: {"seen": 0.0, "motion": 0.0, "window": 0} for dev in C.DEVICE_LINK}

    def update_links() -> None:
        now = time.time()
        for dev, rid in C.DEVICE_LINK.items():
            s = link[dev]
            if now - s["seen"] < C.LINK_TIMEOUT_S:
                b.linked[rid] = {"present": now - s["motion"] < C.LINK_HOLD_S, "window": s["window"]}
            elif b.linked.pop(rid, None) is not None:
                print(f"{rid}: Wokwi board offline, the room is simulated again", flush=True)

    pending: dict[str, dict] = {}
    lock = threading.Lock()
    acked = {"minute": -1}
    ack_event = threading.Event()

    def on_message(client, userdata, msg):
        # topics: ecotwin/<room>/cmd {"light":0/1,"ac":0/1}  and  ecotwin/flex/cmd {"EV1":0/1,...}
        rid = msg.topic.split("/")[1]
        if rid in link and msg.topic.endswith("/telemetry"):
            t = parse_telemetry(msg.payload, C.DEVICE_LINK)
            if t is not None:
                link[rid]["seen"] = time.time()
                link[rid]["window"] = t["window"]
                if t["motion"]:
                    link[rid]["motion"] = time.time()
            return
        if msg.topic == f"{C.TOPIC_ROOT}/system/ack":
            try:
                acked["minute"] = int(json.loads(msg.payload)["minute"])
            except (ValueError, KeyError, TypeError, UnicodeDecodeError):
                return
            ack_event.set()
            return
        try:
            cmd = json.loads(msg.payload)
        except (ValueError, UnicodeDecodeError):
            return
        if not isinstance(cmd, dict):
            return
        if rid == "flex":
            allowed, key = set(C.FLEX_LOADS), "FLEX"
        elif rid in b.rooms:
            allowed, key = {"light", "ac"}, rid
        else:
            return
        cmd = {k: int(v) for k, v in cmd.items() if k in allowed and v in (0, 1) and not isinstance(v, bool)}
        with lock:
            pending.setdefault(key, {}).update(cmd)

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="ecotwin-building-sim")
    client.on_message = on_message
    client.connect(C.BROKER_HOST, C.BROKER_PORT)
    client.subscribe(f"{C.TOPIC_ROOT}/+/cmd", qos=1)
    client.subscribe(f"{C.TOPIC_ROOT}/system/ack", qos=1)
    for dev in C.DEVICE_LINK:
        client.subscribe(f"{C.TOPIC_ROOT}/{dev}/telemetry")
    client.loop_start()
    print(f"Building simulator running at {a.speed:g}x from {b.clock()} (Ctrl+C to stop)")

    done = 0
    sync = True          # wait for the brain each minute; switched off if no brain answers
    misses = 0
    try:
        while a.minutes == 0 or done < a.minutes:
            with lock:
                commands, pending = dict(pending), {}
            update_links()
            b.step(commands)
            for rid in b.rooms:
                client.publish(f"{C.TOPIC_ROOT}/{rid}/telemetry", json.dumps(b.telemetry(rid)))
            client.publish(f"{C.TOPIC_ROOT}/flex/telemetry", json.dumps(b.flex_telemetry()))
            client.publish(f"{C.TOPIC_ROOT}/sim/clock", json.dumps(
                {"clock": b.clock(), "minute": b.minute, "outdoor_temp": round(b.outdoor_temp(), 1)}),
                retain=True)
            done += 1
            started = time.time()
            if sync:
                # Lock-step: wait until the brain has processed this minute, so its
                # commands are applied in the next minute at any simulation speed.
                while acked["minute"] < b.minute and time.time() - started < 2.0:
                    ack_event.wait(0.05)
                    ack_event.clear()
                if acked["minute"] < b.minute:
                    misses += 1
                    if misses >= 3:
                        sync = False
                        print("No answer from the EcoTwin brain: running without waiting", flush=True)
                else:
                    misses = 0
            time.sleep(max(0.0, 1.0 / a.speed - (time.time() - started)))
    except KeyboardInterrupt:
        pass
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
