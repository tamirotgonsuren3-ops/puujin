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


from skystream import solver, models
from skystream.dataset import Dataset as WindDataset
from skystream.warnings import WarningCounts
from ruaumoko import Dataset as ElevationDataset


app = Flask(__name__)

API_VERSION = 1
LATEST_DATASET_KEYWORD = "latest"
PROFILE_STANDARD = "standard_profile"
PROFILE_FLOAT = "float_profile"
BASE_PREDICTIONS = 300
DEFAULT_CONFIG_FILE = "base_config.json"

# Util functions ##############################################################
def ruaumoko_ds():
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

    # Dataset
    req['dataset'] = _extract_parameter(data, "dataset", _rfc3339_to_timestamp,
                                        LATEST_DATASET_KEYWORD)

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


# Response ####################################################################
def run_prediction(req):
    """
    Run the prediction.
    """
    # Response dict
    resp = {
        "request": req,
        "prediction": [],
    }

    warningcounts = WarningCounts()

    # Find wind data location
    ds_dir = app.config.get('WIND_DATASET_DIR', WindDataset.DEFAULT_DIRECTORY)

    # Dataset
    try:
        if req['dataset'] == LATEST_DATASET_KEYWORD:
            skystream_ds = WindDataset.open_latest(persistent=True, directory=ds_dir)
        else:
            skystream_ds = WindDataset(datetime.fromtimestamp(req['dataset']), directory=ds_dir)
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
    Endpoint for running macro predictions via HTTP POST.
    Expects JSON containing the base_config.
    """
    g.request_start_time = time.time()

    try:
        base_config = request.get_json(force=True)
        if not base_config:
            raise RequestException("No JSON data provided in the request.")

        results = macro_funct_predictions(base_config)

        g.request_complete_time = time.time()
        return jsonify(results), 200

    except RequestException as e:
        # Handle malformed input
        return jsonify({"error": str(e)}), 400

    except Exception as e:
        # Unexpected internal error
        raise InternalException(f"Macro prediction failed: {str(e)}")


@app.route('/')
def index():
    return 'Hello, world! This is the Skystream API.'

