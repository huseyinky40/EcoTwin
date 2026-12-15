"""Tariff-aware scheduling of flexible loads (mixed-integer linear programming).

Every workday at PLAN_HOUR the planner decides, hour by hour for the next 24
hours, when each flexible load runs, so that
  * every load gets its required run hours between its request and deadline,
  * non-interruptible loads (dishwasher) run in one block,
  * the total power (forecast base load + flexible loads) stays under P_MAX_KW,
  * the electricity cost under the three-time tariff is as low as possible.
Solved with PuLP and the CBC solver.
"""

from __future__ import annotations

import pulp

from backend import config as C


def slot(clock_hour: int, start_hour: int) -> int:
    return (clock_hour - start_hour) % 24


def plan(base_kw: list[float], start_hour: int = C.PLAN_HOUR, loads: dict | None = None,
         p_max: float = C.P_MAX_KW) -> tuple[dict[str, list[int]], str]:
    """base_kw: forecast non-flexible load for the 24 slots starting at start_hour.
    Returns ({load_id: [0/1 per slot]}, solver status)."""
    loads = loads or C.FLEX_LOADS
    hours = [(start_hour + k) % 24 for k in range(24)]
    price = [C.PRICE[C.tariff_band(h)] for h in hours]
    T = range(24)
    prob = pulp.LpProblem("ecotwin_flex", pulp.LpMinimize)
    x = {(a, t): pulp.LpVariable(f"x_{a}_{t}", cat="Binary") for a in loads for t in T}
    for a, p in loads.items():
        e, l, d = slot(p["request"], start_hour), slot(p["deadline"], start_hour), p["hours"]
        window = [t for t in T if e <= t < l]
        prob += pulp.lpSum(x[a, t] for t in window) == d
        for t in T:
            if t not in window:
                prob += x[a, t] == 0
        if not p["interruptible"]:
            starts = [t for t in window if t + d <= l]
            s = {t: pulp.LpVariable(f"s_{a}_{t}", cat="Binary") for t in starts}
            prob += pulp.lpSum(s.values()) == 1
            for t in T:
                prob += x[a, t] == pulp.lpSum(s[tau] for tau in range(max(0, t - d + 1), t + 1) if tau in s)
    for t in T:
        prob += base_kw[t] + pulp.lpSum(loads[a]["power"] * x[a, t] for a in loads) <= p_max
    prob += pulp.lpSum(price[t] * loads[a]["power"] * x[a, t] for a in loads for t in T)
    prob.solve(pulp.PULP_CBC_CMD(msg=False))
    status = pulp.LpStatus[prob.status]
    if status != "Optimal":
        return {}, status
    return {a: [int(round(x[a, t].value())) for t in T] for a in loads}, status


def asap(start_hour: int = C.PLAN_HOUR, loads: dict | None = None) -> dict[str, list[int]]:
    """Baseline: every load starts as soon as it is requested."""
    loads = loads or C.FLEX_LOADS
    out = {}
    for a, p in loads.items():
        row = [0] * 24
        e = slot(p["request"], start_hour)
        for t in range(e, min(24, e + p["hours"])):
            row[t] = 1
        out[a] = row
    return out
