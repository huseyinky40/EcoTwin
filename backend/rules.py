"""EcoTwin rule engine.

Turns sensor readings into actions and explains every action.
It only uses what the sensors report (motion, light level, window, device
states), never the hidden "real" occupancy of the simulator.

Rules
  R1 Empty room : no motion for VACANCY_MIN min -> lights off; AC_VACANCY_MIN min -> AC off
                  (skipped if the AI second opinion says people are still in the room)
  R2 Daylight   : enough daylight while the light is on -> light off
  R3 Open window: window open while the AC is on        -> AC off (+ warning)
      ...and when the window is closed again while people are there -> AC back on
  R5 AI pre-heat: (optional) the AI predicts that the room will be used within
                   the next 90 min -> switch the AC on early and do not switch
                   it off during a short absence
  R4 Arrival    : (only for rooms run by the Wokwi ESP32, where nobody switches
                   devices by hand) motion in a dark room -> light on; motion in a
                   cold room with the window closed -> AC on
"""

from __future__ import annotations

from backend import config as C


class RuleEngine:
    def __init__(self, vacancy: int = C.VACANCY_MIN, ac_vacancy: int = C.AC_VACANCY_MIN,
                 unit: str = "min", arrival: bool = False) -> None:
        # Time is counted in "minute" units for the building simulator and in
        # seconds for the live Wokwi ESP32 unit (unit="s").
        self.vacancy, self.ac_vacancy, self.unit, self.arrival = vacancy, ac_vacancy, unit, arrival
        self.occupied_p = C.OCCUPIED_P      # second-opinion threshold
        self.last_motion: dict[str, int] = {}
        self.paused_by_window: dict[str, bool] = {}
        self.last_state: dict[str, tuple[int, int]] = {}
        self.last_switch_on: dict[str, int] = {}

    def decide(self, readings: list[dict], predictions: dict[str, float] | None = None,
               threshold: float = C.PREHEAT_P,
               occupancy: dict[str, float] | None = None) -> tuple[dict[str, dict], list[dict]]:
        """readings: one telemetry dict per room; predictions: optional AI
        probability that each room is used within the next 90 minutes.
        Returns (commands, decisions)."""
        commands: dict[str, dict] = {}
        decisions: list[dict] = []

        def act(t: dict, device: str, on: bool, rule: str, reason: str) -> None:
            commands.setdefault(t["room"], {})[device] = int(on)
            kw = C.LIGHT_KW if device == "light" else C.AC_KW
            decisions.append({
                "minute": t["minute"], "clock": t["clock"], "room": t["room"], "name": t["name"],
                "rule": rule, "action": f"{device.upper()} {'ON' if on else 'OFF'}",
                "reason": reason, "power_kw": kw if not on else -kw,
            })

        for t in readings:
            rid, now = t["room"], t["minute"]
            if t["motion"]:
                self.last_motion[rid] = now
            # A person switching a device on is also a sign of presence.
            prev = self.last_state.get(rid, (0, 0))
            if (t["light"] and not prev[0]) or (t["ac"] and not prev[1]):
                self.last_switch_on[rid] = now
            self.last_state[rid] = (t["light"], t["ac"])
            last_seen = max(self.last_motion.get(rid, -10**6), self.last_switch_on.get(rid, -10**6))
            idle = now - last_seen
            present = idle < self.vacancy

            # AI second opinion: the PIR is silent but people may be sitting still
            still_there = occupancy is not None and occupancy.get(rid, 0.0) >= self.occupied_p
            if still_there:
                present = True
                idle = 0

            # R3: open window while the AC is on
            if t["window"] and t["ac"]:
                act(t, "ac", False, "R3", "Window is open, heating would be wasted")
                self.paused_by_window[rid] = True
                continue
            if not t["window"] and self.paused_by_window.get(rid):
                self.paused_by_window[rid] = False
                if present and not t["ac"]:
                    act(t, "ac", True, "R3", "Window closed again, people are in the room")

            # R1: empty room (lights after VACANCY_MIN, AC after AC_VACANCY_MIN)
            if not present and t["light"]:
                act(t, "light", False, "R1", f"No motion for {min(idle, 999)} {self.unit}, room is empty")
            pred = (predictions or {}).get(rid, 0.0)
            # Adaptive AI: one probability per horizon -> pick the horizon the room
            # needs to warm up (estimated from its temperature).
            horizon = 90
            if isinstance(pred, dict):
                need = 0.0
                if t["temp"] is not None:
                    need = max(0.0, (C.PREHEAT_TARGET_C - t["temp"]) / C.HEAT_RATE_C_PER_MIN)
                horizon = min((h for h in sorted(pred) if h >= need), default=max(pred))
                p_use, p_long = pred[horizon], pred[max(pred)]
            else:
                p_use = p_long = pred
            expected = predictions is not None and p_use >= threshold
            keep_on = predictions is not None and p_long >= threshold
            if idle >= self.ac_vacancy and t["ac"] and not keep_on:
                act(t, "ac", False, "R1", f"No motion for {min(idle, 999)} {self.unit}, room is empty")
            if not present:
                # R5: AI pre-heating before people arrive
                if expected and not t["ac"] and not t["window"] and t["temp"] is not None:
                    if t["temp"] < C.AC_SETPOINT_C - 0.5:
                        act(t, "ac", True, "R5", f"AI expects people within {horizon} min (p={p_use:.2f}), pre-heating")
                    elif t["temp"] > C.AC_COOL_SETPOINT_C + 0.5:
                        act(t, "ac", True, "R5", f"AI expects people within {horizon} min (p={p_use:.2f}), pre-cooling")
                continue

            # R4: arrival (Wokwi unit only)
            if (self.arrival or t.get("linked")) and t["motion"]:
                if not t["light"] and t["lux"] < C.DARK_LUX:
                    act(t, "light", True, "R4", f"Motion in a dark room ({t['lux']:.0f} lux)")
                if not t["ac"] and not t["window"] and t["temp"] is not None:
                    if t["temp"] < C.AC_SETPOINT_C - 1:
                        act(t, "ac", True, "R4", f"Motion in a cold room ({t['temp']:.1f} °C)")
                    elif t["temp"] > C.AC_COOL_SETPOINT_C + 1:
                        act(t, "ac", True, "R4", f"Motion in a hot room ({t['temp']:.1f} °C)")

            # R2: daylight
            daylight = t["lux"] - (C.ARTIFICIAL_LUX if t["light"] else 0)
            if t["light"] and daylight >= C.DAYLIGHT_LUX:
                act(t, "light", False, "R2", f"Daylight is {daylight:.0f} lux, light not needed")

        return commands, decisions
