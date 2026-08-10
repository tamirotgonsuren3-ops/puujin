# Copyright 2014 (C) Priyesh Patel
#
# This file is part of Skystream.
#
# Skystream is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Skystream is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with Skystream.  If not, see <http://www.gnu.org/licenses/>.

"""
Provide the HTTP API for Skystream.
"""

from flask import Flask, Blueprint,jsonify, request, g
from datetime import datetime
import time
import strict_rfc3339
import os
import json
import requests
import numpy as np
import datetime
import logging
import math
from pathlib import Path

from skystream.dataset import Dataset as WindDataset
from skystream.warnings import WarningCounts
from skystream import weather as weather_module
from skystream import predictor as predictor_module


app = Flask(__name__)

API_VERSION = 1
LATEST_DATASET_KEYWORD = "latest"
PROFILE_STANDARD = "standard_profile"
PROFILE_FLOAT = "float_profile"
BASE_PREDICTIONS = 300
DEFAULT_CONFIG_FILE = "base_config.json"

# Util functions ##############################################################
def ruaumoko_ds():
    from ruaumoko import Dataset as ElevationDataset
    if not hasattr("ruaumoko_ds", "once"):
        ds_loc = app.config.get('ELEVATION_DATASET', ElevationDataset.default_location)
        ruaumoko_ds.once = ElevationDataset(ds_loc)

    return ruaumoko_ds.once

def _rfc3339_to_timestamp(dt):
    """
    Convert from a RFC3339 timestamp to a UNIX timestamp.
    """
    return strict_rfc3339.rfc3339_to_timestamp(dt)


def _timestamp_to_rfc3339(dt):
    """
    Convert from a UNIX timestamp to a RFC3339 timestamp.
    """
    return strict_rfc3339.timestamp_to_rfc3339_utcoffset(dt)


def load_base_config(config_path: str) -> dict:
    try:
        with open(config_path, 'r') as file:
            config = json.load(file)
        logging.info(f"Base configuration loaded from {config_path}.")
        return config
    except Exception as e:
        logging.error(f"Failed to load base configuration: {e}")
        raise

def extract_first_landing_point(results: list):
    if not results:
        logging.warning("No results available to extract landing point.")
        return

    try:
        last_stage = results[0]['prediction'][-1]
        landing_point = last_stage['trajectory'][-1]
        print("\nFirst result landing point:")
        print(f"  Latitude: {landing_point['latitude']}")
        print(f"  Longitude: {landing_point['longitude']}")
    except (IndexError, KeyError) as e:
        logging.error(f"Error extracting landing point: {e}")
        print("Raw first result:")
        print(json.dumps(results[0], indent=2))




# Exceptions ##################################################################
class APIException(Exception):
    """
    Base API exception.
    """
    status_code = 500


class RequestException(APIException):
    """
    Raised if request is invalid.
    """
    status_code = 400


class InvalidDatasetException(APIException):
    """
    Raised if the dataset specified in the request is invalid.
    """
    status_code = 404


class PredictionException(APIException):
    """
    Raised if the solver raises an exception.
    """
    status_code = 500


class InternalException(APIException):
    """
    Raised when an internal error occurs.
    """
    status_code = 500


class NotYetImplementedException(APIException):
    """
    Raised when the functionality has not yet been implemented.
    """
    status_code = 501


# Request #####################################################################
def parse_request(data):
    """
    Parse the request.
    """
    req = {"version": API_VERSION}

    # Generic fields
    req['launch_latitude'] = \
        _extract_parameter(data, "launch_latitude", float,
                           validator=lambda x: -90 <= x <= 90)
    req['launch_longitude'] = \
        _extract_parameter(data, "launch_longitude", float,
                           validator=lambda x: 0 <= x < 360)
    req['launch_datetime'] = \
        _extract_parameter(data, "launch_datetime", _rfc3339_to_timestamp)
    req['launch_altitude'] = \
        _extract_parameter(data, "launch_altitude", float, ignore=True)

    # If no launch altitude provided, use Ruaumoko to look it up
    if req['launch_altitude'] is None:
        try:
            req['launch_altitude'] = ruaumoko_ds().get(req['launch_latitude'],
                                                       req['launch_longitude'])
        except Exception:
            raise InternalException("Internal exception experienced whilst " +
                                    "looking up 'launch_altitude'.")

    # Prediction profile
    req['profile'] = _extract_parameter(data, "profile", str,
                                        PROFILE_STANDARD)

    launch_alt = req["launch_altitude"]

    if req['profile'] == PROFILE_STANDARD:
        req['ascent_rate'] = _extract_parameter(data, "ascent_rate", float,
                                                validator=lambda x: x > 0)
        req['burst_altitude'] = \
            _extract_parameter(data, "burst_altitude", float,
                               validator=lambda x: x > launch_alt)
        req['descent_rate'] = _extract_parameter(data, "descent_rate", float,
                                                 validator=lambda x: x > 0)
    elif req['profile'] == PROFILE_FLOAT:
        req['ascent_rate'] = _extract_parameter(data, "ascent_rate", float,
                                                validator=lambda x: x > 0)
        req['float_altitude'] = \
            _extract_parameter(data, "float_altitude", float,
                               validator=lambda x: x > launch_alt)
        req['stop_datetime'] = \
            _extract_parameter(data, "stop_datetime", _rfc3339_to_timestamp,
                               validator=lambda x: x > req['launch_datetime'])
    else:
        raise RequestException("Unknown profile '%s'." % req['profile'])


    req['model'] = _extract_parameter(data, "model", str,default="gfs",validator=lambda x: x.lower() in ['gfs', 'kim'])
    # Dataset
    dataset_str = _extract_parameter(data, "dataset", str, LATEST_DATASET_KEYWORD)
    if dataset_str == LATEST_DATASET_KEYWORD:
        req['dataset'] = LATEST_DATASET_KEYWORD
    else:
        try:
            req['dataset'] = _rfc3339_to_timestamp(dataset_str)
        except Exception:
            raise RequestException("Unable to parse parameter 'dataset': %s." % dataset_str)

    return req

def _extract_parameter(data, parameter, cast, default=None, ignore=False,
                       validator=None):
    """
    Extract a parameter from the POST request and raise an exception if any
    parameter is missing or invalid.
    """
    if parameter not in data:
        if default is None and not ignore:
            raise RequestException("Parameter '%s' not provided in request." %
                                   parameter)
        return default

    try:
        result = cast(data[parameter])
    except Exception:
        raise RequestException("Unable to parse parameter '%s': %s." %
                               (parameter, data[parameter]))

    if validator is not None and not validator(result):
        raise RequestException("Invalid value for parameter '%s': %s." %
                               (parameter, data[parameter]))

    return result


def _tuning_params(data, ensemble_default=200):
    """
    Parse (and clamp) the user-tunable ensemble / probability parameters from
    the request body. All values fall back to sensible defaults when missing.
    """
    def _num(key, default, lo, hi):
        try:
            v = float(data.get(key, default))
        except (TypeError, ValueError):
            v = default
        return min(max(v, lo), hi)

    def _int(key, default, lo, hi):
        return int(round(_num(key, default, lo, hi)))

    return {
        "n": _int("ensemble_size", ensemble_default, 20, 2000),
        "ascent_sigma_percent": _num("ascent_sigma_percent", 10.0, 0, 50),
        "burst_sigma_m": _num("burst_sigma_m", 500.0, 0, 5000),
        "descent_sigma_percent": _num("descent_sigma_percent", 10.0, 0, 50),
        "wind_sigma_percent": _num("wind_sigma_percent", 0.0, 0, 50),
        "heatmap_sigma_km": _num("heatmap_sigma_km", 3.0, 0.5, 20),
        "zone_radius_km": _num("zone_radius_km", 12.0, 1, 100),
        "max_zones": _int("max_zones", 3, 1, 5),
    }


def _tuning_to_ensemble(tp):
    return {
        "n": tp["n"],
        "ascent_sigma": tp["ascent_sigma_percent"] / 100.0,
        "burst_sigma_m": tp["burst_sigma_m"],
        "descent_sigma": tp["descent_sigma_percent"] / 100.0,
        "wind_sigma": tp["wind_sigma_percent"] / 100.0,
    }


# Response ####################################################################
def run_prediction(req):
    """
    Run the prediction.
    """
    from skystream import solver, models

    # Response dict
    resp = {
        "request": req,
        "prediction": [],
    }

    warningcounts = WarningCounts()

    # Find wind data location
    base_ds_dir = app.config.get('WIND_DATASET_DIR', WindDataset.DEFAULT_DIRECTORY)
    model_name = req.get('model', 'gfs') # Get the model from the request
    ds_dir = os.path.join(base_ds_dir, model_name)
    # Dataset
    try:
        if req['dataset'] == LATEST_DATASET_KEYWORD:
            skystream_ds = WindDataset.open_latest(persistent=True, directory=ds_dir)
        else:
            requested_time = datetime.fromtimestamp(req['dataset'], tz=datetime.timezone.utc)
            
            available_datasets = []
            for item in os.listdir(ds_dir):
                item_path = os.path.join(ds_dir, item)
                if os.path.isfile(item_path):
                    try:
                        dt = datetime.datetime.strptime(item, '%Y%m%d%H%M').replace(tzinfo=datetime.timezone.utc)
                        available_datasets.append(dt)
                    except ValueError:
                        continue

            if not available_datasets:
                raise InvalidDatasetException("No datasets found in directory.")

            valid_datasets = [ds for ds in available_datasets if ds <= requested_time]

            if not valid_datasets:
                raise InvalidDatasetException(f"No dataset available at or before the requested time: {requested_time}")

            best_match = max(valid_datasets)
            
            print(f"Requested time: {requested_time}. Best dataset match found: {best_match}")
            
            skystream_ds = WindDataset(best_match, directory=ds_dir)

    except IOError:
        raise InvalidDatasetException("No matching dataset found.")
    except ValueError as e:
        raise InvalidDatasetException(*e.args)

    # Note that hours and minutes are set to 00 as Skystream uses hourly datasets
    resp['request']['dataset'] = \
            skystream_ds.ds_time.strftime("%Y-%m-%dT%H:00:00Z")

    # Stages
    if req['profile'] == PROFILE_STANDARD:
        stages = models.standard_profile(req['ascent_rate'],
                                         req['burst_altitude'],
                                         req['descent_rate'],
                                         skystream_ds,
                                         ruaumoko_ds(),
                                         warningcounts)
    elif req['profile'] == PROFILE_FLOAT:
        stages = models.float_profile(req['ascent_rate'],
                                      req['float_altitude'],
                                      req['stop_datetime'],
                                      skystream_ds,
                                      warningcounts)
    else:
        raise InternalException("No implementation for known profile.")

    # Run solver
    try:
        result = solver.solve(req['launch_datetime'], req['launch_latitude'],
                              req['launch_longitude'], req['launch_altitude'],
                              stages)
    except Exception as e:
        raise PredictionException("Prediction did not complete: '%s'." %
                                  str(e))

    # Format trajectory
    if req['profile'] == PROFILE_STANDARD:
        resp['prediction'] = _parse_stages(["ascent", "descent"], result)
    elif req['profile'] == PROFILE_FLOAT:
        resp['prediction'] = _parse_stages(["ascent", "float"], result)
    else:
        raise InternalException("No implementation for known profile.")

    # Convert request UNIX timestamps to RFC3339 timestamps
    for key in resp['request']:
        if "datetime" in key:
            resp['request'][key] = _timestamp_to_rfc3339(resp['request'][key])

    resp["warnings"] = warningcounts.to_dict()

    resp['request']['model'] = model_name
    return resp


def _parse_stages(labels, data):
    """
    Parse the predictor output for a set of stages.
    """
    assert len(labels) == len(data)

    prediction = []
    for index, leg in enumerate(data):
        stage = {}
        stage['stage'] = labels[index]
        stage['trajectory'] = [{
            'latitude': lat,
            'longitude': lon,
            'altitude': alt,
            'datetime': _timestamp_to_rfc3339(dt),
            } for dt, lat, lon, alt in leg]
        prediction.append(stage)
    return prediction


def macro_funct_predictions(base_config: dict) -> list:
    """
    Runs a macro prediction by generating perturbed variants and processing them
    through the standard prediction pipeline.
    """
    # --- 1. Validate the base configuration ---
    required_keys = ['launch_latitude', 'launch_longitude', 'launch_datetime', 
                     'ascent_rate', 'descent_rate', 'burst_altitude', 'model']
    if not all(key in base_config for key in required_keys):
        raise RequestException("Missing one or more required keys in the base configuration.")

    logging.info(f"Starting macro prediction for model '{base_config['model']}'.")

    # --- 2. Generate 300 perturbed variants ---
    
    ascent_rates = np.random.normal(loc=base_config['ascent_rate'], scale=base_config['ascent_rate'] * 0.10, size=BASE_PREDICTIONS)
    descent_rates = np.random.normal(loc=base_config['descent_rate'], scale=base_config['descent_rate'] * 0.10, size=BASE_PREDICTIONS)
    burst_altitudes = np.random.normal(loc=base_config['burst_altitude'], scale=500.0, size=BASE_PREDICTIONS)

    all_results = []
    
    # --- 3. Loop through variants and call the full prediction logic ---
    for i in range(BASE_PREDICTIONS):
        # Create the parameter dictionary for this specific variant
        variant_params = {
            'launch_latitude': base_config['launch_latitude'],
            'launch_longitude': base_config['launch_longitude'],
            'launch_datetime': base_config['launch_datetime'], # Keep as string for parse_request
            'burst_altitude': round(burst_altitudes[i], 2),
            'ascent_rate': round(ascent_rates[i], 2),
            'descent_rate': round(descent_rates[i], 2),
            'dataset': LATEST_DATASET_KEYWORD, 
            'profile': PROFILE_STANDARD
        }

        # If launch_altitude is in the base config, use it. Otherwise, parse_request will look it up.
        if 'launch_altitude' in base_config:
            variant_params['launch_altitude'] = base_config['launch_altitude']
            
        try:
            logging.info(f'Processing variant {i+1}/{BASE_PREDICTIONS}')
            
            # Using parse_request to validate and prepare the request object
            parsed_req = parse_request(variant_params)
            
            # call run_prediction with the properly formatted request
            result = run_prediction(parsed_req)
            all_results.append(result)

        except APIException as e:
            # Catch known API errors and log them without stopping the whole process
            logging.error(f"Variant {i+1} failed with a known API error: {e}")
        except Exception as e:
            # Catch unexpected errors
            logging.exception(f"Unexpected error processing variant {i+1}: {e}")

    logging.info(f"Macro prediction completed. Gathered {len(all_results)} successful results.")
    return all_results
    
# Weather endpoints ############################################################
@app.route('/api/v{0}/weather/download'.format(API_VERSION), methods=['POST'])
def weather_download():
    g.request_start_time = time.time()
    try:
        data = request.get_json(force=True)
        lat = float(data.get("latitude"))
        lon = float(data.get("longitude"))
        location_name = data.get("location_name", f"{lat}_{lon}")

        raw = weather_module.fetch_weather(lat, lon)
        rows = weather_module.weather_to_rows(raw, location_name)
        filename = weather_module.save_csv(rows)

        return jsonify({
            "status": "success",
            "filename": filename,
            "row_count": len(rows),
            "location_name": location_name,
            "latitude": lat,
            "longitude": lon,
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/api/v{0}/weather/list'.format(API_VERSION), methods=['GET'])
def weather_list():
    files = weather_module.list_weather()
    return jsonify({"files": files})

@app.route('/api/v{0}/weather/view'.format(API_VERSION), methods=['GET'])
def weather_view():
    filename = request.args.get("filename")
    if not filename:
        return jsonify({"error": "filename required"}), 400
    try:
        fpath = weather_module.get_weather_path(filename)
        rows = weather_module.load_csv(fpath)
        return jsonify({"rows": rows, "filename": filename})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/v{0}/weather/delete'.format(API_VERSION), methods=['POST'])
def weather_delete():
    data = request.get_json(force=True)
    filename = data.get("filename")
    if not filename:
        return jsonify({"error": "filename required"}), 400
    ok = weather_module.delete_weather(filename)
    return jsonify({"deleted": ok})

# Prediction endpoint ##########################################################
@app.route('/api/v{0}/predict'.format(API_VERSION), methods=['POST'])
def predict():
    g.request_start_time = time.time()
    try:
        data = request.get_json(force=True)
        weather_filename = data.get("weather_file")
        if not weather_filename:
            return jsonify({"error": "weather_file required"}), 400

        fpath = weather_module.get_weather_path(weather_filename)
        if not os.path.exists(fpath):
            return jsonify({"error": f"Weather file not found: {weather_filename}"}), 404

        weather_rows = weather_module.load_csv(fpath)

        launch_lat = float(data.get("launch_latitude", weather_rows[0]["latitude"] if weather_rows else 47.92))
        launch_lon = float(data.get("launch_longitude", weather_rows[0]["longitude"] if weather_rows else 106.92))
        launch_time = data.get("launch_datetime", datetime.datetime.now(datetime.timezone.utc).isoformat())

        ascent_rate = float(data.get("ascent_rate", 5.0))
        burst_altitude = float(data.get("burst_altitude", 30000.0))
        descent_rate = float(data.get("descent_rate", 5.0))

        tp = _tuning_params(data, ensemble_default=200)
        ensemble_kwargs = _tuning_to_ensemble(tp)

        interpolator = weather_module.WindInterpolator(weather_rows)

        ideal = predictor_module.predict_trajectory(
            interpolator, launch_lat, launch_lon, launch_time,
            ascent_rate, burst_altitude, descent_rate)

        ensemble = predictor_module.run_ensemble(
            weather_rows, launch_lat, launch_lon, launch_time,
            ascent_rate, burst_altitude, descent_rate, **ensemble_kwargs)

        heatmap = predictor_module.format_heatmap_data(
            ensemble, sigma_km=tp["heatmap_sigma_km"])

        g.request_complete_time = time.time()

        return jsonify({
            "status": "success",
            "ideal": ideal,
            "ensemble_count": len(ensemble),
            "heatmap": heatmap,
            "landing_points": predictor_module.format_landing_points(ensemble),
            "landing_stats": predictor_module.landing_stats(ensemble),
            "landing_probabilities": predictor_module.compute_landing_probabilities(
                ensemble, max_zones=tp["max_zones"],
                zone_radius_km=tp["zone_radius_km"]),
            "tuning": tp,
            "metadata": {
                "start_datetime": _timestamp_to_rfc3339(g.request_start_time),
                "complete_datetime": _timestamp_to_rfc3339(g.request_complete_time),
            }
        })

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

# Best Launch Sites endpoint ##################################################
def _haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def _generate_candidate_points(lat, lon, radius_km, n_points=12):
    points = []
    if n_points <= 1:
        return [(lat, lon)]
    inner = int(max(1, n_points // 3))
    outer = n_points - inner
    for i in range(inner):
        angle = 2 * math.pi * i / inner
        dist = radius_km * 0.35
        dlat = dist / 111.0
        dlon = dist / (111.0 * math.cos(math.radians(lat)))
        points.append((lat + dlat * math.cos(angle), lon + dlon * math.sin(angle)))
    for i in range(outer):
        angle = 2 * math.pi * i / outer + math.pi / outer
        dist = radius_km * 0.75
        dlat = dist / 111.0
        dlon = dist / (111.0 * math.cos(math.radians(lat)))
        points.append((lat + dlat * math.cos(angle), lon + dlon * math.sin(angle)))
    return points

def _score_launch_site(weather_rows):
    if not weather_rows:
        return 0, "No weather data"
    low_rows = [r for r in weather_rows if r.get("geopotential_height_m") is not None and r["geopotential_height_m"] <= 500]
    mid_rows = [r for r in weather_rows if r.get("geopotential_height_m") is not None and 500 < r["geopotential_height_m"] <= 2000]
    surface_speed = sum(r["wind_speed_ms"] or 0 for r in low_rows) / max(len(low_rows), 1)
    mid_speed = sum(r["wind_speed_ms"] or 0 for r in mid_rows) / max(len(mid_rows), 1)
    surface_score = max(0, 1 - surface_speed / 15)
    mid_score = max(0, 1 - mid_speed / 20)
    if len(weather_rows) > 1:
        heights = sorted([r["geopotential_height_m"] for r in weather_rows if r.get("geopotential_height_m") is not None])
        wind_speeds = []
        for h in heights:
            match = [r for r in weather_rows if r.get("geopotential_height_m") == h]
            if match:
                wind_speeds.append(match[0]["wind_speed_ms"] or 0)
        shear_penalty = 0
        if len(wind_speeds) > 1:
            diff = max(wind_speeds) - min(wind_speeds)
            shear_penalty = min(1, diff / 30)
        shear_score = 1 - shear_penalty
    else:
        shear_score = 0.5
    score = 0.5 * surface_score + 0.3 * mid_score + 0.2 * shear_score
    reasons = []
    if surface_speed < 3:
        reasons.append("Very light surface wind (ideal)")
    elif surface_speed < 6:
        reasons.append("Light surface wind (good)")
    elif surface_speed < 10:
        reasons.append("Moderate surface wind")
    else:
        reasons.append("Strong surface wind (less ideal)")
    if shear_score > 0.7:
        reasons.append("Low wind shear (stable profile)")
    elif shear_score > 0.4:
        reasons.append("Moderate wind shear")
    else:
        reasons.append("High wind shear (unstable)")
    return round(score, 4), "; ".join(reasons)

@app.route('/api/v{0}/best_launch_sites'.format(API_VERSION), methods=['POST'])
def best_launch_sites():
    g.request_start_time = time.time()
    try:
        data = request.get_json(force=True)
        lat = float(data.get("latitude"))
        lon = float(data.get("longitude"))
        radius_km = float(data.get("radius_km", 10))
        if radius_km < 1 or radius_km > 200:
            return jsonify({"error": "radius_km must be between 1 and 200"}), 400
        tp = _tuning_params(data, ensemble_default=50)
        ensemble_kwargs = _tuning_to_ensemble(tp)
        candidates = _generate_candidate_points(lat, lon, radius_km)
        all_sites = []
        for idx, (clat, clon) in enumerate(candidates):
            try:
                raw = weather_module.fetch_weather(clat, clon)
                rows = weather_module.weather_to_rows(raw, f"candidate_{idx}")
                score, reasons = _score_launch_site(rows)
                dist = _haversine_km(lat, lon, clat, clon)
                all_sites.append({
                    "latitude": clat, "longitude": clon,
                    "score": score, "distance_km": dist,
                    "reasons": reasons, "weather_rows": rows,
                })
            except Exception as e:
                all_sites.append({
                    "latitude": clat, "longitude": clon,
                    "score": 0, "distance_km": _haversine_km(lat, lon, clat, clon),
                    "reasons": f"Weather fetch failed: {str(e)}",
                    "weather_rows": [],
                })
        all_sites.sort(key=lambda x: x["score"], reverse=True)
        top3_sites = all_sites[:3]
        best_sites = []
        for i, site in enumerate(top3_sites):
            if not site["weather_rows"]:
                best_sites.append({
                    "latitude": round(site["latitude"], 4),
                    "longitude": round(site["longitude"], 4),
                    "score": site["score"],
                    "distance_km": round(site["distance_km"], 2),
                    "reasons": site["reasons"],
                    "prediction": None,
                })
                continue
            try:
                launch_time = datetime.datetime.now(datetime.timezone.utc).isoformat()
                ascent_rate = float(data.get("ascent_rate", 5.0))
                burst_altitude = float(data.get("burst_altitude", 30000.0))
                descent_rate = float(data.get("descent_rate", 5.0))
                interpolator = weather_module.WindInterpolator(site["weather_rows"])
                ideal = predictor_module.predict_trajectory(
                    interpolator, site["latitude"], site["longitude"], launch_time,
                    ascent_rate, burst_altitude, descent_rate)
                ensemble = predictor_module.run_ensemble(
                    site["weather_rows"], site["latitude"], site["longitude"], launch_time,
                    ascent_rate, burst_altitude, descent_rate, **ensemble_kwargs)
                heatmap = predictor_module.format_heatmap_data(
                    ensemble, sigma_km=tp["heatmap_sigma_km"])
                best_sites.append({
                    "latitude": round(site["latitude"], 4),
                    "longitude": round(site["longitude"], 4),
                    "score": site["score"],
                    "distance_km": round(site["distance_km"], 2),
                    "reasons": site["reasons"],
                    "prediction": {
                        "ideal": ideal,
                        "ensemble_count": len(ensemble),
                        "heatmap": heatmap[:500],
                        "landing_points": predictor_module.format_landing_points(ensemble),
                        "landing_stats": predictor_module.landing_stats(ensemble),
                        "landing_probabilities": predictor_module.compute_landing_probabilities(
                            ensemble, max_zones=tp["max_zones"],
                            zone_radius_km=tp["zone_radius_km"]),
                    },
                })
            except Exception as e:
                best_sites.append({
                    "latitude": round(site["latitude"], 4),
                    "longitude": round(site["longitude"], 4),
                    "score": site["score"],
                    "distance_km": round(site["distance_km"], 2),
                    "reasons": site["reasons"],
                    "prediction": None,
                    "prediction_error": str(e),
                })
        return jsonify({
            "status": "success",
            "center_latitude": lat,
            "center_longitude": lon,
            "radius_km": radius_km,
            "candidates_evaluated": len(all_sites),
            "tuning": tp,
            "best_sites": best_sites,
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

# Flask App ###################################################################
@app.route('/api/v{0}/'.format(API_VERSION), methods=['GET'])
def main():
    """
    Single API endpoint which accepts GET requests.
    """
    g.request_start_time = time.time()
    response = run_prediction(parse_request(request.args))
    g.request_complete_time = time.time()
    response['metadata'] = _format_request_metadata()
    return jsonify(response)


@app.errorhandler(APIException)
def handle_exception(error):
    """
    Return correct error message and HTTP status code for API exceptions.
    """
    response = {}
    response['error'] = {
        "type": type(error).__name__,
        "description": str(error)
    }
    g.request_complete_time = time.time()
    response['metadata'] = _format_request_metadata()
    return jsonify(response), error.status_code


def _format_request_metadata():
    """
    Format the request metadata for inclusion in the response.
    """
    return {
        "start_datetime": _timestamp_to_rfc3339(g.request_start_time),
        "complete_datetime": _timestamp_to_rfc3339(g.request_complete_time),
    }

@app.route('/api/v{0}/macro_predict'.format(API_VERSION), methods=['POST'])
def macro_predict_endpoint():
    """
    Endpoint for running macro predictions via HTTP POST.Runs multiple models
    Expects JSON containing the base_config.
    """
    g.request_start_time = time.time()

    try:
        base_config = request.get_json(force=True)
        if not base_config:
            raise RequestException("No JSON data provided in the request.")

        
        models_to_run=['gfs','kim']
        all_model_results={}

        # Loop through each model
        for model_name in models_to_run:
            print(f"\n--- Starting predictions for model: {model_name.upper()} ---")
            
            # Create a copy of the config for this model run
            model_config = base_config.copy()
            model_config['model'] = model_name # IMPORTANT: Set the model for this loop

            # --- Step 1: Run the "Ideal" Prediction for this model ---
            logging.info(f"Running ideal prediction for {model_name}...")
            ideal_params = model_config.copy()
            ideal_params['dataset'] = LATEST_DATASET_KEYWORD
            ideal_params['profile'] = PROFILE_STANDARD

            parsed_ideal_req = parse_request(ideal_params)
            ideal_prediction_result = run_prediction(parsed_ideal_req)

            # --- Step 2: Run the 300 simulations for this model ---
            results = macro_funct_predictions(model_config)

            # --- Step 3: Save results and generate statistics ---
            run_timestamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d_%H%M%S')
            output_dir_name = f"run_{model_name}_{run_timestamp}"
            output_dir = Path("/results") / output_dir_name
            output_dir.mkdir(parents=True, exist_ok=True)
            
            from skystream.csvformatter import format_csv
            from skystream.kmlformatter import format_kml
            from skystream.summary_csv_statistics import complete_ensemble_workflow

            ideal_csv_output = format_csv(ideal_prediction_result)
            ideal_kml_output = format_kml(ideal_prediction_result)
            (output_dir / "ideal_trajectory.csv").write_text(ideal_csv_output['data'])
            (output_dir / "ideal_trajectory.kml").write_text(ideal_kml_output['data'])

            # Generate and save ensemble statistics
            stats = complete_ensemble_workflow(results, output_dir)
            
            # Store the results for this model in our main dictionary
            all_model_results[model_name] = {
                "status": "success",
                "message": f"Macro prediction for {model_name.upper()} complete. Results saved to {output_dir_name}",
                "statistics": stats,
                "ideal_trajectory": ideal_prediction_result
            }

        g.request_complete_time = time.time()

        return jsonify({
            "run_metadata": {
                "start_time": _timestamp_to_rfc3339(g.request_start_time),
                "end_time": _timestamp_to_rfc3339(g.request_complete_time)
            },
            "comparison_results": all_model_results
        }), 200

    except RequestException as e:
        # Handle malformed input
        return jsonify({"error": str(e)}), 400

    except Exception as e:
        # Unexpected internal error
        raise InternalException(f"Macro prediction failed: {str(e)}")




