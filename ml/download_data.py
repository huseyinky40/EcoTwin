"""Download the public datasets used in EcoTwin.

Datasets
--------
1. Appliances Energy Prediction (UCI id 374) - Candanedo et al., 2017.
   10-minute appliance energy use of a low-energy house plus per-room
   temperature/humidity readings from a wireless sensor network.
2. Occupancy Detection (UCI id 357) - Candanedo & Feldheim, 2016.
   Office-room temperature, humidity, light and CO2 with ground-truth occupancy.
3. Aalborg six office rooms (Melgaard et al., Data in Brief 2024), Zenodo
   record 10673763 (v3), CC BY 4.0. Denmark, Feb-Dec 2023, 5-minute data:
   camera-based people count, PIR-based room activity, light on/off, window,
   temperature, CO2 for six offices. Only the full-period CSV is downloaded.
4. Vienna office monitoring (Mahdavi et al., Scientific Data 2019), figshare
   10.6084/m9.figshare.9582962. Austria, 2013 (one year), 15-minute data:
   PIR presence at work stations, light on/off, window state, plug power,
   indoor temperature and humidity, weather.
5. Istanbul climate: MGM long-term statistics page (temperature, 1950-2025)
   and PVGIS 5.3 typical meteorological year (hourly sunlight) for Istanbul.
   These change when the providers update them, so they have no checksum.

Each dataset gets its own folder under data/raw/. Direct downloads are
checked against the MD5 checksum published by the repository.
Usage:  .venv/bin/python -I ml/download_data.py
"""

from __future__ import annotations

import hashlib
import io
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

DATASETS = {
    "appliances_energy": "https://archive.ics.uci.edu/static/public/374/appliances+energy+prediction.zip",
    "occupancy_detection": "https://archive.ics.uci.edu/static/public/357/occupancy+detection.zip",
}

# Single files: folder -> [(file name, url, md5 published by the repository)]
FILES = {
    "aalborg_offices": [
        ("dataset__2023_02_27__2023_12_31.csv",
         "https://zenodo.org/api/records/10673763/files/dataset__2023_02_27__2023_12_31.csv/content",
         "51b6528edbc2ccd0d78282a2e75668e1"),
    ],
    "vienna_offices": [(name, f"https://ndownloader.figshare.com/files/{fid}", md5) for name, fid, md5 in [
        ("01_occ.csv", 17222486, "b34441a3dfa868e9fc28a650e9f32a48"),
        ("02_win.csv", 17222489, "754d8723c6bcb90a82b186d48cb9bd4c"),
        ("03_light.csv", 17222492, "374d835e5286e92febd9bedd1d6dd63f"),
        ("04_plug.csv", 17222495, "010320f493e76e8f1507cc1872d0d2da"),
        ("05_temp_in.csv", 17222498, "08bbd1320faf637daba0b5800da23501"),
        ("06_rhu_in.csv", 17222504, "1df3ba3e44c5a0d66815268d153cebc9"),
        ("07_rad_global.csv", 17222507, "df83b3fa7d4e32ab3909ea8a97a1b83b"),
        ("08_temp_out.csv", 17222510, "7aa8e921a625c5ba47364238e74f1d42"),
        ("09_rhu_out.csv", 17222513, "4ef2080d3795373b9ae9bc7de010f34e"),
        ("10_wsp.csv", 17222516, "79e97452b7ee7db85dad14c1449ca196"),
        ("11_wdi.csv", 17222519, "8bf311a45254a840fc24eb98cfa2c608"),
    ]],
}


# Web pages / API answers without a fixed checksum
PAGES = {
    "istanbul_climate": [
        ("mgm_istanbul_statistics.html",
         "https://www.mgm.gov.tr/veridegerlendirme/il-ve-ilceler-istatistik.aspx?m=ISTANBUL"),
        ("pvgis_tmy_istanbul.json",
         "https://re.jrc.ec.europa.eu/api/v5_3/tmy?lat=41.01&lon=28.98&outputformat=json"),
    ],
}


def download_page(folder: str, name: str, url: str) -> None:
    out = RAW / folder / name
    if out.exists():
        print(f"[skip] {folder}/{name} already present")
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (ecotwin-data-download)"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        out.write_bytes(resp.read())
    print(f"[get ] {folder}/{name} ({out.stat().st_size / 1e6:.2f} MB)")


def download_file(folder: str, name: str, url: str, md5: str) -> None:
    out = RAW / folder / name
    if out.exists() and hashlib.md5(out.read_bytes()).hexdigest() == md5:
        print(f"[skip] {folder}/{name} already present")
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    print(f"[get ] {folder}/{name} <- {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "ecotwin-data-download"})
    with urllib.request.urlopen(req, timeout=600) as resp:
        payload = resp.read()
    got = hashlib.md5(payload).hexdigest()
    if got != md5:
        raise RuntimeError(f"checksum mismatch for {name}: expected {md5}, got {got}")
    out.write_bytes(payload)
    print(f"       -> {out.relative_to(ROOT)} ({len(payload) / 1e6:.2f} MB, md5 ok)")


def download(name: str, url: str) -> None:
    target = RAW / name
    if target.exists() and any(target.iterdir()):
        print(f"[skip] {name} already present in {target}")
        return
    target.mkdir(parents=True, exist_ok=True)
    print(f"[get ] {name} <- {url}")
    with urllib.request.urlopen(url, timeout=120) as resp:
        payload = resp.read()
    with zipfile.ZipFile(io.BytesIO(payload)) as zf:
        for member in zf.namelist():
            # Refuse path traversal and keep only data files.
            if member.startswith("/") or ".." in Path(member).parts:
                continue
            if member.endswith("/"):
                continue
            if Path(member).suffix.lower() not in {".csv", ".txt"}:
                continue
            out = target / Path(member).name
            out.write_bytes(zf.read(member))
            print(f"       -> {out.relative_to(ROOT)} ({out.stat().st_size / 1e6:.2f} MB)")


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for name, url in DATASETS.items():
        download(name, url)
    for folder, files in FILES.items():
        for name, url, md5 in files:
            download_file(folder, name, url, md5)
    for folder, pages in PAGES.items():
        for name, url in pages:
            download_page(folder, name, url)


if __name__ == "__main__":
    main()
