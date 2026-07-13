import math
import random
import logging
from datetime import datetime, timezone
from . import weather

logger = logging.getLogger("tawhiri.predictor")

R = 6371009.0
PI_180 = math.pi / 180.0
_180_PI = 180.0 / math.pi

def _rfc3339_to_ts(s):
    from strict_rfc3339 import rfc3339_to_timestamp
    return rfc3339_to_timestamp(s)

def _ts_to_rfc3339(ts):
    from strict_rfc3339 import timestamp_to_rfc3339_utcoffset
    return timestamp_to_rfc3339_utcoffset(ts)

def predict_trajectory(weather_rows, launch_lat, launch_lon, launch_time,
                       ascent_rate, burst_altitude, descent_rate,
                       dt=30.0):
    if isinstance(launch_time, str):
        launch_ts = _rfc3339_to_ts(launch_time)
    elif isinstance(launch_time, (int, float)):
        launch_ts = launch_time
    else:
        launch_ts = launch_time.timestamp()

    t = launch_ts
    lat, lon, alt = launch_lat, launch_lon, 0.0
    ascent_traj = [(lat, lon, alt, t)]

    # Ascent phase
    time_since_launch = 0.0
    while alt < burst_altitude:
        time_since_launch += dt
        t = launch_ts + time_since_launch
        u, v = weather.wind_at_altitude(weather_rows, t, alt)
        # Lateral movement
        dlat = _180_PI * v / R
        dlon = _180_PI * u / (R * math.cos(lat * PI_180))
        lat += dlat * dt
        lon += dlon * dt
        alt += ascent_rate * dt
        ascent_traj.append((lat, lon, alt, t))

    # Descent phase
    descent_traj = []
    while alt > 0:
        time_since_launch += dt
        t = launch_ts + time_since_launch
        u, v = weather.wind_at_altitude(weather_rows, t, alt)
        dlat = _180_PI * v / R
        dlon = _180_PI * u / (R * math.cos(lat * PI_180))
        lat += dlat * dt
        lon += dlon * dt
        alt -= descent_rate * dt
        descent_traj.append((lat, lon, max(alt, 0), t))

    return {
        "ascent": [
            {"latitude": p[0], "longitude": p[1] % 360, "altitude": p[2],
             "datetime": _ts_to_rfc3339(p[3])} for p in ascent_traj
        ],
        "descent": [
            {"latitude": p[0], "longitude": p[1] % 360, "altitude": p[2],
             "datetime": _ts_to_rfc3339(p[3])} for p in descent_traj
        ],
        "landing": {
            "latitude": descent_traj[-1][0] if descent_traj else ascent_traj[-1][0],
            "longitude": (descent_traj[-1][1] if descent_traj else ascent_traj[-1][1]) % 360,
            "altitude": 0,
            "datetime": _ts_to_rfc3339(descent_traj[-1][3] if descent_traj else ascent_traj[-1][3]),
        },
        "burst": {
            "latitude": ascent_traj[-1][0],
            "longitude": ascent_traj[-1][1] % 360,
            "altitude": burst_altitude,
            "datetime": _ts_to_rfc3339(ascent_traj[-1][3]),
        }
    }

def run_ensemble(weather_rows, launch_lat, launch_lon, launch_time,
                 ascent_rate, burst_altitude, descent_rate,
                 n=200):
    results = []
    for _ in range(n):
        ar = random.gauss(ascent_rate, ascent_rate * 0.10)
        ba = random.gauss(burst_altitude, 500.0)
        dr = random.gauss(descent_rate, descent_rate * 0.10)
        ar = max(ar, 0.5)
        ba = max(ba, launch_lat + 100)
        dr = max(dr, 0.5)
        try:
            traj = predict_trajectory(weather_rows, launch_lat, launch_lon,
                                      launch_time, ar, ba, dr)
            results.append(traj)
        except Exception as e:
            logger.warning(f"Ensemble variant failed: {e}")
    return results

def format_landing_points(results):
    return [
        {"latitude": r["landing"]["latitude"], "longitude": r["landing"]["longitude"]}
        for r in results
    ]

def format_heatmap_data(results):
    landing_points = format_landing_points(results)
    locations = []
    for p in landing_points:
        locations.append([p["latitude"], p["longitude"], 1.0])
    return locations
