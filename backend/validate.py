"""Strict validation of telemetry messages before the back end uses them.

Messages that are not valid JSON objects with the expected keys and types are
dropped, so a broken or malicious message cannot crash the brain or reach the
rule engine.
"""

from __future__ import annotations

import json
from numbers import Real

FLAGS = ("motion", "window", "light", "ac")


def parse_telemetry(payload: bytes, allowed_rooms) -> dict | None:
    try:
        return _parse(payload, allowed_rooms)
    except Exception:          # any unexpected shape -> drop the message
        return None


def _parse(payload: bytes, allowed_rooms) -> dict | None:
    try:
        t = json.loads(payload)
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(t, dict) or not isinstance(t.get("room"), str) or t["room"] not in allowed_rooms:
        return None
    for key in FLAGS:
        if t.get(key) not in (0, 1) or isinstance(t.get(key), bool):
            return None
    lux = t.get("lux")
    if not isinstance(lux, Real) or isinstance(lux, bool) or not 0 <= lux <= 200_000:
        return None
    for key in ("temp", "rh"):                     # may be null if a sensor failed
        v = t.get(key)
        if v is not None and (not isinstance(v, Real) or isinstance(v, bool) or not -50 <= v <= 150):
            return None
    return t
