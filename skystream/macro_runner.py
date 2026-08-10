import json
import logging
import argparse
from skystream.api import macro_funct_predictions 

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

def run_macro_prediction_from_file(config_path: str): # Load base configuration from a JSON file and run macro predictions
    with open(config_path, 'r') as f:
        base_config = json.load(f)
    
    results = macro_funct_predictions(base_config)
    logger.info("Macro prediction completed.")
    return results

# CLI interface
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run macro predictions with a base config JSON.")
    parser.add_argument('--config', required=True, help='Path to base configuration JSON file.')
    args = parser.parse_args()

    try:
        results = run_macro_prediction_from_file(args.config)
        print(json.dumps(results, indent=2))
    except Exception as e:
        logger.error(f"Error running macro predictions: {e}")
