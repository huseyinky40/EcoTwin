"""Shared settings for EcoTwin (simulator, back end and dashboard)."""

import os

# --- MQTT -------------------------------------------------------------------
BROKER_HOST = "localhost"
BROKER_PORT = int(os.environ.get("ECOTWIN_MQTT_PORT", 1883))
TOPIC_ROOT = "ecotwin"          # topics: ecotwin/<room>/telemetry, /cmd, /state ...

# --- Building ---------------------------------------------------------------
# Ten rooms of an office floor: (id, name, type)
ROOMS = [
    ("R01", "Office 1", "office"), ("R02", "Office 2", "office"),
    ("R03", "Office 3", "office"), ("R04", "Office 4", "office"),
    ("R05", "Office 5", "office"), ("R06", "Office 6", "office"),
    ("R07", "Meeting A", "meeting"), ("R08", "Meeting B", "meeting"),
    ("R09", "Lab", "office"), ("R10", "Manager", "office"),
]

# Sources of the building values (see Table 3.1 of the final report):
ROOM_AREA_M2 = 25.0    # floor area of one room (design choice: 2-3 person office)
LIGHTING_W_M2 = 8.0    # ASHRAE 90.1-2019, lighting power allowance, enclosed office (0.74 W/ft2)
LIGHT_KW = ROOM_AREA_M2 * LIGHTING_W_M2 / 1000   # = 0.20 kW per room
# Air conditioner: Daikin Sensira FTXF35F5V1B / RXF35F5V1B (12,000 BTU/h inverter split),
# manufacturer data, Daikin Turkey: nominal heating capacity 3.5 kW, SCOP 4.2 (average climate)
AC_HEAT_CAPACITY_KW = 3.5
AC_SCOP = 4.2
AC_KW = AC_HEAT_CAPACITY_KW / AC_SCOP   # electric power while heating at full capacity (0.83 kW)
# Same unit in cooling mode (Daikin product sheet): design cooling load 3.5 kW, SEER 6.5
AC_COOL_CAPACITY_KW = 3.5
AC_SEER = 6.5
AC_IDLE_KW = 0.001     # standby power when on but not heating (Daikin: about 1 W)

# --- Room heat model: ISO 13790 simple hourly method (5R1C), one room ----------------
ROOM_HEIGHT_M = 3.0        # gross storey height (design choice)
FACADE_WIDTH_M = 5.0       # each room has one outside wall of 5 m (design choice)
WINDOW_SHARE = 0.30        # window area / facade area (design choice)
# TS 825:2008, Istanbul = degree-day zone 2, recommended U-values for existing buildings
U_WALL = 0.60              # W/m2K
U_WINDOW = 2.4             # W/m2K
# TS 825, natural ventilation: air change rate 0.8 1/h of 0.8 x gross volume, H = 0.33 n V
AIR_CHANGE_PER_H = 0.8
# TS 825 solar gain: double glazing g = 0.75, shading by buildings up to 10 floors r = 0.6
WINDOW_G = 0.75
SHADING_R = 0.6
# ISO 13790 table 12, "medium" building class: Am = 2.5 Af, Cm = 165 000 J/K per m2 floor
MASS_AREA_PER_M2 = 2.5
MASS_CAPACITY_J_PER_M2K = 165_000
# Internal heat (ASHRAE Handbook - Fundamentals, ch. 18): seated office work 75 W
# sensible per person; a desktop computer with monitor about 70 W per person.
PERSON_HEAT_W = 75.0
COMPUTER_HEAT_W = 70.0     # per person; all of a computer's electricity ends up as heat, so the
                           # same value is also its electricity use (uncontrolled load: EcoTwin
                           # never switches computers; counted only while the person is in)
PEOPLE_PER_OFFICE = 1.4    # Aalborg camera data: mean people count in an occupied office
PEOPLE_PER_MEETING = 4.0   # design choice
# Open window, single-sided ventilation (EN 16798-7 / EN 15242):
# q = 3.6 * 500 * A * sqrt(0.001 u^2 + 0.0035 H |dT|)  m3/h
WINDOW_OPEN_AREA_M2 = 0.25  # effective opening of a tilted window (assumption)
WIND_SPEED_M_S = 3.5        # typical wind speed at the facade (assumption)
# EN 16798-1, category II offices, heating season: operative temperature 20-24 C
AC_SETPOINT_C = 22.0   # comfort temperature (middle of the 20-24 C band)
COMFORT_MIN_C = 20.0   # below this an occupied room counts as "cold"
# EN 16798-1, category II offices, cooling season: operative temperature 23-26 C
AC_COOL_SETPOINT_C = 24.5  # cooling set point (middle of the 23-26 C band); the AC works in
                           # automatic mode: heats below 22 C, cools above 24.5 C
COMFORT_MAX_C = 26.0   # above this an occupied room counts as "hot"
# EN 12464-1:2021, offices (writing, reading, data processing): 500 lx on the desk
ARTIFICIAL_LUX = 500   # light level the room lights are designed to give
DARK_LUX = 250         # below this level a room needs artificial light
# Daylight on the desk = outdoor sunlight (W/m2, PVGIS) x luminous efficacy x daylight factor
LUMINOUS_EFFICACY_LM_W = 110   # lumen per watt of daylight (typical value for global daylight)
DAYLIGHT_FACTOR_SOUTH = 0.020  # 2%: a well daylit side-lit office (CIBSE / BRE guidance)
DAYLIGHT_FACTOR_NORTH = 0.009  # north-facing rooms receive about 45% of that

# --- Tariff (TL/kWh, VAT excluded, EPDK household three-time tariff, April 2026) ---
PRICE = {"day": 4.38, "peak": 6.17, "night": 2.94}


def tariff_band(hour: int) -> str:
    if 6 <= hour < 17:
        return "day"
    if 17 <= hour < 22:
        return "peak"
    return "night"


# --- Rule engine --------------------------------------------------------------
VACANCY_MIN = 15       # minutes without motion before the lights are switched off
AC_VACANCY_MIN = 40    # longer wait for the AC: re-heating a cold room costs energy and comfort
DAYLIGHT_LUX = 500     # EN 12464-1: daylight alone gives the required 500 lx -> light not needed
PREHEAT_TARGET_C = 21.0       # temperature a pre-heated room should reach
HEAT_RATE_C_PER_MIN = 0.08    # conservative warm-up speed of a room with the AC on
OCCUPIED_P = 0.5       # AI second opinion: P(occupied) above which a silent room is NOT switched off
PREHEAT_P = 0.7        # AI probability above which a room is pre-heated (chosen on validation week 3)


# --- Live Wokwi ESP32 unit (two rooms, real time in seconds) --------------------
# The Wokwi ESP32 board has one hands-on room with real sensors and relays (WK10) and a
# panel of LEDs that mirrors the light and AC of rooms 1-9 of the virtual building
# (WK1-WK9), so the board shows the building's day live.
# Room 10 of the board is linked to the Manager room (R10) of the virtual building:
# its motion sensor and window switch replace the simulated people and window there,
# and the light and AC that EcoTwin chooses for R10 are sent back to its relays.
DEVICE_ROOMS = {"WK10": "Manager (Wokwi)"}
DEVICE_LINK = {"WK10": "R10"}
DEVICE_MIRROR = {f"WK{i}": f"R{i:02d}" for i in range(1, 11)}
LINK_HOLD_S = 15           # a person counts as present this long (real seconds) after the last motion
LINK_TIMEOUT_S = 10        # no message from the board for this long -> the room is simulated again
MIRROR_RESEND_S = 10       # mirror states are sent again this often (e.g. after a board restart)
DEVICE_VACANCY_S = 20      # short demo delays so the effect is visible quickly
DEVICE_AC_VACANCY_S = 40
WOKWI_PREFIX = "ecotwin-hk7q4m"   # unique topic prefix on the public broker

# --- AI pre-heating model ---------------------------------------------------------
SIM_SEED = 42                                  # seed of the simulated office floor
PREHEAT_MODEL = "backend/models/preheat_model.joblib"
TRAIN_WEEKS = 2                                # the model learns from weeks 1-2

# --- Flexible loads and tariff-aware planning (MILP) ---------------------------------
# Office loads that can run at any time between their request and their deadline.
# Clock hours; a deadline earlier than the request means "next morning".
FLEX_LOADS = {
    # 3.7 kW = IEC 61851 mode-3 single-phase charging, 16 A x 230 V
    "EV1": {"name": "Company EV 1", "power": 3.7, "hours": 4, "request": 18, "deadline": 7, "interruptible": True},
    "EV2": {"name": "Company EV 2", "power": 3.7, "hours": 3, "request": 18, "deadline": 7, "interruptible": True},
    "WH":  {"name": "Kitchen water heater", "power": 2.0, "hours": 2, "request": 17, "deadline": 8, "interruptible": True},
    "DW":  {"name": "Kitchen dishwasher", "power": 1.2, "hours": 2, "request": 17, "deadline": 8, "interruptible": False},
}
PLAN_HOUR = 17          # the plan for the next 24 hours is made every workday at 17:00
P_MAX_KW = 20.0         # contracted power limit of the office floor

# --- CO2 ------------------------------------------------------------------------------
# Distribution-connected consumption-point emission factor of Turkey, 2020 calculation
# period: 0.462 tCO2-eq/MWh (ETKB-EVÇED-FRM-042 Rev.01, published 12.03.2024).
CO2_KG_PER_KWH = 0.462
