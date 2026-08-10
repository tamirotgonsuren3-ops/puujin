# Skystream Balloon Prediction — Performance Optimization Prompt

## Background

Skystream is a high-altitude balloon landing prediction system. It downloads weather data from Open-Meteo API (GFS model, 15 pressure levels, 3-day forecast), then runs Monte Carlo ensemble predictions to estimate the balloon's trajectory and landing zone.

The codebase has **two independent prediction pipelines**:

1. **Original Skystream** — Uses global GRIB weather datasets (multi-GB), Cython extensions (`interpolate`, `solver`), and complex physics. Slow but accurate.

2. **New custom pipeline** — Uses only user-selected location weather data (~1000 rows CSV from Open-Meteo API), with a simple trajectory integrator + Monte Carlo ensemble. Much lighter, but still had performance issues (which have since been partially addressed — see below).

## The Optimized Code

The optimization focused on the **new custom pipeline** in these files:

### `skystream/weather.py`
```python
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
    """Legacy function — kept for backward compatibility"""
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
```

### `skystream/predictor.py`
```python
import math
import random
import logging
import numpy as np
from datetime import datetime, timezone
from . import weather

logger = logging.getLogger("skystream.predictor")

R = 6371009.0
PI_180 = math.pi / 180.0
_180_PI = 180.0 / math.pi

def predict_trajectory(interpolator, launch_lat, launch_lon, launch_time,
                       ascent_rate, burst_altitude, descent_rate,
                       dt=180.0):
    if isinstance(launch_time, str):
        launch_ts = _rfc3339_to_ts(launch_time)
    elif isinstance(launch_time, (int, float)):
        launch_ts = launch_time
    else:
        launch_ts = launch_time.timestamp()

    lat, lon, alt = launch_lat, launch_lon, 0.0
    ascent_traj = [(lat, lon, alt, launch_ts)]

    time_since_launch = 0.0
    while alt < burst_altitude:
        time_since_launch += dt
        t = launch_ts + time_since_launch
        u, v = interpolator.get_wind(alt)
        dlat = _180_PI * v / R
        dlon = _180_PI * u / (R * math.cos(lat * PI_180))
        lat += dlat * dt
        lon += dlon * dt
        alt += ascent_rate * dt
        ascent_traj.append((lat, lon, alt, t))

    descent_traj = []
    while alt > 0:
        time_since_launch += dt
        t = launch_ts + time_since_launch
        u, v = interpolator.get_wind(alt)
        dlat = _180_PI * v / R
        dlon = _180_PI * u / (R * math.cos(lat * PI_180))
        lat += dlat * dt
        lon += dlon * dt
        alt -= descent_rate * dt
        descent_traj.append((lat, lon, max(alt, 0), t))

    return {
        "ascent": [{"latitude": p[0], "longitude": p[1] % 360, "altitude": p[2],
                     "datetime": _ts_to_rfc3339(p[3])} for p in ascent_traj],
        "descent": [{"latitude": p[0], "longitude": p[1] % 360, "altitude": p[2],
                      "datetime": _ts_to_rfc3339(p[3])} for p in descent_traj],
        "landing": {...},
        "burst": {...}
    }


def run_ensemble(weather_rows, launch_lat, launch_lon, launch_time,
                 ascent_rate, burst_altitude, descent_rate,
                 n=200):
    interpolator = weather.WindInterpolator(weather_rows)
    results = []
    for _ in range(n):
        ar = random.gauss(ascent_rate, ascent_rate * 0.10)
        ba = random.gauss(burst_altitude, 500.0)
        dr = random.gauss(descent_rate, descent_rate * 0.10)
        ar = max(ar, 0.5)
        ba = max(ba, launch_lat + 100)
        dr = max(dr, 0.5)
        try:
            traj = predict_trajectory(interpolator, launch_lat, launch_lon,
                                      launch_time, ar, ba, dr)
            results.append(traj)
        except Exception as e:
            logger.warning(f"Ensemble variant failed: {e}")
    return results
```

### `skystream/api.py` (relevant endpoint)
```python
@app.route('/api/v{0}/predict'.format(API_VERSION), methods=['POST'])
def predict():
    g.request_start_time = time.time()
    try:
        data = request.get_json(force=True)
        weather_filename = data.get("weather_file")
        fpath = weather_module.get_weather_path(weather_filename)
        weather_rows = weather_module.load_csv(fpath)

        launch_lat = float(data.get("launch_latitude", weather_rows[0]["latitude"] if weather_rows else 47.92))
        launch_lon = float(data.get("launch_longitude", weather_rows[0]["longitude"] if weather_rows else 106.92))
        launch_time = data.get("launch_datetime", datetime.datetime.now(datetime.timezone.utc).isoformat())
        ascent_rate = float(data.get("ascent_rate", 5.0))
        burst_altitude = float(data.get("burst_altitude", 30000.0))
        descent_rate = float(data.get("descent_rate", 5.0))

        interpolator = weather_module.WindInterpolator(weather_rows)

        ideal = predictor_module.predict_trajectory(
            interpolator, launch_lat, launch_lon, launch_time,
            ascent_rate, burst_altitude, descent_rate)

        ensemble = predictor_module.run_ensemble(
            weather_rows, launch_lat, launch_lon, launch_time,
            ascent_rate, burst_altitude, descent_rate, n=200)

        heatmap = predictor_module.format_heatmap_data(ensemble)

        return jsonify({
            "status": "success",
            "ideal": ideal,
            "ensemble_count": len(ensemble),
            "heatmap": heatmap,
            "landing_points": predictor_module.format_landing_points(ensemble),
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
```

## Current Performance

With the existing optimizations already applied:
- 200 ensemble runs + 1 ideal trajectory → **~0.113 seconds**
- Ascent: ~35 steps, Descent: ~34 steps per trajectory (dt=180s)
- Weather data: ~1000 rows (72 timestamps × 15 pressure levels)

## Your Task

Optimize this code **further** for speed while maintaining prediction accuracy.

### Constraints
1. **Accuracy**: A prediction with exactly the same inputs should produce landing coordinates within ~1km of the current output. Small numerical differences from floating-point reordering are acceptable, but the physics must remain correct.
2. **No external dependencies**: You may use numpy, scipy, Python standard library only. No new pip packages.
3. **No code outside these files**: Only modify `skystream/weather.py`, `skystream/predictor.py`, and `skystream/api.py`.
4. **The `wind_at_altitude` legacy function** must remain (API consumers may call it directly).

### Ideas to Consider (not exhaustive)
- Vectorize the entire trajectory computation using NumPy (avoid Python while loops)
- Batch the 200 ensemble members for vectorized computation
- Use Numba JIT compilation
- Replace the dict-based trajectory output format with more efficient structures
- Reduce redundant trigonometric calculations (`math.cos(lat * PI_180)` computed every step when lat changes only slightly)
- Use `math.hypot`, `math.atan2` for wind conversion
- Parallelize with `concurrent.futures`
- Profile with `py-spy` or `cProfile` to find remaining bottlenecks
- Pre-compute `u, v` components during CSV load instead of during WindInterpolator construction
- Use `__slots__` or dataclasses for row data
- Read CSV with numpy (`np.genfromtxt` or `np.loadtxt`) instead of csv.DictReader

### Evaluation Criteria
1. **Speed**: Time for a complete prediction (200 ensemble + 1 ideal), measured with `time.time()` in the API endpoint
2. **Correctness**: Landing coordinates must match baseline within ~1km
3. **Code quality**: Readable, well-structured, maintainable

### How to Test

```bash
# Install dependencies
pip install numpy flask requests strict-rfc3339

# Start server
python -m skystream.manager --port 5000 &

# Run benchmark
python -c "
import requests, time
BASE = 'http://localhost:5000/api/v1'
# Download weather
r = requests.post(BASE + '/weather/download', json={
    'latitude': 47.92, 'longitude': 106.92, 'location_name': 'Ulaanbaatar'
})
fname = r.json()['filename']
# Predict
t0 = time.time()
r = requests.post(BASE + '/predict', json={
    'weather_file': fname, 'launch_latitude': 47.92, 'launch_longitude': 106.92,
    'ascent_rate': 5.0, 'burst_altitude': 30000, 'descent_rate': 5.0
})
elapsed = time.time() - t0
print(f'{r.json()[\"ensemble_count\"]} runs in {elapsed:.3f}s')
"

kill %1
```

## Current Baseline

| Metric | Value |
|--------|-------|
| 200 ensemble time | ~0.113s |
| Ascent steps | 35 |
| Descent steps | 34 |
| Landing coordinates | ~(47.60, 108.26) |

Can you beat this? The goal is **<0.05s** for 200 ensemble runs.
