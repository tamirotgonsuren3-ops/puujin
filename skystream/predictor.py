import math
import random
import logging
from datetime import datetime, timezone
import numpy as np
from . import weather

logger = logging.getLogger("skystream.predictor")

R = 6371009.0
PI_180 = math.pi / 180.0
_180_PI = 180.0 / math.pi
_KM_PER_DEG = 111.195

def _rfc3339_to_ts(s):
    from strict_rfc3339 import rfc3339_to_timestamp
    return rfc3339_to_timestamp(s)

def _ts_to_rfc3339(ts):
    from strict_rfc3339 import timestamp_to_rfc3339_utcoffset
    return timestamp_to_rfc3339_utcoffset(ts)

def predict_trajectory(interpolator, launch_lat, launch_lon, launch_time,
                       ascent_rate, burst_altitude, descent_rate,
                       dt=180.0, wind_scale=1.0):
    if isinstance(launch_time, str):
        launch_ts = _rfc3339_to_ts(launch_time)
    elif isinstance(launch_time, (int, float)):
        launch_ts = launch_time
    else:
        launch_ts = launch_time.timestamp()

    t = launch_ts
    lat, lon, alt = launch_lat, launch_lon, 0.0
    ascent_traj = [(lat, lon, alt, t)]

    time_since_launch = 0.0
    while alt < burst_altitude:
        time_since_launch += dt
        t = launch_ts + time_since_launch
        u, v = interpolator.get_wind(alt)
        if wind_scale != 1.0:
            u *= wind_scale
            v *= wind_scale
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
        if wind_scale != 1.0:
            u *= wind_scale
            v *= wind_scale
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
                 n=200, ascent_sigma=0.10, burst_sigma_m=500.0,
                 descent_sigma=0.10, wind_sigma=0.0):
    """
    Run a Monte-Carlo ensemble of ``n`` trajectories.

    Each member perturbs the ascent rate (fractional sigma ``ascent_sigma``),
    the burst altitude (absolute sigma ``burst_sigma_m`` in metres), the
    descent rate (fractional sigma ``descent_sigma``) and optionally applies
    a multiplicative wind uncertainty ``wind_sigma`` (0.0 = no uncertainty),
    modelling forecast error for the whole flight.
    """
    interpolator = weather.WindInterpolator(weather_rows)
    ascent_sigma = max(float(ascent_sigma), 0.0)
    burst_sigma_m = max(float(burst_sigma_m), 0.0)
    descent_sigma = max(float(descent_sigma), 0.0)
    wind_sigma = max(float(wind_sigma), 0.0)
    results = []
    for _ in range(n):
        ar = random.gauss(ascent_rate, ascent_rate * ascent_sigma)
        ba = random.gauss(burst_altitude, burst_sigma_m)
        dr = random.gauss(descent_rate, descent_rate * descent_sigma)
        ws = 1.0 + random.gauss(0.0, wind_sigma)
        ar = max(ar, 0.5)
        ba = max(ba, launch_lat + 100)
        dr = max(dr, 0.5)
        try:
            traj = predict_trajectory(interpolator, launch_lat, launch_lon,
                                      launch_time, ar, ba, dr, wind_scale=ws)
            results.append(traj)
        except Exception as e:
            logger.warning(f"Ensemble variant failed: {e}")
    return results

def format_landing_points(results):
    return [
        {"latitude": r["landing"]["latitude"], "longitude": r["landing"]["longitude"]}
        for r in results
    ]


def _lon_norm(lon):
    """Normalise a 0..360 longitude into -180..180."""
    lon = float(lon) % 360.0
    if lon > 180.0:
        lon -= 360.0
    return lon


def _haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(float, (lat1, lon1, lat2, lon2))
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2.0) ** 2
         + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2))
         * math.sin(dlon / 2.0) ** 2)
    return 6371.0 * 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def _to_km_xy(points):
    """Project lat/lon points to local km coordinates around their centroid."""
    lats = [p["latitude"] for p in points]
    lons = [_lon_norm(p["longitude"]) for p in points]
    lat0 = sum(lats) / len(lats)
    lon0 = sum(lons) / len(lons)
    x = [(lon - lon0) * _KM_PER_DEG * math.cos(math.radians(lat0)) for lon in lons]
    y = [(lat - lat0) * _KM_PER_DEG for lat in lats]
    return lat0, lon0, np.asarray(x, dtype=float), np.asarray(y, dtype=float)


def landing_stats(results):
    """
    Landing-point statistics: mean, standard deviation and the radius that
    contains 95%/99% of ensemble landings (measured from the mean point).
    """
    points = format_landing_points(results)
    n = len(points)
    if not n:
        return None
    lats = [p["latitude"] for p in points]
    lons = [_lon_norm(p["longitude"]) for p in points]
    mean_lat = sum(lats) / n
    mean_lon = sum(lons) / n
    std_lat = math.sqrt(sum((x - mean_lat) ** 2 for x in lats) / n)
    std_lon = math.sqrt(sum((x - mean_lon) ** 2 for x in lons) / n)
    dists = sorted(_haversine_km(mean_lat, mean_lon, lats[i], lons[i])
                   for i in range(n))
    return {
        "mean_latitude": round(mean_lat, 5),
        "mean_longitude": round(mean_lon, 5),
        "std_latitude": round(std_lat, 5),
        "std_longitude": round(std_lon, 5),
        "radius_km_95": round(dists[min(n - 1, int(0.95 * n))], 2),
        "radius_km_99": round(dists[min(n - 1, int(0.99 * n))], 2),
        "runs": n,
    }


def _local_density_kde(points, sigma_km=3.0):
    """
    Gaussian kernel-density weight per landing point, in km space.
    Dense regions get larger weights so the heatmap reflects the true
    probability density instead of a uniform per-point weight.
    """
    lat0, lon0, x, y = _to_km_xy(points)
    n = len(x)
    if n == 0:
        return np.array([]), lat0, lon0, x, y
    sigma_km = max(float(sigma_km), 0.5)
    dx = x[:, None] - x[None, :]
    dy = y[:, None] - y[None, :]
    d2 = dx * dx + dy * dy
    density = np.exp(-d2 / (2.0 * sigma_km * sigma_km)).sum(axis=1)
    return density, lat0, lon0, x, y


def format_heatmap_data(results, sigma_km=3.0):
    """
    Convert landing points into heatmap data with probability-density weights:
    ``[[latitude, longitude, weight], ...]`` where weights are normalised so
    the densest landing area has weight 1.0.
    """
    points = format_landing_points(results)
    if not points:
        return []
    density, lat0, lon0, x, y = _local_density_kde(points, sigma_km)
    peak = float(density.max()) if len(density) else 1.0
    if peak <= 0:
        peak = 1.0
    return [
        [p["latitude"], _lon_norm(p["longitude"]), float(w) / peak]
        for p, w in zip(points, density)
    ]


def compute_landing_probabilities(results, max_zones=3, zone_radius_km=12.0):
    """
    Group ensemble landing points into compact "probability zones" and return
    the most probable landing areas with their probabilities.

    Seeds are picked from the densest unassigned points first, and every point
    within ``zone_radius_km`` of a seed joins its zone. This keeps zones compact
    even when landings spread along the wind direction.
    """
    points = format_landing_points(results)
    total = len(points)
    if not total:
        return {"zones": [], "total_runs": 0}
    max_zones = max(1, int(max_zones))
    zone_radius_km = max(float(zone_radius_km), 1.0)

    norm = [{"latitude": p["latitude"], "longitude": _lon_norm(p["longitude"])}
            for p in points]
    density, lat0, lon0, x, y = _local_density_kde(
        norm, sigma_km=max(zone_radius_km / 2.0, 2.0))

    dx = x[:, None] - x[None, :]
    dy = y[:, None] - y[None, :]
    d_km = np.sqrt(dx * dx + dy * dy)

    order = np.argsort(-density)
    assigned = np.zeros(total, dtype=bool)
    clusters = []
    for i in order:
        if assigned[i]:
            continue
        mask = (d_km[i] <= zone_radius_km) & ~assigned
        if mask.any():
            members = np.nonzero(mask)[0]
            assigned[mask] = True
            clusters.append(members)

    clusters.sort(key=len, reverse=True)
    zones = []
    for members in clusters[:max_zones]:
        clat = sum(norm[j]["latitude"] for j in members) / len(members)
        clon = sum(norm[j]["longitude"] for j in members) / len(members)
        radius = max(_haversine_km(clat, clon,
                                   norm[j]["latitude"], norm[j]["longitude"])
                     for j in members)
        zones.append({
            "latitude": round(clat, 5),
            "longitude": round(clon, 5),
            "radius_km": round(radius, 2),
            "landing_count": len(members),
            "probability": round(len(members) / total * 100.0, 1),
        })
    return {"zones": zones, "total_runs": total}
