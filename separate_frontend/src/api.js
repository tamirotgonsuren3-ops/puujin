const API_BASE = '/api/v1';

async function apiFetch(path, options = {}) {
  const url = `${API_BASE}${path}`;
  const resp = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  });
  return resp.json();
}

export async function downloadWeather(lat, lon, name) {
  return apiFetch('/weather/download', {
    method: 'POST',
    body: JSON.stringify({ latitude: lat, longitude: lon, location_name: name }),
  });
}

export async function listWeather() {
  return apiFetch('/weather/list');
}

export async function viewWeather(filename) {
  return apiFetch(`/weather/view?filename=${encodeURIComponent(filename)}`);
}

export async function deleteWeather(filename) {
  return apiFetch('/weather/delete', {
    method: 'POST',
    body: JSON.stringify({ filename }),
  });
}

export async function runPrediction(params) {
  return apiFetch('/predict', {
    method: 'POST',
    body: JSON.stringify(params),
  });
}

export async function findBestSites(lat, lon, radiusKm, ascentRate, burstAlt, descentRate, tuning = {}) {
  return apiFetch('/best_launch_sites', {
    method: 'POST',
    body: JSON.stringify({
      latitude: lat, longitude: lon, radius_km: radiusKm,
      ascent_rate: ascentRate, burst_altitude: burstAlt, descent_rate: descentRate,
      ...tuning,
    }),
  });
}
