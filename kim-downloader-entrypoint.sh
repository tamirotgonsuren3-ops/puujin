#!/bin/bash
set -e

RAW_DATA_DIR="./kim_raw"
PROCESSED_DATA_DIR="/processed-data"
HEALTH_FILE="$PROCESSED_DATA_DIR/.healthy" # health signal file
SLEEP_DURATION="6h"

if [ -z "$KIM_KEY" ]; then
  echo "Error: KIM_KEY environment variable is not set."
  exit 1
fi
echo "export KIM_KEY=\"$KIM_KEY\"" > ~/.kim_api.env

echo "KIM Downloader service started."

while true; do
  # Remove old health file at the start of a new cycle
  rm -f "$HEALTH_FILE"

  echo "Starting new KIM data processing cycle at $(date)"
  bash ./fetch_kim.sh

  latest_raw_dir=$(ls -d $RAW_DATA_DIR/*/ | tail -n 1)

  if [ -d "$latest_raw_dir" ]; then
    echo "Processing data from $latest_raw_dir"
    bash ./process_kim.sh "$latest_raw_dir" "$PROCESSED_DATA_DIR"
    echo "Processing finished."
    # Create the health file to signal success
    touch "$HEALTH_FILE"
    echo "Health status set to OK."
  else
    echo "No new data found to process."
  fi

  rm -rf $RAW_DATA_DIR/*
  echo "Cycle complete. Sleeping for $SLEEP_DURATION..."
  sleep $SLEEP_DURATION
done