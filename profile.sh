#!/usr/bin/env bash
set -e

DURATION=${1:-60}
OUTPUT=${2:-profile.svg}
PORT=5000

cleanup() {
    echo "Stopping server..."
    kill $SERVER_PID 2>/dev/null || true
    wait $SERVER_PID 2>/dev/null || true
}
trap cleanup EXIT

echo "Starting Skystream server on port $PORT..."
python -m skystream.manager --port $PORT &
SERVER_PID=$!

echo "Waiting for server..."
for i in $(seq 1 30); do
    if curl -s http://localhost:$PORT/ > /dev/null 2>&1; then
        echo "Server ready (PID $SERVER_PID)"
        break
    fi
    sleep 1
done

echo "Starting py-spy profiling for ${DURATION}s -> $OUTPUT"
py-spy record -o "$OUTPUT" --pid $SERVER_PID --duration $DURATION &
SPY_PID=$!

sleep 2

# Generate load: download weather + predict
echo "Triggering prediction load..."
python -c "
import requests, json

BASE = 'http://localhost:$PORT/api/v1'

# Download weather
r = requests.post(BASE + '/weather/download', json={
    'latitude': 47.92, 'longitude': 106.92, 'location_name': 'Ulaanbaatar'
})
data = r.json()
print(f'Download: {data.get(\"status\", \"error\")} - {data.get(\"row_count\", 0)} rows')

fname = data.get('filename', '')

# Run prediction
r = requests.post(BASE + '/predict', json={
    'weather_file': fname,
    'launch_latitude': 47.92,
    'launch_longitude': 106.92,
    'ascent_rate': 5.0,
    'burst_altitude': 30000,
    'descent_rate': 5.0
})
data = r.json()
print(f'Predict: {data.get(\"status\", \"error\")} - {data.get(\"ensemble_count\", 0)} ensemble runs')
"

wait $SPY_PID
echo "Done! Open $OUTPUT in a browser to view flamegraph."
