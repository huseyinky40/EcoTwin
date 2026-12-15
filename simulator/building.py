"""EcoTwin building simulator: an office floor with ten rooms.

Each simulated minute, every room gets:
  * occupancy from a daily schedule with randomness (arrival, lunch, leaving,
    meetings in meeting rooms),
  * PIR motion (people do not move every minute),
  * temperature from the ISO 13790 room heat model (outdoor temperature, sun,
    walls that store heat, air conditioner heating or cooling, open window, people),
  * humidity, daylight (real Istanbul sunlight of each day) + artificial light,
  * window openings,
  * occupant behaviour: people switch lights and the AC on when they arrive
    and sometimes forget to switch them off when they leave.

The same random numbers are drawn every minute whatever the controller does,
so a run with EcoTwin and a run without it see exactly the same people,
weather and windows. Only the device states differ.
"""

from __future__ import annotations

import json
import math
import random
from dataclasses import dataclass, field
from pathlib import Path

from backend import config as C

# Occupant schedule, from simulator/calibration.json (simulator/calibrate_behaviour.py):
# the shape of arrival, lunch and leaving times and the short absences during the
# day come from the Aalborg offices (camera data), centred on Turkish office hours.
# Each list holds the 0, 5, ..., 100 % quantiles; the defaults are only a fallback.
_CAL_FILE = Path(__file__).resolve().parent / "calibration.json"
_QS = [i / 20 for i in range(21)]
SCHEDULE = {
    "arrival_q": [8.5 * 60 + 25 * (q - 0.5) * 4 for q in _QS],
    "leave_q": [17.5 * 60 + 40 * (q - 0.5) * 4 for q in _QS],
    "lunch_start_q": [12.5 * 60 + 15 * (q - 0.5) * 4 for q in _QS],
    "lunch_len_q": [30 + 30 * q for q in _QS],
    "lunch_probability": 1.0, "absences_per_day": 0.0, "absence_len_q": [10 + 20 * q for q in _QS],
}
if _CAL_FILE.exists():
    SCHEDULE.update(json.loads(_CAL_FILE.read_text()).get("schedule", {}))
N_ABSENCE_SLOTS = 6     # up to 6 short absences a day (mean from the data)


def _quantile(table: list[float], u: float) -> float:
    """Draw from an empirical distribution given by its 0, 5, ..., 100 % quantiles."""
    x = u * (len(table) - 1)
    i = min(int(x), len(table) - 2)
    return table[i] + (table[i + 1] - table[i]) * (x - i)

# Sitting still: chance per minute that an occupant starts sitting still and how
# long it lasts (minutes). Overwritten by calibration.json (Aalborg camera vs PIR).
STILL = {"start_p": 0.006, "len_min": 20, "len_span": 25}
# Window opening per month (Vienna offices) and share of departures after which
# the light stays on (Vienna + UCI). Defaults only used without calibration.json.
WINDOWS: dict = {}
P_FORGET_LIGHT = 0.25
if _CAL_FILE.exists():
    _cal = json.loads(_CAL_FILE.read_text())
    STILL.update({k: v for k, v in _cal.get("still", {}).items() if k in STILL})
    WINDOWS = _cal.get("windows", {})
    P_FORGET_LIGHT = _cal.get("p_forget_light", P_FORGET_LIGHT)

# Istanbul climate, built by ml/prepare_climate.py from MGM (temperature,
# 1950-2025) and PVGIS (sunlight of every day of a typical year)
CLIMATE = json.loads((Path(__file__).resolve().parent / "climate.json").read_text())["months"]

# Humidity model (%RH per minute), fitted to the real UCI office data
RH_RISE, RH_FALL, RH_WALK, RH_NOISE = 0.012, 0.003, 0.02, 0.32


@dataclass
class Room:
    rid: str
    name: str
    kind: str
    temp: float = 18.0            # air temperature (ISO 13790 air node)
    t_mass: float = 18.0          # temperature of walls, floor and furniture (mass node)
    heat_kw: float = 0.0          # heat (>0) or cooling (<0) the AC delivers this minute (kW)
    t_op: float = 18.0            # operative ("felt") temperature = 0.3 air + 0.7 surfaces (ISO 13790)
    rh: float = 40.0              # humidity as the sensor reports it (with sensor noise)
    rh_true: float = 40.0         # real humidity of the room air
    occupied: bool = False
    motion: bool = False
    window: bool = False
    window_left: int = 0          # minutes until the window is closed again
    light: bool = False
    ac: bool = False
    lux: float = 0.0
    power_kw: float = 0.0
    plug_kw: float = 0.0          # computers (uncontrolled load), part of power_kw
    # personal schedule for the current day (minutes after midnight)
    arrive: int = 0
    leave: int = 0
    lunch: tuple[int, int] = (0, 0)
    meetings: list[tuple[int, int]] = field(default_factory=list)
    away: list[tuple[int, int]] = field(default_factory=list)   # short absences (offices)
    forgets_light: bool = False
    forgets_ac: bool = False
    still_left: int = 0           # minutes left in a 'sitting still' period (PIR rarely fires)
    daylight: float = 0.0         # daylight (lux) of the last simulated minute


class Building:
    """Minute-step simulator. `minute` counts from Monday 00:00."""

    def __init__(self, seed: int = 42, start_minute: int = 0, month: int = 11):
        self.rng = random.Random(seed)
        # separate random stream for 'sitting still', so all other random events
        # (arrivals, windows, ...) stay exactly the same as before
        self.rng_still = random.Random(seed + 1000)
        # separate stream for slow humidity changes (weather, ventilation)
        self.rng_rh = random.Random(seed + 2000)
        self.minute = start_minute
        self.set_month(month)       # Istanbul weather of this month (default: November)
        self.p_forget_light = P_FORGET_LIGHT   # measured: Vienna + UCI offices
        # share of occupants who leave the AC on when leaving for the day. No open
        # office dataset measures this; 10% follows the office questionnaire of
        # Meng et al. (Indoor Built Environ. 2019); 5% and 15% are reported as scenarios.
        self.p_forget_ac = 0.10
        self.rooms = {rid: Room(rid, name, kind) for rid, name, kind in C.ROOMS}
        self._plan_day()
        # Flexible loads (EV chargers, water heater, dishwasher). In auto mode
        # (= no EcoTwin) they start as soon as they are requested; otherwise
        # they follow the "FLEX" commands of the tariff planner.
        self.flex_auto = True
        self.flex = {fid: {"on": 0, "left": 0} for fid in C.FLEX_LOADS}
        self.flex_power_kw = 0.0
        self.flex_unmet_min = 0          # required run minutes missed at a deadline
        # Rooms linked to a live device (the Wokwi ESP32): its motion sensor and
        # window switch replace the simulated people and windows of that room.
        # {room_id: {"present": bool, "window": bool}}; empty in all experiments.
        self.linked: dict[str, dict] = {}

    # ------------------------------------------------------------------ time
    @property
    def day(self) -> int:
        return self.minute // 1440

    @property
    def hour(self) -> int:
        return (self.minute % 1440) // 60

    @property
    def is_workday(self) -> bool:
        return self.day % 7 < 5

    def clock(self) -> str:
        days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        m = self.minute % 1440
        return f"{days[self.day % 7]} {m // 60:02d}:{m % 60:02d}"

    # --------------------------------------------------------------- weather
    def set_month(self, month: int) -> None:
        """Use the Istanbul weather of one month: MGM long-term mean, mean daily
        maximum and minimum temperature, and the PVGIS sunlight of each day."""
        c = CLIMATE[str(month)]
        self.month = month
        self.t_out_mean = c["t_mean"]
        self.t_out_amp = (c["t_max"] - c["t_min"]) / 2
        self.t_peak_min = c["t_peak_hour"] * 60      # warmest time of the day
        self.ghi = c["ghi_w_m2"]                     # [day][local hour] W/m2
        self.facade_ratio = c["facade_ratio"]
        w = WINDOWS.get("conditioned")
        # window opening chance per occupied minute and open time (min): Vienna offices,
        # heating season (open windows waste conditioned air, as in an AC office all year)
        self.win_p = w["opens_per_occupied_h"] / 60 if w else 0.004
        self.win_len = (w["open_min_p10"], w["open_min_p90"]) if w else (10, 40)

    def facade_irradiance(self, rid: str, m: int) -> float:
        """Sunlight on the window (W/m2): this hour's horizontal sunlight (PVGIS)
        times the TS 825 monthly ratio for a south or north facade."""
        day = self.ghi[self.day % len(self.ghi)]
        h, frac = divmod(m, 60)
        g = day[h] + (day[(h + 1) % 24] - day[h]) * frac / 60
        return g * self.facade_ratio["south" if rid <= "R05" else "north"]

    def outdoor_temp(self) -> float:
        """Daily cycle between the MGM mean minimum and maximum of the month."""
        m = self.minute % 1440
        return self.t_out_mean + self.t_out_amp * math.sin(
            2 * math.pi * (m - self.t_peak_min + 360) / 1440)

    def daylight_lux(self, rid: str) -> float:
        """Daylight on the desk: outdoor sunlight of this day (PVGIS) turned into
        outdoor illuminance, times the daylight factor of the room."""
        m = self.minute % 1440
        day = self.ghi[self.day % len(self.ghi)]
        h, frac = divmod(m, 60)
        g = day[h] + (day[(h + 1) % 24] - day[h]) * frac / 60
        if g <= 0:
            return 0.0
        # rooms R01-R05 face south (brighter), the others face north
        df = C.DAYLIGHT_FACTOR_SOUTH if rid <= "R05" else C.DAYLIGHT_FACTOR_NORTH
        return g * C.LUMINOUS_EFFICACY_LM_W * df

    # ------------------------------------------------------------- schedules
    def _plan_day(self) -> None:
        r = self.rng
        for room in self.rooms.values():
            # draw the same amount of random numbers every day
            S = SCHEDULE
            arrive = int(_quantile(S["arrival_q"], r.random()))
            leave = max(arrive + 60, int(_quantile(S["leave_q"], r.random())))
            has_lunch = r.random() < S["lunch_probability"]
            lunch_start = int(_quantile(S["lunch_start_q"], r.random()))
            lunch_len = int(_quantile(S["lunch_len_q"], r.random()))
            away = []
            for _ in range(N_ABSENCE_SLOTS):
                u_has, u_start, u_len = r.random(), r.random(), r.random()
                if u_has < S["absences_per_day"] / N_ABSENCE_SLOTS:
                    start = int(arrive + (leave - arrive) * u_start)
                    away.append((start, start + int(_quantile(S["absence_len_q"], u_len))))
            meet_starts = sorted(r.sample(range(9 * 60, 17 * 60, 30), 3))
            meet_lens = [r.choice([30, 60, 90]) for _ in range(3)]
            forgets_light = r.random() < self.p_forget_light
            forgets_ac = r.random() < self.p_forget_ac
            if not self.is_workday:
                room.arrive = room.leave = -1
                room.meetings = []
                continue
            if room.kind == "meeting":
                room.arrive = room.leave = -1
                room.meetings = list(zip(meet_starts, [s + d for s, d in zip(meet_starts, meet_lens)]))
            else:
                room.arrive, room.leave = arrive, leave
                room.lunch = (lunch_start, lunch_start + lunch_len) if has_lunch else (0, 0)
                room.meetings = []
                room.away = away
            room.forgets_light, room.forgets_ac = forgets_light, forgets_ac

    def _occupied(self, room: Room, m: int) -> bool:
        if room.kind == "meeting":
            return any(s <= m < e for s, e in room.meetings)
        if room.arrive < 0:
            return False
        return (room.arrive <= m < room.leave and not (room.lunch[0] <= m < room.lunch[1])
                and not any(s <= m < e for s, e in room.away))

    # ------------------------------------------------------------------ step
    def step(self, commands: dict[str, dict] | None = None) -> None:
        """Advance one minute. `commands` = {room_id: {"light": 0/1, "ac": 0/1}}."""
        commands = commands or {}
        r = self.rng
        m = self.minute % 1440
        if m == 0 and self.minute > 0:
            self._plan_day()
        t_out = self.outdoor_temp()
        self._step_flex(m, commands.get("FLEX", {}))

        for rid, room in self.rooms.items():
            # fixed set of random draws per room and minute
            u_motion, u_win, u_winlen, u_rh = r.random(), r.random(), r.random(), r.random()

            was_occupied = room.occupied
            ext = self.linked.get(rid)
            room.occupied = bool(ext["present"]) if ext else self._occupied(room, m)
            # People sometimes sit still for 20-45 minutes (reading, screen work);
            # a PIR sensor then hardly detects them - a known weakness of PIR sensors.
            u_still, u_still_len = self.rng_still.random(), self.rng_still.random()
            if not room.occupied:
                room.still_left = 0
            elif room.still_left > 0:
                room.still_left -= 1
            elif room.kind == "office" and u_still < STILL["start_p"]:
                room.still_left = int(STILL["len_min"] + STILL["len_span"] * u_still_len)
            p_motion = 0.03 if room.still_left > 0 else 0.7
            room.motion = room.occupied and u_motion < p_motion
            if ext:
                # live device: its PIR is the motion sensor, its switch the window,
                # and nobody switches devices by hand (EcoTwin does it, rule R4)
                room.still_left = 0
                room.motion = room.occupied
                room.window = bool(ext["window"])
                room.window_left = 0
            # occupant behaviour
            if room.occupied and not was_occupied and not ext:  # someone arrives
                if self.daylight_lux(rid) < C.DARK_LUX:
                    room.light = True
                room.ac = True
            if was_occupied and not room.occupied and not ext:  # everybody leaves
                if not room.forgets_light:
                    room.light = False
                if not room.forgets_ac:
                    room.ac = False
            if room.occupied and not room.light and self.daylight_lux(rid) < C.DARK_LUX and not ext:
                room.light = True                              # it got dark

            # windows: people open them now and then for fresh air
            if ext:
                pass                                           # window = the device's switch
            elif room.window:
                room.window_left -= 1
                if room.window_left <= 0:
                    room.window = False
            elif room.occupied and u_win < self.win_p:
                room.window = True
                room.window_left = int(self.win_len[0] + (self.win_len[1] - self.win_len[0]) * u_winlen)

            # controller commands (from EcoTwin)
            cmd = commands.get(rid, {})
            if "light" in cmd:
                room.light = bool(cmd["light"])
            if "ac" in cmd:
                room.ac = bool(cmd["ac"])

            # heat balance (1-minute step, ISO 13790 5R1C model)
            room.daylight = self.daylight_lux(rid)
            people = 0.0
            if room.occupied:
                people = C.PEOPLE_PER_MEETING if room.kind == "meeting" else C.PEOPLE_PER_OFFICE
            q_int = people * (C.PERSON_HEAT_W + C.COMPUTER_HEAT_W) + (C.LIGHT_KW * 1000 if room.light else 0.0)
            q_sol = self.facade_irradiance(rid, m) * _WINDOW_AREA * C.WINDOW_G * C.SHADING_R
            h_ve = _H_VE
            if room.window:
                q_open = 3.6 * 500 * C.WINDOW_OPEN_AREA_M2 * math.sqrt(
                    0.001 * C.WIND_SPEED_M_S ** 2 + 0.0035 * _WINDOW_HEIGHT * abs(room.temp - t_out))  # m3/h
                h_ve += 0.33 * q_open
            room.heat_kw = _rc_step(room, t_out, q_int, q_sol, h_ve, room.ac) / 1000
            ac_kw = room.heat_kw / C.AC_SCOP if room.heat_kw > 0 else -room.heat_kw / C.AC_SEER
            # Humidity, calibrated on the real UCI office (checked by ml/realdata_check.py):
            # people raise it slowly (~0.36 %RH in 30 min), it falls slowly when empty;
            # the sensor adds about 0.09 %RH of noise to every reading.
            room.rh_true = min(70.0, max(25.0, room.rh_true + (RH_RISE if room.occupied else -RH_FALL)
                                         + self.rng_rh.gauss(0.0, RH_WALK)))
            room.rh = room.rh_true + (u_rh - 0.5) * RH_NOISE

            room.lux = room.daylight + (C.ARTIFICIAL_LUX if room.light else 0.0)
            room.plug_kw = people * C.COMPUTER_HEAT_W / 1000
            room.power_kw = room.plug_kw + (C.LIGHT_KW if room.light else 0.0) + (
                (ac_kw if room.heat_kw != 0 else C.AC_IDLE_KW) if room.ac else 0.0)

        self.minute += 1

    def _step_flex(self, m: int, cmd: dict) -> None:
        hour, at_hour = m // 60, m % 60 == 0
        self.flex_power_kw = 0.0
        for fid, f in self.flex.items():
            spec = C.FLEX_LOADS[fid]
            if at_hour and hour == spec["deadline"] and f["left"] > 0:
                self.flex_unmet_min += f["left"]
                f["left"] = 0
            if at_hour and hour == spec["request"] and self.is_workday:
                f["left"] = spec["hours"] * 60
            if self.flex_auto:
                f["on"] = int(f["left"] > 0)
            elif fid in cmd:
                f["on"] = int(bool(cmd[fid]))
            if f["on"] and f["left"] > 0:
                f["left"] -= 1
                self.flex_power_kw += spec["power"]
            elif f["left"] == 0:
                f["on"] = 0

    def flex_telemetry(self) -> dict:
        return {"clock": self.clock(), "minute": self.minute,
                "loads": {fid: {"on": f["on"], "left_min": f["left"]} for fid, f in self.flex.items()},
                "power_w": round(self.flex_power_kw * 1000)}

    def telemetry(self, rid: str) -> dict:
        """What the sensors of a room report (no hidden ground truth)."""
        room = self.rooms[rid]
        return {
            "room": rid, "name": room.name, "clock": self.clock(), "minute": self.minute,
            "temp": round(room.temp, 2), "rh": round(room.rh, 1), "lux": round(room.lux),
            "motion": int(room.motion), "window": int(room.window),
            "light": int(room.light), "ac": int(room.ac), "power_w": round(room.power_kw * 1000),
            "linked": int(rid in self.linked),
        }

# ---------------------------------------------------------------- heat model
# ISO 13790:2008 simple hourly method (5R1C), annex C, for one room, 60-second step.
_AF = C.ROOM_AREA_M2
_FACADE = C.FACADE_WIDTH_M * C.ROOM_HEIGHT_M
_WINDOW_AREA = C.WINDOW_SHARE * _FACADE
_WINDOW_HEIGHT = 1.5
_H_VE = 0.33 * C.AIR_CHANGE_PER_H * 0.8 * _AF * C.ROOM_HEIGHT_M        # W/K (TS 825)
_H_TR_W = C.U_WINDOW * _WINDOW_AREA
_H_OP = C.U_WALL * (_FACADE - _WINDOW_AREA)
_AM = C.MASS_AREA_PER_M2 * _AF
_AT = 4.5 * _AF
_H_TR_MS = 9.1 * _AM
_H_TR_EM = 1 / (1 / _H_OP - 1 / _H_TR_MS)
_H_TR_IS = 3.45 * _AT
_CM = C.MASS_CAPACITY_J_PER_M2K * _AF
_DT = 60.0


def _air_temp(room: "Room", t_out: float, q_int: float, q_sol: float, h_ve: float, q_hc: float):
    """One ISO 13790 step with heating power q_hc (W).
    Returns (air temp, new mass temp, operative temp)."""
    q_ia = 0.5 * q_int
    q_m = _AM / _AT * (0.5 * q_int + q_sol)
    q_st = (1 - _AM / _AT - _H_TR_W / (9.1 * _AT)) * (0.5 * q_int + q_sol)
    h1 = 1 / (1 / h_ve + 1 / _H_TR_IS)
    h2 = h1 + _H_TR_W
    h3 = 1 / (1 / h2 + 1 / _H_TR_MS)
    q_mtot = q_m + _H_TR_EM * t_out + h3 * (q_st + _H_TR_W * t_out + h1 * ((q_ia + q_hc) / h_ve + t_out)) / h2
    k = _CM / _DT
    tm_new = (room.t_mass * (k - 0.5 * (h3 + _H_TR_EM)) + q_mtot) / (k + 0.5 * (h3 + _H_TR_EM))
    tm = 0.5 * (tm_new + room.t_mass)
    ts = (_H_TR_MS * tm + q_st + _H_TR_W * t_out + h1 * (t_out + (q_ia + q_hc) / h_ve)) / (_H_TR_MS + _H_TR_W + h1)
    air = (_H_TR_IS * ts + h_ve * t_out + q_ia + q_hc) / (_H_TR_IS + h_ve)
    return air, tm_new, 0.3 * air + 0.7 * ts


def _rc_step(room: "Room", t_out: float, q_int: float, q_sol: float, h_ve: float, ac_on: bool) -> float:
    """Advance the room one minute. An inverter AC that is on (automatic mode) heats
    below the heating set point and cools above the cooling set point, delivering
    just the power needed, up to its rated capacity. Returns heat (W, >0) or
    cooling (W, <0)."""
    air0, tm0, op0 = _air_temp(room, t_out, q_int, q_sol, h_ve, 0.0)
    q_hc = 0.0
    target = None
    if ac_on and air0 < C.AC_SETPOINT_C:
        target = C.AC_SETPOINT_C
    elif ac_on and air0 > C.AC_COOL_SETPOINT_C:
        target = C.AC_COOL_SETPOINT_C
    if target is not None:
        air10, _, _ = _air_temp(room, t_out, q_int, q_sol, h_ve, 10.0 * _AF)
        need = 10.0 * _AF * (target - air0) / (air10 - air0)
        q_hc = max(-C.AC_COOL_CAPACITY_KW * 1000, min(need, C.AC_HEAT_CAPACITY_KW * 1000))
    if q_hc != 0:
        room.temp, room.t_mass, room.t_op = _air_temp(room, t_out, q_int, q_sol, h_ve, q_hc)
    else:
        room.temp, room.t_mass, room.t_op = air0, tm0, op0
    return q_hc
