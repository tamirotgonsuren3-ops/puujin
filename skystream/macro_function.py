import requests
import numpy as np
import datetime
import time
import logging

# --- Configuration ---
# This URL works when the script is run from within the Docker network
# For local testing, you might use 'http://localhost:5000'

API_URL = "http://skystream-api:5000/api/v1/"
NUM_PREDICTIONS = 300
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def run_macro_prediction(base_config: dict):
    """
    Performs a macro prediction by running multiple perturbed simulations.

    Args:
        base_config (dict): A dictionary containing the base prediction parameters.
            - launch_latitude (float)
            - launch_longitude (float)
            - launch_datetime (str): ISO 8601 format (e.g., "2025-07-29T12:00:00Z")
            - burst_altitude (float): in meters
            - ascent_rate (float): in m/s
            - descent_rate (float): in m/s
            - model (str): "GFS" or "KIM"

    Returns:
        list: A list of successful JSON prediction responses from the API.
    """
    logging.info(f"Starting macro prediction with {NUM_PREDICTIONS} variants for model '{base_config['model']}'.")
    
    # --- Generate Perturbed Values ---
    # We use a normal distribution. The 'scale' is the standard deviation.
    # Let's assume a 10% std dev for rates and 500m for burst altitude.
    ascent_rates = np.random.normal(
        loc=base_config['ascent_rate'], 
        scale=base_config['ascent_rate'] * 0.10, 
        size=NUM_PREDICTIONS
    )
    descent_rates = np.random.normal(
        loc=base_config['descent_rate'], 
        scale=base_config['descent_rate'] * 0.10, 
        size=NUM_PREDICTIONS
    )
    burst_altitudes = np.random.normal(
        loc=base_config['burst_altitude'], 
        scale=500.0, # 500m standard deviation
        size=NUM_PREDICTIONS
    )
    
    all_results = []
    
    for i in range(NUM_PREDICTIONS):
        # Construct the specific parameters for this single run
        params = {
            'launch_latitude': base_config['launch_latitude'],
            'launch_longitude': base_config['launch_longitude'],
            'launch_datetime': base_config['launch_datetime'],
            'ascent_rate': round(ascent_rates[i], 2),
            'descent_rate': round(descent_rates[i], 2),
            'burst_altitude': round(burst_altitudes[i], 2),
            'dataset': base_config['model'], # API uses 'dataset' for model type
            'format': 'json'
        }
        
        try:
            # Add a small delay to avoid overwhelming the API
            time.sleep(0.1) 
            
            logging.info(f"Running prediction {i+1}/{NUM_PREDICTIONS}...")
            response = requests.get(API_URL, params=params, timeout=60) # 60-second timeout
            
            # Check for successful response
            if response.status_code == 200:
                all_results.append(response.json())
            else:
                logging.error(f"Prediction {i+1} failed with status {response.status_code}: {response.text}")

        except requests.exceptions.RequestException as e:
            logging.error(f"Prediction {i+1} failed with exception: {e}")
            
    logging.info(f"Macro prediction complete. Successfully gathered {len(all_results)} results.")
    return all_results

if __name__ == '__main__':
    # --- Example Usage ---
    # This is the base configuration for our set of predictions.
    # The launch_datetime should be within the range of your available weather data.
    config = {
        "launch_latitude": 35.1983,   # Jinju, South Korea
        "launch_longitude": 128.0934, # Jinju, South Korea
        "launch_datetime": "2025-07-29T15:00:00Z", # Example launch time
        "burst_altitude": 30000.0,    # 30 km
        "ascent_rate": 5.0,           # 5 m/s
        "descent_rate": 8.0,          # 8 m/s
        "model": "KIM"                # Can be "GFS" or "KIM"
    }

    # Run the simulation
    results = run_macro_prediction(config)
    
    # In the next phase, we will process this 'results' list
    if results:
        print(f"\nSuccessfully completed {len(results)} predictions.")
        print("First result landing point:")
        # The actual structure might differ, adjust based on the final API response
        try:
            last_stage = results[0]['prediction'][-1]
            last_point = last_stage['trajectory'][-1]
            print(f"  Lat: {last_point['latitude']}, Lon: {last_point['longitude']}")
        except (IndexError, KeyError) as e:
            print(f"Could not extract landing point from first result. Error: {e}")
            print(f"First result data: {results[0]}")