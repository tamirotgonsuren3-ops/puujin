// State
let map, heatLayer, ascentLine, descentLine, launchMarker, burstMarker, landingMarker;
let currentWeatherFile = null;
let currentWeatherRows = [];

// Sites state
let sitesMarkers = [];
let sitesHeatLayers = [];
let sitesTrajectoryLayers = [];
let activeSiteIdx = -1;
let currentSitesData = null;
const SITE_COLORS = ['#4caf50', '#ff9800', '#f44336'];

// Init map
function initMap() {
  map = L.map('map', {
    center: [47.92, 106.92],
    zoom: 5,
    zoomControl: true,
  });

  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; OS Contributors',
    maxZoom: 18,
  }).addTo(map);

  // Layer control
  heatLayer = L.heatLayer([], {
    radius: 25,
    blur: 15,
    maxZoom: 10,
    max: 1.0,
    gradient: {
      0.0: '#00ff00',
      0.25: '#ffff00',
      0.5: '#ff8800',
      0.75: '#ff4400',
      1.0: '#ff0000',
    },
  }).addTo(map);

  // Legend
  const legend = L.control({ position: 'bottomright' });
  legend.onAdd = function () {
    const div = L.DomUtil.create('div', 'legend');
    div.innerHTML = `
      <h4>Probability</h4>
      <div class="legend-gradient" style="background: linear-gradient(to right, #00ff00, #ffff00, #ff8800, #ff4400, #ff0000);"></div>
      <div style="display:flex;justify-content:space-between;">
        <span>Low</span><span>High</span>
      </div>
    `;
    return div;
  };
  legend.addTo(map);

  // Map click — sets lat/lon for active tab
  map.on('click', function(e) {
    var lat = e.latlng.lat.toFixed(4);
    var lng = e.latlng.lng.toFixed(4);
    var page = document.querySelector('.nav-btn.active');
    if (!page) return;
    switch (page.dataset.page) {
      case 'weather':
        document.getElementById('weather-lat').value = lat;
        document.getElementById('weather-lon').value = lng;
        break;
      case 'predict':
        document.getElementById('pred-lat').value = lat;
        document.getElementById('pred-lon').value = lng;
        break;
      case 'sites':
        document.getElementById('sites-lat').value = lat;
        document.getElementById('sites-lon').value = lng;
        document.getElementById('sites-results-section').style.display = 'none';
        document.getElementById('sites-detail').classList.add('hidden');
        clearSitesOverlays();
        currentSitesData = null;
        if (window._sitesCenterMarker) map.removeLayer(window._sitesCenterMarker);
        window._sitesCenterMarker = L.circleMarker([lat, lng], {
          color: '#4fc3f7', fillColor: '#4fc3f7', fillOpacity: 0.8, radius: 8,
        }).addTo(map);
        window._sitesCenterMarker.bindPopup('Center: ' + lat + ', ' + lng).openPopup();
        break;
    }
  });

  // Get user location
  if (navigator.geolocation) {
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const { latitude, longitude } = pos.coords;
        map.setView([latitude, longitude], 8);
        document.getElementById('weather-lat').value = latitude.toFixed(4);
        document.getElementById('weather-lon').value = longitude.toFixed(4);
        document.getElementById('pred-lat').placeholder = latitude.toFixed(4);
        document.getElementById('pred-lon').placeholder = longitude.toFixed(4);
      },
      () => {
        // Default to UB
        document.getElementById('weather-lat').value = '47.92';
        document.getElementById('weather-lon').value = '106.92';
      }
    );
  }
}

// Navigation
document.querySelectorAll('.nav-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById('page-' + btn.dataset.page).classList.add('active');
  });
});

// Toast notifications
function showToast(message, type = 'info', duration = 4000) {
  const container = document.getElementById('toast-container');
  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.textContent = message;
  container.appendChild(toast);
  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transition = 'opacity 0.3s';
    setTimeout(() => toast.remove(), 300);
  }, duration);
}

// ---------- WEATHER ----------

async function downloadWeather() {
  const lat = parseFloat(document.getElementById('weather-lat').value);
  const lon = parseFloat(document.getElementById('weather-lon').value);
  const name = document.getElementById('weather-location-name').value.trim() || `${lat}_${lon}`;

  if (isNaN(lat) || isNaN(lon)) {
    showToast('Please enter valid Latitude and Longitude!', 'error');
    return;
  }
  if (lat < -90 || lat > 90 || lon < -180 || lon > 180) {
    showToast('Invalid coordinates! Latitude: -90-90, Longitude: -180-180', 'error');
    return;
  }

  const btn = document.getElementById('btn-download-weather');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Downloading...';

  try {
    const resp = await fetch('/api/v1/weather/download', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ latitude: lat, longitude: lon, location_name: name }),
    });
    const data = await resp.json();

    if (data.status === 'success') {
      showToast(`${data.row_count} weather data rows downloaded!`, 'success');
      loadWeatherList();
    } else {
      showToast('Error: ' + (data.message || 'Unknown'), 'error');
    }
  } catch (e) {
    showToast('Cannot connect to server: ' + e.message, 'error');
  } finally {
    btn.disabled = false;
    btn.innerHTML = '⬇ Download Weather';
  }
}

async function loadWeatherList() {
  try {
    const resp = await fetch('/api/v1/weather/list');
    const data = await resp.json();
    const container = document.getElementById('weather-list');
    const select = document.getElementById('pred-weather-file');

    if (!data.files || data.files.length === 0) {
      container.innerHTML = '<p class="text-muted">No weather data yet.</p>';
      select.innerHTML = '<option value="">-- Download weather data first --</option>';
      return;
    }

    let html = '';
    let selectHtml = '<option value="">-- Select weather file --</option>';

    data.files.forEach(f => {
      const dt = new Date(f.modified).toLocaleString();
      const loc = f.location_name || 'Unknown';
      const coord = f.latitude ? `${f.latitude.toFixed(2)}, ${f.longitude.toFixed(2)}` : '';
      html += `
        <div class="weather-item">
          <div class="info">
            <div class="name">${loc}</div>
            <div class="meta">${coord} • ${dt} • ${f.row_count} rows</div>
          </div>
          <div class="actions">
            <button class="btn btn-sm" onclick="selectWeather('${f.filename}')">Select</button>
            <button class="btn btn-sm btn-danger" onclick="deleteWeather('${f.filename}')">✕</button>
          </div>
        </div>
      `;
      selectHtml += `<option value="${f.filename}">${loc} (${coord}) - ${dt}</option>`;
    });

    container.innerHTML = html;
    select.innerHTML = selectHtml;
  } catch (e) {
    console.error('Failed to load weather list:', e);
  }
}

async function selectWeather(filename) {
  currentWeatherFile = filename;
  document.getElementById('pred-weather-file').value = filename;

  try {
    const resp = await fetch(`/api/v1/weather/view?filename=${encodeURIComponent(filename)}`);
    const data = await resp.json();

    if (data.error) {
      showToast('Error: ' + data.error, 'error');
      return;
    }

    currentWeatherRows = data.rows || [];
    showWeatherDetail(data);
    showToast(`"${filename}" selected`, 'success');

    document.querySelector('[data-page="predict"]').click();

    if (data.rows && data.rows.length > 0) {
      const first = data.rows[0];
      if (first.latitude && first.longitude) {
        document.getElementById('pred-lat').value = first.latitude;
        document.getElementById('pred-lon').value = first.longitude;
        map.setView([first.latitude, first.longitude], 8);
      }
    }
  } catch (e) {
    showToast('Error: ' + e.message, 'error');
  }
}

function showWeatherDetail(data) {
  const panel = document.getElementById('right-panel');
  panel.classList.add('visible');

  const info = document.getElementById('weather-info');
  const tbody = document.getElementById('weather-tbody');

  const first = data.rows[0] || {};
  const rowCount = data.rows.length;
  const uniqueTimes = new Set(data.rows.map(r => r.timestamp)).size;

  info.innerHTML = `
    <div class="stat-card">
      <div class="label">Location</div>
      <div class="value">${first.location_name || 'Unknown'} (${first.latitude || '?'}, ${first.longitude || '?'})</div>
    </div>
    <div class="stat-card">
      <div class="label">Time Steps / Pressure Levels</div>
      <div class="value">${uniqueTimes} hrs × ${Math.round(rowCount / uniqueTimes)} levels</div>
    </div>
  `;

  // Show first time step data in table
  const firstTime = data.rows.filter(r => r.timestamp === data.rows[0].timestamp).slice(0, 15);
  tbody.innerHTML = firstTime.map(r => `
    <tr>
      <td>${r.timestamp || ''}</td>
      <td>${r.pressure_hPa || ''}</td>
      <td>${r.geopotential_height_m != null ? Math.round(r.geopotential_height_m) : ''}</td>
      <td>${r.wind_speed_ms != null ? r.wind_speed_ms.toFixed(1) : ''}</td>
      <td>${r.wind_direction_deg != null ? Math.round(r.wind_direction_deg) : ''}</td>
      <td>${r.temperature_c != null ? r.temperature_c.toFixed(1) : ''}</td>
    </tr>
  `).join('');

  document.getElementById('weather-detail').classList.remove('hidden');
  document.getElementById('prediction-result').classList.add('hidden');
}

async function deleteWeather(filename) {
  if (!confirm(`Delete "${filename}"?`)) return;
  try {
    await fetch('/api/v1/weather/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ filename }),
    });
    showToast('Deleted', 'success');
    loadWeatherList();

    if (currentWeatherFile === filename) {
      currentWeatherFile = null;
      currentWeatherRows = [];
      document.getElementById('right-panel').classList.remove('visible');
    }
  } catch (e) {
    showToast('Delete error: ' + e.message, 'error');
  }
}

// ---------- PREDICTION ----------

async function runPrediction() {
  const weatherFile = currentWeatherFile || document.getElementById('pred-weather-file').value;
  if (!weatherFile) {
    showToast('Please select weather data first!', 'warning');
    return;
  }

  const lat = parseFloat(document.getElementById('pred-lat').value) ||
              parseFloat(document.getElementById('weather-lat').value) || 47.92;
  const lon = parseFloat(document.getElementById('pred-lon').value) ||
              parseFloat(document.getElementById('weather-lon').value) || 106.92;

  const ascentRate = parseFloat(document.getElementById('pred-ascent-rate').value) || 5.0;
  const burstAlt = parseFloat(document.getElementById('pred-burst-alt').value) || 30000;
  const descentRate = parseFloat(document.getElementById('pred-descent-rate').value) || 5.0;

  const btn = document.getElementById('btn-predict');
  const status = document.getElementById('prediction-status');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Predicting...';
  status.innerHTML = '';

  clearMapOverlays();

  try {
    const resp = await fetch('/api/v1/predict', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        weather_file: weatherFile,
        launch_latitude: lat,
        launch_longitude: lon,
        ascent_rate: ascentRate,
        burst_altitude: burstAlt,
        descent_rate: descentRate,
        ensemble_size: parseInt(document.getElementById('pred-ensemble').value) || 200,
        ascent_sigma_percent: parseFloat(document.getElementById('pred-ascent-sigma').value),
        burst_sigma_m: parseFloat(document.getElementById('pred-burst-sigma').value),
        descent_sigma_percent: parseFloat(document.getElementById('pred-descent-sigma').value),
        wind_sigma_percent: parseFloat(document.getElementById('pred-wind-sigma').value),
        heatmap_sigma_km: parseFloat(document.getElementById('pred-heat-sigma').value),
        zone_radius_km: parseFloat(document.getElementById('pred-zone-radius').value),
        max_zones: parseInt(document.getElementById('pred-max-zones').value) || 3,
      }),
    });
    const data = await resp.json();

    if (data.status === 'error') {
      showToast('Prediction failed: ' + data.message, 'error');
      status.innerHTML = `<p class="text-muted">❌ Error: ${data.message}</p>`;
      return;
    }

    showPredictionResult(data, lat, lon);
    showToast(`Prediction complete! ${data.ensemble_count} ensemble runs`, 'success');
  } catch (e) {
    showToast('Server error: ' + e.message, 'error');
    status.innerHTML = `<p class="text-muted">❌ Error: ${e.message}</p>`;
  } finally {
    btn.disabled = false;
    btn.innerHTML = '🎯 Predict Location';
  }
}

function showPredictionResult(data, launchLat, launchLon) {
  const panel = document.getElementById('right-panel');
  panel.classList.add('visible');
  document.getElementById('prediction-result').classList.remove('hidden');
  document.getElementById('weather-detail').classList.add('hidden');

  const ideal = data.ideal;
  const landing = ideal.landing;
  const burst = ideal.burst;
  const ascent = ideal.ascent;
  const descent = ideal.descent;

  // Stats
  const info = document.getElementById('prediction-info');
  info.innerHTML = `
    <div class="stat-card">
      <div class="label">Launch Point</div>
      <div class="value">${launchLat.toFixed(4)}, ${launchLon.toFixed(4)}</div>
    </div>
    <div class="stat-card">
      <div class="label">Burst Altitude</div>
      <div class="value">${burst.altitude.toLocaleString()} m</div>
    </div>
    <div class="stat-card">
      <div class="label">Landing Point</div>
      <div class="value">${landing.latitude.toFixed(4)}, ${landing.longitude.toFixed(4)}</div>
    </div>
    <div class="stat-card">
      <div class="label">Ensemble Runs</div>
      <div class="value">${data.ensemble_count}</div>
    </div>
  `;

  // Landing stats
  const stats = document.getElementById('landing-stats');
  if (data.landing_stats) {
    const ls = data.landing_stats;
    stats.innerHTML = `
      <h4>Landing Statistics</h4>
      <div class="stat-card">
        <div class="label">Mean Landing Point</div>
        <div class="value">${ls.mean_latitude}, ${ls.mean_longitude}</div>
      </div>
      <div class="stat-card">
        <div class="label">Std Deviation (Lat/Lon)</div>
        <div class="value">±${ls.std_latitude.toFixed(4)}° / ±${ls.std_longitude.toFixed(4)}°</div>
      </div>
      <div class="stat-card">
        <div class="label">95% Containment Radius</div>
        <div class="value">~${ls.radius_km_95} km</div>
      </div>
      <div class="stat-card">
        <div class="label">99% Containment Radius</div>
        <div class="value">~${ls.radius_km_99} km</div>
      </div>
    `;
  } else if (data.landing_points && data.landing_points.length > 0) {
    const lats = data.landing_points.map(p => p.latitude);
    const lons = data.landing_points.map(p => p.longitude);
    const meanLat = lats.reduce((a, b) => a + b, 0) / lats.length;
    const meanLon = lons.reduce((a, b) => a + b, 0) / lons.length;
    const stdLat = Math.sqrt(lats.reduce((s, v) => s + (v - meanLat) ** 2, 0) / lats.length);
    const stdLon = Math.sqrt(lons.reduce((s, v) => s + (v - meanLon) ** 2, 0) / lons.length);

    stats.innerHTML = `
      <h4>Landing Statistics</h4>
      <div class="stat-card">
        <div class="label">Mean Landing Point</div>
        <div class="value">${meanLat.toFixed(4)}, ${meanLon.toFixed(4)}</div>
      </div>
      <div class="stat-card">
        <div class="label">Std Deviation (Lat/Lon)</div>
        <div class="value">±${stdLat.toFixed(4)}° / ±${stdLon.toFixed(4)}°</div>
      </div>
      <div class="stat-card">
        <div class="label">95% Confidence Radius</div>
        <div class="value">~${(2.45 * Math.sqrt(stdLat ** 2 + stdLon ** 2) * 111).toFixed(1)} km</div>
      </div>
    `;
  }

  // Most probable landing areas
  const probs = data.landing_probabilities;
  if (probs && probs.zones && probs.zones.length > 0) {
    const zoneColors = ['#e74c3c', '#e67e22', '#f1c40f', '#27ae60', '#2980b9'];
    let zoneHtml = `<h4>Most Probable Landing Areas</h4>`;
    probs.zones.forEach((z, i) => {
      const color = zoneColors[i] || '#888';
      zoneHtml += `
        <div class="zone-row" style="margin-bottom:8px">
          <div style="display:flex;justify-content:space-between;font-size:12px;margin-bottom:2px">
            <span style="font-weight:700;color:${color}">#${i + 1} — ${z.probability}%</span>
            <span class="text-muted">${z.landing_count} runs · r≈${z.radius_km} km</span>
          </div>
          <div style="background:#2a2a3e;border-radius:4px;height:10px;overflow:hidden">
            <div style="height:100%;width:${z.probability}%;background:${color}"></div>
          </div>
          <div style="font-size:11px;color:#aaa;margin-top:2px">${z.latitude}, ${z.longitude}</div>
        </div>`;
    });
    stats.innerHTML += zoneHtml;
  }

  // Draw on map
  drawPrediction(ideal, data.launch_lat || launchLat, data.launch_lon || launchLon, data.heatmap,
                 data.tuning && data.tuning.heatmap_sigma_km);
}

function drawPrediction(ideal, launchLat, launchLon, heatmapData, heatSigmaKm) {
  clearMapOverlays();

  // Scale heat layer to the requested smoothing
  const sigma = parseFloat(heatSigmaKm) || 3.0;
  const radius = Math.min(45, Math.max(15, Math.round(sigma * 8)));
  heatLayer.setOptions({ radius: radius, blur: Math.max(8, Math.round(radius * 0.6)) });

  // Launch marker
  launchMarker = L.circleMarker([launchLat, launchLon], {
    color: '#2196f3', fillColor: '#2196f3', fillOpacity: 0.8, radius: 10,
  }).addTo(map);
  launchMarker.bindPopup('<b>🚀 Launch Point</b>');

  // Ascent trajectory
  if (ideal.ascent && ideal.ascent.length > 0) {
    const ascentCoords = ideal.ascent.map(p => [p.latitude, p.longitude]);
    ascentLine = L.polyline(ascentCoords, {
      color: '#2196f3', weight: 3, opacity: 0.7,
    }).addTo(map);
  }

  // Descent trajectory
  if (ideal.descent && ideal.descent.length > 0) {
    const descentCoords = ideal.descent.map(p => [p.latitude, p.longitude]);
    descentLine = L.polyline(descentCoords, {
      color: '#f44336', weight: 3, opacity: 0.7, dashArray: '8, 6',
    }).addTo(map);
  }

  // Burst marker
  if (ideal.burst) {
    burstMarker = L.circleMarker([ideal.burst.latitude, ideal.burst.longitude], {
      color: '#ff9800', fillColor: '#ff9800', fillOpacity: 0.8, radius: 8,
    }).addTo(map);
    burstMarker.bindPopup(`<b>💥 Burst Point</b><br>Altitude: ${ideal.burst.altitude.toLocaleString()} m`);
  }

  // Landing marker
  if (ideal.landing) {
    landingMarker = L.circleMarker([ideal.landing.latitude, ideal.landing.longitude], {
      color: '#f44336', fillColor: '#f44336', fillOpacity: 0.8, radius: 10,
    }).addTo(map);
    landingMarker.bindPopup('<b>🛬 Landing Point</b>');
  }

  // Heatmap
  if (heatmapData && heatmapData.length > 0) {
    heatLayer.setLatLngs(heatmapData);
  }

  // Fit map to show entire trajectory
  const allPoints = [];
  if (ideal.ascent) ideal.ascent.forEach(p => allPoints.push([p.latitude, p.longitude]));
  if (ideal.descent) ideal.descent.forEach(p => allPoints.push([p.latitude, p.longitude]));
  if (allPoints.length > 0) {
    const bounds = L.latLngBounds(allPoints);
    map.fitBounds(bounds.pad(0.2));
  }
}

function clearMapOverlays() {
  if (ascentLine) { map.removeLayer(ascentLine); ascentLine = null; }
  if (descentLine) { map.removeLayer(descentLine); descentLine = null; }
  if (launchMarker) { map.removeLayer(launchMarker); launchMarker = null; }
  if (burstMarker) { map.removeLayer(burstMarker); burstMarker = null; }
  if (landingMarker) { map.removeLayer(landingMarker); landingMarker = null; }
  heatLayer.setLatLngs([]);
}

// ---------- BEST LAUNCH SITES ----------

function numberedIcon(num, color) {
  return L.divIcon({
    html: '<div style="width:32px;height:32px;border-radius:50%;background:' + color + ';color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:16px;box-shadow:0 2px 6px rgba(0,0,0,0.4);border:2px solid #fff;">' + num + '</div>',
    className: '',
    iconSize: [32, 32],
    iconAnchor: [16, 16],
    popupAnchor: [0, -18],
  });
}

async function findBestSites() {
  console.log('findBestSites called');
  var lat = parseFloat(document.getElementById('sites-lat').value);
  var lon = parseFloat(document.getElementById('sites-lon').value);
  var radius = parseFloat(document.getElementById('sites-radius').value);
  var ascent = parseFloat(document.getElementById('sites-ascent').value) || 5.0;
  var burst = parseFloat(document.getElementById('sites-burst').value) || 30000;
  var descent = parseFloat(document.getElementById('sites-descent').value) || 5.0;

  if (isNaN(lat) || isNaN(lon)) {
    showToast('Click on the map to select a center point!', 'warning');
    return;
  }
  if (isNaN(radius) || radius < 1 || radius > 200) {
    showToast('Radius must be between 1 and 200 km', 'warning');
    return;
  }

  var btn = document.getElementById('btn-find-sites');
  var status = document.getElementById('sites-status');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Searching (fetching weather + predictions)...';
  status.innerHTML = '';
  document.getElementById('sites-results-section').style.display = 'none';
  document.getElementById('sites-detail').classList.add('hidden');
  clearSitesOverlays();
  currentSitesData = null;

  try {
    console.log('Fetching /api/v1/best_launch_sites...');
    var resp = await fetch('/api/v1/best_launch_sites', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        latitude: lat, longitude: lon, radius_km: radius,
        ascent_rate: ascent, burst_altitude: burst, descent_rate: descent,
        ensemble_size: parseInt(document.getElementById('sites-ensemble').value) || 50,
        wind_sigma_percent: parseFloat(document.getElementById('sites-wind-sigma').value),
        heatmap_sigma_km: parseFloat(document.getElementById('sites-heat-sigma').value),
        zone_radius_km: parseFloat(document.getElementById('sites-zone-radius').value),
      }),
    });
    var data = await resp.json();
    console.log('API response:', data.status);

    if (data.status === 'error') {
      showToast('Error: ' + (data.message || 'Unknown'), 'error');
      status.innerHTML = '<p class="text-muted">Error: ' + data.message + '</p>';
      return;
    }

    console.log('Processing', data.best_sites.length, 'sites');
    currentSitesData = data.best_sites;
    displaySitesResults(data.best_sites, data.candidates_evaluated);
    document.getElementById('sites-results-section').style.display = 'block';
    var hasPred = data.best_sites.some(function(s) { return s.prediction; });
    document.getElementById('sites-legend').style.display = hasPred ? 'block' : 'none';

    // Show in right panel
    try {
      var panel = document.getElementById('right-panel');
      panel.classList.add('visible');
      document.getElementById('sites-detail').classList.remove('hidden');
      document.getElementById('weather-detail').classList.add('hidden');
      document.getElementById('prediction-result').classList.add('hidden');
      showSitesDetail(data.best_sites);
    } catch (panelErr) {
      console.error('Panel error:', panelErr);
      showToast('Panel error: ' + panelErr.message, 'error');
    }

    showToast('Found ' + data.best_sites.length + ' best sites from ' + data.candidates_evaluated + ' candidates', 'success');
  } catch (e) {
    console.error('findBestSites error:', e);
    showToast('Server error: ' + e.message, 'error');
    status.innerHTML = '<p class="text-muted">Error: ' + e.message + '</p>';
  } finally {
    btn.disabled = false;
    btn.innerHTML = '🔍 Find Best Launch Sites';
  }
}

function displaySitesResults(sites, evaluated) {
  var container = document.getElementById('sites-results');
  var labels = ['Best Choice', 'Second Choice', 'Third Choice'];
  var html = '<p class="text-muted" style="margin-bottom:8px">Evaluated ' + evaluated + ' candidate points</p>';

  sites.forEach(function(site, i) {
    var hasPred = site.prediction && site.prediction.heatmap && site.prediction.heatmap.length > 0;
    html += '<div class="site-card" style="border-left-color:' + SITE_COLORS[i] + '">';
    html += '<div class="rank" style="color:' + SITE_COLORS[i] + '">#' + (i + 1) + ' - ' + labels[i] + '</div>';
    html += '<div class="coords">' + site.latitude + ', ' + site.longitude + '</div>';
    html += '<div class="distance">' + site.distance_km + ' km from center</div>';
    html += '<div class="score" style="color:' + SITE_COLORS[i] + '">Score: ' + site.score + '</div>';
    html += '<div class="reasons">' + site.reasons + '</div>';
    if (hasPred) {
      html += '<button class="btn-sites-heat" style="background:' + SITE_COLORS[i] + '" onclick="toggleSiteHeatmap(' + i + ')">Show Heatmap</button>';
    }
    html += '</div>';
  });
  container.innerHTML = html;

  // Draw numbered markers on map
  clearSitesOverlays();
  sites.forEach(function(site, i) {
    var m = L.marker([site.latitude, site.longitude], {
      icon: numberedIcon(i + 1, SITE_COLORS[i]),
    }).addTo(map);
    m.bindPopup(
      '<b>#' + (i + 1) + ' Launch Site</b><br/>' +
      'Score: ' + site.score + '<br/>' +
      site.latitude + ', ' + site.longitude + '<br/>' +
      site.distance_km + ' km from center<br/>' +
      site.reasons
    );
    m.siteIdx = i;
    m.on('click', function() { toggleSiteHeatmap(this.siteIdx); });
    sitesMarkers.push(m);
  });

  var allPoints = sites.map(function(s) { return [s.latitude, s.longitude]; });
  if (allPoints.length) {
    map.fitBounds(L.latLngBounds(allPoints).pad(0.3));
  }
}

function showSitesDetail(sites) {
  var container = document.getElementById('sites-detail-content');
  var html = '';
  sites.forEach(function(site, i) {
    var hasPred = site.prediction && site.prediction.ideal;
    html += '<div class="stat-card" style="border-left-color:' + SITE_COLORS[i] + '">';
    html += '<div class="label" style="color:' + SITE_COLORS[i] + ';font-weight:700">#' + (i + 1) + ' — Score: ' + site.score + '</div>';
    html += '<div class="value" style="font-size:0.9em">' + site.latitude + ', ' + site.longitude + '</div>';
    html += '<div class="label" style="margin-top:4px">' + site.distance_km + ' km from center</div>';
    if (hasPred) {
      var landing = site.prediction.ideal.landing;
      html += '<div class="label">Landing: ' + landing.latitude.toFixed(4) + ', ' + landing.longitude.toFixed(4) + '</div>';
      html += '<div class="label">' + site.prediction.ensemble_count + ' ensemble runs</div>';
      var ls = site.prediction.landing_stats;
      if (ls) {
        html += '<div class="label" style="margin-top:4px">95% containment: ~' + ls.radius_km_95 + ' km</div>';
      }
      var probs = site.prediction.landing_probabilities;
      if (probs && probs.zones && probs.zones.length) {
        html += '<div style="margin-top:6px;font-size:11px">';
        probs.zones.forEach(function(z, zi) {
          html += '<div style="display:flex;justify-content:space-between">' +
            '<span>Zone #' + (zi + 1) + '</span><span style="font-weight:700">' + z.probability + '%</span></div>';
        });
        html += '</div>';
      }
    }
    html += '</div>';
  });
  container.innerHTML = html;
}

function toggleSiteHeatmap(idx) {
  if (!currentSitesData || !currentSitesData[idx]) return;
  var site = currentSitesData[idx];
  if (!site.prediction || !site.prediction.heatmap || !site.prediction.heatmap.length) {
    showToast('No prediction data for site #' + (idx + 1), 'warning');
    return;
  }

  // Toggle if already showing
  if (activeSiteIdx === idx && sitesHeatLayers[idx] && map.hasLayer(sitesHeatLayers[idx])) {
    removeSiteHeatmap();
    return;
  }

  // Remove previous
  removeSiteHeatmap();
  activeSiteIdx = idx;

  // Heatmap layer
  var sigma = parseFloat(document.getElementById('sites-heat-sigma').value) || 3.0;
  var radius = Math.min(45, Math.max(15, Math.round(sigma * 8)));
  var hl = L.heatLayer(site.prediction.heatmap, {
    radius: radius, blur: Math.max(8, Math.round(radius * 0.6)), maxZoom: 10, max: 1.0,
    gradient: {
      0.0: SITE_COLORS[idx] + '00',
      0.3: SITE_COLORS[idx] + '66',
      0.6: SITE_COLORS[idx] + 'aa',
      1.0: SITE_COLORS[idx],
    },
  }).addTo(map);
  sitesHeatLayers[idx] = hl;

  // Trajectory lines
  var ideal = site.prediction.ideal;
  if (ideal && ideal.ascent && ideal.ascent.length) {
    var coords = ideal.ascent.map(function(p) { return [p.latitude, p.longitude]; });
    var line = L.polyline(coords, { color: SITE_COLORS[idx], weight: 2, opacity: 0.5, dashArray: '4, 4' }).addTo(map);
    sitesTrajectoryLayers.push(line);
  }
  if (ideal && ideal.descent && ideal.descent.length) {
    var coords = ideal.descent.map(function(p) { return [p.latitude, p.longitude]; });
    var line = L.polyline(coords, { color: SITE_COLORS[idx], weight: 2, opacity: 0.5, dashArray: '2, 6' }).addTo(map);
    sitesTrajectoryLayers.push(line);
  }
  if (ideal && ideal.landing) {
    var m = L.circleMarker([ideal.landing.latitude, ideal.landing.longitude], {
      color: SITE_COLORS[idx], fillColor: SITE_COLORS[idx], fillOpacity: 0.9, radius: 6,
    }).addTo(map);
    m.bindPopup('<b>#' + (idx + 1) + ' Predicted Landing</b>');
    sitesTrajectoryLayers.push(m);
  }
  if (ideal && ideal.burst) {
    var m = L.circleMarker([ideal.burst.latitude, ideal.burst.longitude], {
      color: '#fff', fillColor: SITE_COLORS[idx], fillOpacity: 0.7, radius: 5,
    }).addTo(map);
    m.bindPopup('<b>#' + (idx + 1) + ' Burst</b><br>' + ideal.burst.altitude.toLocaleString() + ' m');
    sitesTrajectoryLayers.push(m);
  }

  showToast('Showing landing heatmap for site #' + (idx + 1), 'info');
}

function removeSiteHeatmap() {
  sitesHeatLayers.forEach(function(l) { if (l && map.hasLayer(l)) map.removeLayer(l); });
  sitesHeatLayers = [];
  sitesTrajectoryLayers.forEach(function(l) { map.removeLayer(l); });
  sitesTrajectoryLayers = [];
  activeSiteIdx = -1;
}

function clearSitesOverlays() {
  removeSiteHeatmap();
  sitesMarkers.forEach(function(m) { map.removeLayer(m); });
  sitesMarkers = [];
  if (window._sitesCenterMarker) {
    map.removeLayer(window._sitesCenterMarker);
    window._sitesCenterMarker = null;
  }
}

// Init
document.addEventListener('DOMContentLoaded', () => {
  initMap();
  loadWeatherList();
  document.getElementById('btn-find-sites').addEventListener('click', findBestSites);
  // Auto-refresh weather list every 30s
  setInterval(loadWeatherList, 30000);
});
