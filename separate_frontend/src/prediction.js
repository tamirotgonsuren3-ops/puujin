import { runPrediction } from './api.js';
import { showToast } from './main.js';
import { drawPrediction, clearTrajectory, getMap } from './map.js';

export function setupPrediction() {
  document.getElementById('btn-predict').addEventListener('click', onPredict);
}

async function onPredict() {
  const weatherFile = document.getElementById('pred-weather-file').value;
  if (!weatherFile) { showToast('Please select weather data first!', 'warning'); return; }
  const lat = parseFloat(document.getElementById('pred-lat').value) ||
              parseFloat(document.getElementById('weather-lat').value) || 47.92;
  const lon = parseFloat(document.getElementById('pred-lon').value) ||
              parseFloat(document.getElementById('weather-lon').value) || 106.92;
  const ascentRate = parseFloat(document.getElementById('pred-ascent-rate').value) || 5.0;
  const burstAlt = parseFloat(document.getElementById('pred-burst-alt').value) || 30000;
  const descentRate = parseFloat(document.getElementById('pred-descent-rate').value) || 5.0;
  const btn = document.getElementById('btn-predict');
  const status = document.getElementById('prediction-status');
  btn.disabled = true; btn.innerHTML = '<span class="spinner"></span> Predicting...';
  status.innerHTML = '';
  clearTrajectory();
  try {
    const data = await runPrediction({
      weather_file: weatherFile,
      launch_latitude: lat, launch_longitude: lon,
      ascent_rate: ascentRate, burst_altitude: burstAlt, descent_rate: descentRate,
    });
    if (data.status === 'error') {
      showToast('Prediction failed: ' + data.message, 'error');
      status.innerHTML = `<p class="text-muted">Error: ${data.message}</p>`;
      return;
    }
    const ideal = data.ideal;
    const landing = ideal.landing;
    const burst = ideal.burst;
    status.innerHTML = `
      <div class="stat-card"><div class="label">Launch Point</div><div class="value">${lat.toFixed(4)}, ${lon.toFixed(4)}</div></div>
      <div class="stat-card"><div class="label">Burst Altitude</div><div class="value">${burst.altitude.toLocaleString()} m</div></div>
      <div class="stat-card"><div class="label">Landing Point</div><div class="value">${landing.latitude.toFixed(4)}, ${landing.longitude.toFixed(4)}</div></div>
      <div class="stat-card"><div class="label">Ensemble Runs</div><div class="value">${data.ensemble_count}</div></div>`;
    if (data.landing_points && data.landing_points.length > 0) {
      const lats = data.landing_points.map(p => p.latitude);
      const lons = data.landing_points.map(p => p.longitude);
      const mnLat = lats.reduce((a, b) => a + b, 0) / lats.length;
      const mnLon = lons.reduce((a, b) => a + b, 0) / lons.length;
      const stdLat = Math.sqrt(lats.reduce((s, v) => s + (v - mnLat)**2, 0) / lats.length);
      const stdLon = Math.sqrt(lons.reduce((s, v) => s + (v - mnLon)**2, 0) / lons.length);
      status.innerHTML += `
        <div class="stat-card"><div class="label">Mean Landing</div><div class="value">${mnLat.toFixed(4)}, ${mnLon.toFixed(4)}</div></div>
        <div class="stat-card"><div class="label">Std Dev (Lat/Lon)</div><div class="value">${stdLat.toFixed(4)} / ${stdLon.toFixed(4)}</div></div>
        <div class="stat-card"><div class="label">95% Confidence</div><div class="value">${(2.45 * Math.sqrt(stdLat**2 + stdLon**2) * 111).toFixed(1)} km</div></div>`;
    }
    drawPrediction(ideal, lat, lon, data.heatmap);
    showToast(`Prediction complete! ${data.ensemble_count} ensemble runs`, 'success');
  } catch (e) {
    showToast('Server error: ' + e.message, 'error');
    status.innerHTML = `<p class="text-muted">Error: ${e.message}</p>`;
  } finally {
    btn.disabled = false; btn.innerHTML = 'Predict Launch Point';
  }
}
