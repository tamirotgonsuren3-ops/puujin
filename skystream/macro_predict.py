# import os
# import json
# import requests
# import numpy as np
# import datetime
# import time
# import logging

# from skystream.api import run_prediction  


# BASE_PREDICTIONS = 300
# DEFAULT_CONFIG_FILE = "base_config.json"

# logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


# def load_base_config(config_path: str) -> dict:
#     try:
#         with open(config_path, 'r') as file:
#             config = json.load(file)
#         logging.info(f"Base configuration loaded from {config_path}.")
#         return config
#     except Exception as e:
#         logging.error(f"Failed to load base configuration: {e}")
#         raise


# def macro_funct_predictions(base_config: dict=None) -> list:
#     if base_config is None:
#         base_config = load_base_config(DEFAULT_CONFIG_FILE)

#     required_keys = [
#         'launch_latitude', 'launch_longitude', 'launch_datetime',
#         'ascent_rate', 'descent_rate', 'burst_altitude', 'model'
#     ]
#     for key in required_keys:
#         if key not in base_config:
#             logging.error(f"Missing required key in base configuration: {key}")
#             return []

#     logging.info(f"Starting macro prediction with {BASE_PREDICTIONS} variants for model '{base_config['model']}'.")

#     ascent_rates = np.random.normal(
#         loc=base_config['ascent_rate'],
#         scale=base_config['ascent_rate'] * 0.10,
#         size=BASE_PREDICTIONS
#     )

#     descent_rates = np.random.normal(
#         loc=base_config['descent_rate'],
#         scale=base_config['descent_rate'] * 0.10,
#         size=BASE_PREDICTIONS
#     )

#     burst_altitudes = np.random.normal(
#         loc=base_config['burst_altitude'],
#         scale=500.0,
#         size=BASE_PREDICTIONS
#     )

#     all_results = []

#     for i in range(BASE_PREDICTIONS):
#         params = {
#             'launch_latitude': base_config['launch_latitude'],
#             'launch_longitude': base_config['launch_longitude'],
#             'launch_datetime': base_config['launch_datetime'],
#             'burst_altitude': float(burst_altitudes[i]),
#             'ascent_rate': float(ascent_rates[i]),
#             'descent_rate': float(descent_rates[i]),
#             'dataset': LATEST_DATASET_KEYWORD,
#             'profile': PROFILE_STANDARD
#         }

#         try:
#             time.sleep(0.1)  # throttle to be cautious
#             logging.info(f'Running prediction {i+1}/{BASE_PREDICTIONS} with params: {params}')
#             result = run_prediction(params)
#             all_results.append(result)
#         except (InvalidDatasetException, PredictionException) as e:
#             logging.error(f"Prediction {i+1} failed: {e}")
#         except Exception as e:
#             logging.exception(f"Unexpected error during prediction {i+1}: {e}")

#     logging.info(f"Macro prediction completed with {len(all_results)} successful responses.")
#     return all_results


# def extract_first_landing_point(results: list):
#     if not results:
#         logging.warning("No results available to extract landing point.")
#         return

#     try:
#         last_stage = results[0]['prediction'][-1]
#         landing_point = last_stage['trajectory'][-1]
#         print("\nFirst result landing point:")
#         print(f"  Latitude: {landing_point['latitude']}")
#         print(f"  Longitude: {landing_point['longitude']}")
#     except (IndexError, KeyError) as e:
#         logging.error(f"Error extracting landing point: {e}")
#         print("Raw first result:")
#         print(json.dumps(results[0], indent=2))
