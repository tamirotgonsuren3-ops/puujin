import { findBestSites } from './api.js';
import { showToast } from './main.js';
import { setSitesClickHandler, showSitesResults, clearSitesMarkers } from './map.js';

export function setupBestSites() {
  setSitesClickHandler((lat, lng) => {
    document.getElementById('sites-lat').value = lat;
    document.getElementById('sites-lon').value = lng;
    document.getElementById('sites-results-section').style.display = 'none';
    clearSitesMarkers();
  });
  document.getElementById('btn-find-sites').addEventListener('click', onFindSites);
}

async function onFindSites() {
  const lat = parseFloat(document.getElementById('sites-lat').value);
  const lon = parseFloat(document.getElementById('sites-lon').value);
  const radius = parseFloat(document.getElementById('sites-radius').value);
  if (isNaN(lat) || isNaN(lon)) {
    showToast('Click on the map to select a center point!', 'warning');
    return;
  }
  if (isNaN(radius) || radius < 1 || radius > 200) {
    showToast('Radius must be between 1 and 200 km', 'warning');
    return;
  }
  const btn = document.getElementById('btn-find-sites');
  const status = document.getElementById('sites-status');
  btn.disabled = true; btn.innerHTML = '<span class="spinner"></span> Searching...';
  status.innerHTML = '';
  document.getElementById('sites-results-section').style.display = 'none';
  clearSitesMarkers();
  try {
    const data = await findBestSites(lat, lon, radius);
    if (data.status === 'error') {
      showToast('Error: ' + (data.message || 'Unknown'), 'error');
      status.innerHTML = `<p class="text-muted">Error: ${data.message}</p>`;
      return;
    }
    showSitesResults(data.best_sites);
    renderResults(data.best_sites, data.candidates_evaluated);
    document.getElementById('sites-results-section').style.display = 'block';
    showToast(`Found ${data.best_sites.length} best sites from ${data.candidates_evaluated} candidates`, 'success');
  } catch (e) {
    showToast('Server error: ' + e.message, 'error');
    status.innerHTML = `<p class="text-muted">Error: ${e.message}</p>`;
  } finally {
    btn.disabled = false; btn.innerHTML = 'Find Best Launch Sites';
  }
}

function renderResults(sites, evaluated) {
  const container = document.getElementById('sites-results');
  container.innerHTML = `<p class="text-muted" style="margin-bottom:8px">Evaluated ${evaluated} candidate points</p>`;
  const labels = ['Best Choice', 'Second Choice', 'Third Choice'];
  sites.forEach((site, i) => {
    container.innerHTML += `
      <div class="site-card">
        <div class="rank">#${i + 1} - ${labels[i]}</div>
        <div class="coords">${site.latitude}, ${site.longitude}</div>
        <div class="distance">${site.distance_km} km from center</div>
        <div class="score">Score: ${site.score}</div>
        <div class="reasons">${site.reasons}</div>
      </div>`;
  });
}
