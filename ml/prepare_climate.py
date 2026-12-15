"""Turn the downloaded Istanbul climate data into simulator/climate.json.

Sources (both stored under data/raw/istanbul_climate/):
1. MGM - Turkish State Meteorological Service, Istanbul long-term statistics
   (measurement period 1950-2025): monthly mean, mean daily maximum and mean
   daily minimum temperature. Page:
   https://www.mgm.gov.tr/veridegerlendirme/il-ve-ilceler-istatistik.aspx?m=ISTANBUL
2. PVGIS 5.3 typical meteorological year (TMY) for Istanbul (41.01 N, 28.98 E),
   European Commission Joint Research Centre. Hourly global horizontal
   irradiance G(h) from PVGIS-SARAH3 (2005-2023), air temperature from ERA5.
   API: https://re.jrc.ec.europa.eu/api/v5_3/tmy?lat=41.01&lon=28.98&outputformat=json

The simulator uses MGM for the daily temperature range and PVGIS for the
sunlight of every single day (sunny and cloudy days as they really occur in a
typical year). PVGIS temperatures are only used for the hour of the day at
which it is warmest.

Usage:  .venv/bin/python -I ml/prepare_climate.py
"""

from __future__ import annotations

import calendar
import html
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "istanbul_climate"
OUT = ROOT / "simulator" / "climate.json"
UTC_OFFSET_H = 3          # Turkey uses UTC+3 all year
# TS 825 (Jan 2013 edition, annex C): monthly mean solar irradiance on vertical
# surfaces, W/m2 (24-hour mean), Jan..Dec. Used for the sun heat through windows.
TS825_VERTICAL = {
    "south": [72, 84, 87, 90, 92, 95, 93, 93, 89, 82, 67, 64],
    "north": [26, 37, 52, 66, 79, 83, 81, 73, 57, 40, 27, 22],
}


def mgm_table() -> dict[int, dict[str, float]]:
    text = (RAW / "mgm_istanbul_statistics.html").read_text(encoding="utf-8", errors="ignore")
    text = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)))
    period = re.search(r"Ölçüm Periyodu \( ?(\d{4}) - (\d{4})\)", text)
    rows = {}
    for key, label in (("t_mean", "Ortalama Sıcaklık (°C)"),
                       ("t_max", "Ortalama En Yüksek Sıcaklık (°C)"),
                       ("t_min", "Ortalama En Düşük Sıcaklık (°C)")):
        start = text.index(label) + len(label)
        values = re.findall(r"-?\d+,\d", text[start:start + 200])[:12]
        rows[key] = [float(v.replace(",", ".")) for v in values]
    assert all(len(v) == 12 for v in rows.values()), "MGM table not found"
    print(f"MGM Istanbul, measurement period {period.group(1)}-{period.group(2)}")
    return {m + 1: {k: rows[k][m] for k in rows} for m in range(12)}, f"{period.group(1)}-{period.group(2)}"


def pvgis() -> tuple[dict, dict, dict]:
    data = json.loads((RAW / "pvgis_tmy_istanbul.json").read_text())
    # ghi[month][day] = 24 hourly values in local time
    ghi: dict[int, dict[int, list[float]]] = defaultdict(lambda: defaultdict(lambda: [0.0] * 24))
    temp_by_hour: dict[int, list[list[float]]] = defaultdict(lambda: [[] for _ in range(24)])
    for row in data["outputs"]["tmy_hourly"]:
        t = row["time(UTC)"]                          # e.g. 20211101:0700
        month, day, hour_utc = int(t[4:6]), int(t[6:8]), int(t[9:11])
        hour = hour_utc + UTC_OFFSET_H
        if hour >= 24:                                # belongs to the next local day
            hour -= 24
            day += 1
        ghi[month][day][hour] = row["G(h)"]
        temp_by_hour[month][hour].append(row["T2m"])
    years = {s["month"]: s["year"] for s in data["outputs"]["months_selected"]}
    # keep the real days of each month; drop the day that spills over into the
    # next month after the shift from UTC to local time (it is night, no sun)
    days = {m: [by_day[d] for d in range(1, calendar.monthrange(years[m], m)[1] + 1)]
            for m, by_day in ghi.items()}
    peak_hour = {m: max(range(24), key=lambda h: sum(v[h]) / len(v[h])) for m, v in temp_by_hour.items()}
    return days, peak_hour, years


def main() -> None:
    mgm, period = mgm_table()
    ghi_days, peak_hour, years = pvgis()
    out = {
        "source_temperature": f"MGM Istanbul long-term statistics {period} (monthly mean, mean daily max, mean daily min)",
        "source_sunlight": "PVGIS 5.3 TMY, 41.01N 28.98E, G(h) from PVGIS-SARAH3 2005-2023, local time UTC+3",
        "source_facade": "TS 825 annex C monthly mean vertical irradiance (south, north)",
        "months": {},
    }
    for m in range(1, 13):
        out["months"][str(m)] = {
            **mgm[m],
            "t_peak_hour": peak_hour[m],
            "tmy_year": years[m],
            "ghi_w_m2": [[round(v, 1) for v in day] for day in ghi_days[m]],
        }
        g = ghi_days[m]
        ghi_mean = sum(sum(d) for d in g) / (24 * len(g))      # 24-hour mean of the month
        # facade irradiance of an hour = horizontal sunlight of that hour x monthly ratio
        out["months"][str(m)]["facade_ratio"] = {k: round(v[m - 1] / ghi_mean, 4)
                                                 for k, v in TS825_VERTICAL.items()}
        noon = sum(d[12] for d in g) / len(g)
        print(f"month {m:2d}: T mean {mgm[m]['t_mean']:4.1f}  range {mgm[m]['t_min']:4.1f}-{mgm[m]['t_max']:4.1f} C, "
              f"warmest at {peak_hour[m]:02d}h, {len(g)} days, mean noon sunlight {noon:5.0f} W/m2")
    OUT.write_text(json.dumps(out, separators=(",", ":")))
    print(f"-> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
