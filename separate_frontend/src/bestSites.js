import { findBestSites } from './api.js';
import { showToast } from './main.js';
import { setSitesClickHandler, showSitesResults, clearSitesMarkers, showSiteHeatmap, clearHeatmaps } from './map.js';

let currentSitesData = null;

export function setupBestSites() {
  setSitesClickHandler((lat, lng) => {
    document.getElementById('sites-lat').value = lat;
    document.getElementById('sites-lon').value = lng;
    document.getElementById('sites-results-section').style.display = 'none';
    clearSitesMarkers();
    currentSitesData = null;
  });
  document.getElementById('btn-find-sites').addEventListener('click', onFindSites);
}

async function onFindSites() {
  const lat = parseFloat(document.getElementById('sites-lat').value);
  const lon = parseFloat(document.getElementById('sites-lon').value);
  const radius = parseFloat(document.getElementById('sites-radius').value);
  const ascent = parseFloat(document.getElementById('sites-ascent').value) || 5.0;
  const burst = parseFloat(document.getElementById('sites-burst').value) || 30000;
  const descent = parseFloat(document.getElementById('sites-descent').value) || 5.0;

  if (isNaN(lat) || isNaN(lon)) {
    showToast('Click on the map to select a center point!', 'warning');
    return;
  }
  if (isNaN(radius) || radius < 1 || radius > 200) {
    showToast('Radius must be between 1 and 200 km', 'warning');
    return;
  }
  const tuning = {
    ensemble_size: parseInt(document.getElementById('sites-ensemble').value) || 50,
    wind_sigma_percent: parseFloat(document.getElementById('sites-wind-sigma').value),
    heatmap_sigma_km: parseFloat(document.getElementById('sites-heat-sigma').value),
    zone_radius_km: parseFloat(document.getElementById('sites-zone-radius').value),
  };
  const btn = document.getElementById('btn-find-sites');
  const status = document.getElementById('sites-status');
  btn.disabled = true; btn.innerHTML = '<span class="spinner"></span> Searching (fetching weather for 12 points + ensemble predictions per top site)...';
  status.innerHTML = '';
  document.getElementById('sites-results-section').style.display = 'none';
  clearSitesMarkers();
  currentSitesData = null;
  try {
    const data = await findBestSites(lat, lon, radius, ascent, burst, descent, tuning);
    if (data.status === 'error') {
      showToast('Error: ' + (data.message || 'Unknown'), 'error');
      status.innerHTML = `<p class="text-muted">Error: ${data.message}</p>`;
      return;
    }
    currentSitesData = data.best_sites;
    showSitesResults(data.best_sites, toggleSiteHeatmap);
    renderResults(data.best_sites, data.candidates_evaluated);
    document.getElementById('sites-results-section').style.display = 'block';
    if (data.best_sites.some(s => s.prediction)) {
      document.getElementById('sites-legend').style.display = 'block';
    }
    showToast(`Found ${data.best_sites.length} best sites from ${data.candidates_evaluated} candidates`, 'success');
  } catch (e) {
    showToast('Server error: ' + e.message, 'error');
    status.innerHTML = `<p class="text-muted">Error: ${e.message}</p>`;
  } finally {
    btn.disabled = false; btn.innerHTML = 'Find Best Launch Sites';
  }
}

function toggleSiteHeatmap(idx) {
  if (!currentSitesData || !currentSitesData[idx]) return;
  showSiteHeatmap(currentSitesData[idx], idx);
}

function renderResults(sites, evaluated) {
  const container = document.getElementById('sites-results');
  const labels = ['Best Choice', 'Second Choice', 'Third Choice'];
  const colors = ['#4caf50', '#ff9800', '#f44336'];
  let html = `<p class="text-muted" style="margin-bottom:8px">Evaluated ${evaluated} candidate points</p>`;
  sites.forEach((site, i) => {
    const hasPred = site.prediction && site.prediction.heatmap && site.prediction.heatmap.length > 0;
    html += `
      <div class="site-card" style="border-left-color:${colors[i]}">
        <div class="rank" style="color:${colors[i]}">#${i + 1} - ${labels[i]}</div>
        <div class="coords">${site.latitude}, ${site.longitude}</div>
        <div class="distance">${site.distance_km} km from center</div>
        <div class="score" style="color:${colors[i]}">Score: ${site.score}</div>
        <div class="reasons">${site.reasons}</div>`;
    if (hasPred) {
      const p = site.prediction;
      const landing = p.ideal ? p.ideal.landing : null;
      if (landing) {
        html += `<div class="reasons" style="margin-top:4px">Landing: ${landing.latitude.toFixed(4)}, ${landing.longitude.toFixed(4)}</div>`;
      }
      html += `<div class="reasons">${p.ensemble_count} ensemble runs</div>`;
      if (p.landing_stats) {
        html += `<div class="reasons">95% containment: ~${p.landing_stats.radius_km_95} km</div>`;
      }
      if (p.landing_probabilities && p.landing_probabilities.zones && p.landing_probabilities.zones.length) {
        const zoneColors = ['#e74c3c', '#e67e22', '#f1c40f', '#27ae60'];
        html += `<div style="margin-top:6px;font-size:11px">`;
        p.landing_probabilities.zones.forEach((z, zi) => {
          html += `<div style="display:flex;justify-content:space-between">
            <span>Zone #${zi + 1}</span>
            <span style="font-weight:700;color:${zoneColors[zi] || '#888'}">${z.probability}%</span></div>`;
        });
        html += `</div>`;
      }
      html += `<button class="btn-sm" onclick="window._toggleHeat(${i})" style="margin-top:6px;background:${colors[i]};color:#fff">Show Heatmap</button>`;
    } else if (site.prediction_error) {
      html += `<div class="reasons" style="color:#e74c3c">Prediction failed: ${site.prediction_error}</div>`;
    }
    html += `</div>`;
  });
  container.innerHTML = html;

  window._toggleHeat = (idx) => {
    toggleSiteHeatmap(idx);
    const btns = container.querySelectorAll('.btn-sm');
    btns.forEach((b, j) => {
      b.textContent = j === idx ? 'Hide Heatmap' : 'Show Heatmap';
    });
    const legend = document.getElementById('sites-legend');
    legend.style.display = 'block';
  };
}
