import os
import csv
import json
import math
import logging
import requests
import numpy as np
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger("skystream.weather")

WEATHER_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "weather_data")

OPENMETEO_BASE = "https://api.open-meteo.com/v1/gfs"

PRESSURE_LEVELS = [1000, 925, 850, 700, 500, 300, 250, 200, 150, 100, 70, 50, 30, 20, 10]

def get_weather_dir():
    Path(WEATHER_DIR).mkdir(parents=True, exist_ok=True)
    return WEATHER_DIR

def _build_hourly_pressure_vars():
    vars = []
    for p in PRESSURE_LEVELS:
        vars.append(f"wind_speed_{p}hPa")
        vars.append(f"wind_direction_{p}hPa")
        vars.append(f"geopotential_height_{p}hPa")
        vars.append(f"temperature_{p}hPa")
    return vars

def fetch_weather(lat, lon):
    hourly_vars = _build_hourly_pressure_vars()
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": ",".join(hourly_vars),
        "timezone": "auto",
        "forecast_days": 3,
    }
    logger.info(f"Fetching weather for {lat}, {lon} from Open-Meteo")
    resp = requests.get(OPENMETEO_BASE, params=params, timeout=30)
    resp.raise_for_status()
    return resp.json()

def weather_to_rows(data, location_name):
    hourly = data.get("hourly", {})
    times = hourly.get("time", [])

    if not times:
        raise ValueError("No weather data in response")

    rows = []
    for t_idx, t in enumerate(times):
        for p in PRESSURE_LEVELS:
            ws_key = f"wind_speed_{p}hPa"
            wd_key = f"wind_direction_{p}hPa"
            gh_key = f"geopotential_height_{p}hPa"
            temp_key = f"temperature_{p}hPa"

            ws = hourly.get(ws_key, [None])[t_idx] if ws_key in hourly else None
            wd = hourly.get(wd_key, [None])[t_idx] if wd_key in hourly else None
            gh = hourly.get(gh_key, [None])[t_idx] if gh_key in hourly else None
            temp = hourly.get(temp_key, [None])[t_idx] if temp_key in hourly else None

            if ws is None:
                continue

            rows.append({
                "timestamp": t,
                "pressure_hPa": p,
                "temperature_c": temp,
                "wind_speed_ms": round(ws / 3.6, 2) if ws is not None else None,
                "wind_direction_deg": wd,
                "geopotential_height_m": gh,
                "location_name": location_name,
                "latitude": round(data["latitude"], 4),
                "longitude": round(data["longitude"], 4),
            })

    return rows

def save_csv(rows, filename=None):
    wdir = get_weather_dir()
    if filename is None:
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        loc = rows[0]["location_name"].replace(" ", "_") if rows else "unknown"
        lat = rows[0]["latitude"] if rows else 0
        lon = rows[0]["longitude"] if rows else 0
        filename = f"weather_{loc}_{lat}_{lon}_{ts}.csv"

    filepath = os.path.join(wdir, filename)
    fieldnames = [
        "timestamp", "pressure_hPa", "temperature_c", "wind_speed_ms",
        "wind_direction_deg", "geopotential_height_m",
        "location_name", "latitude", "longitude"
    ]
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    logger.info(f"Weather data saved to {filepath}")
    return filename

def load_csv(filepath):
    rows = []
    with open(filepath, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            for key in ("pressure_hPa", "temperature_c", "wind_speed_ms",
                        "wind_direction_deg", "geopotential_height_m",
                        "latitude", "longitude"):
                if row[key] and row[key] != "None":
                    row[key] = float(row[key])
                else:
                    row[key] = None
            rows.append(row)
    return rows

def _read_csv_first_row(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return next(reader, {})

def _count_csv_rows(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        return sum(1 for _ in f) - 1

def list_weather():
    wdir = get_weather_dir()
    files = []
    for fname in sorted(os.listdir(wdir), reverse=True):
        if fname.endswith(".csv"):
            fpath = os.path.join(wdir, fname)
            size = os.path.getsize(fpath)
            mtime = datetime.fromtimestamp(os.path.getmtime(fpath), tz=timezone.utc)
            row = _read_csv_first_row(fpath)
            row_count = _count_csv_rows(fpath)
            files.append({
                "filename": fname,
                "size": size,
                "modified": mtime.isoformat(),
                "row_count": row_count,
                "location_name": row.get("location_name", ""),
                "latitude": _try_float(row.get("latitude")),
                "longitude": _try_float(row.get("longitude")),
            })
    return files


def _try_float(v):
    if v is None or v == "None":
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None

def delete_weather(filename):
    wdir = get_weather_dir()
    fpath = os.path.join(wdir, filename)
    if os.path.exists(fpath):
        os.remove(fpath)
        logger.info(f"Deleted weather file {fpath}")
        return True
    return False

def get_weather_path(filename):
    wdir = get_weather_dir()
    return os.path.join(wdir, filename)

class WindInterpolator:
    def __init__(self, rows):
        heights = []
        u_vals = []
        v_vals = []
        for r in rows:
            h = r.get("geopotential_height_m")
            ws = r.get("wind_speed_ms") or 0
            wd = r.get("wind_direction_deg") or 0
            if h is not None:
                heights.append(h)
                wd_rad = math.radians(wd)
                u_vals.append(-ws * math.sin(wd_rad))
                v_vals.append(-ws * math.cos(wd_rad))

        if not heights:
            self.heights = np.array([0.0, 50000.0])
            self.u = np.array([0.0, 0.0])
            self.v = np.array([0.0, 0.0])
            return

        idx = np.argsort(heights)
        self.heights = np.array(heights, dtype=float)[idx]
        self.u = np.array(u_vals, dtype=float)[idx]
        self.v = np.array(v_vals, dtype=float)[idx]

    def get_wind(self, altitude):
        if altitude <= self.heights[0]:
            return float(self.u[0]), float(self.v[0])
        if altitude >= self.heights[-1]:
            return float(self.u[-1]), float(self.v[-1])
        u = float(np.interp(altitude, self.heights, self.u))
        v = float(np.interp(altitude, self.heights, self.v))
        return u, v

def wind_at_altitude(rows, timestamp, altitude):
    if not rows:
        return 0, 0

    levels = []
    for r in rows:
        if r["geopotential_height_m"] is not None:
            levels.append((r["geopotential_height_m"], r["wind_speed_ms"] or 0,
                           r["wind_direction_deg"] or 0))

    if not levels:
        return 0, 0

    levels.sort(key=lambda x: x[0])

    if altitude <= levels[0][0]:
        ws, wd = levels[0][1], levels[0][2]
    elif altitude >= levels[-1][0]:
        ws, wd = levels[-1][1], levels[-1][2]
    else:
        for i in range(len(levels) - 1):
            h1, ws1, wd1 = levels[i]
            h2, ws2, wd2 = levels[i + 1]
            if h1 <= altitude <= h2:
                frac = (altitude - h1) / (h2 - h1) if h2 != h1 else 0
                ws = ws1 + (ws2 - ws1) * frac
                wd = wd1 + (wd2 - wd1) * frac
                break
        else:
            ws, wd = levels[0][1], levels[0][2]

    wd_rad = math.radians(wd)
    u = -ws * math.sin(wd_rad)
    v = -ws * math.cos(wd_rad)
    return u, v
