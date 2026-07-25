import { downloadWeather, listWeather, viewWeather, deleteWeather } from './api.js';
import { showToast } from './main.js';

export function setupWeather() {
  document.getElementById('btn-download-weather').addEventListener('click', onDownload);
  document.getElementById('weather-list').addEventListener('click', onWeatherListClick);
  loadList();
}

async function onDownload() {
  const lat = parseFloat(document.getElementById('weather-lat').value);
  const lon = parseFloat(document.getElementById('weather-lon').value);
  const name = document.getElementById('weather-location-name').value.trim() || `${lat}_${lon}`;
  if (isNaN(lat) || isNaN(lon)) { showToast('Enter valid coordinates', 'error'); return; }
  const btn = document.getElementById('btn-download-weather');
  btn.disabled = true; btn.innerHTML = '<span class="spinner"></span> Downloading...';
  try {
    const data = await downloadWeather(lat, lon, name);
    if (data.status === 'success') {
      showToast(`${data.row_count} rows downloaded!`, 'success');
      loadList();
    } else {
      showToast('Error: ' + (data.message || 'Unknown'), 'error');
    }
  } catch (e) {
    showToast('Connection error: ' + e.message, 'error');
  } finally {
    btn.disabled = false; btn.innerHTML = 'Download Weather';
  }
}

async function loadList() {
  try {
    const data = await listWeather();
    const container = document.getElementById('weather-list');
    const select = document.getElementById('pred-weather-file');
    if (!data.files || data.files.length === 0) {
      container.innerHTML = '<p class="text-muted">No weather data yet.</p>';
      select.innerHTML = '<option value="">-- Download weather data first --</option>';
      return;
    }
    let html = '';
    let selHtml = '<option value="">-- Select weather file --</option>';
    data.files.forEach(f => {
      const dt = new Date(f.modified).toLocaleString();
      const loc = f.location_name || 'Unknown';
      const coord = f.latitude ? `${f.latitude.toFixed(2)}, ${f.longitude.toFixed(2)}` : '';
      html += `
        <div class="weather-item" data-filename="${f.filename}">
          <div class="info">
            <div class="name">${loc}</div>
            <div class="meta">${coord} - ${dt} - ${f.row_count} rows</div>
          </div>
          <div class="actions">
            <button class="btn-sm" data-action="select">Select</button>
            <button class="btn-danger" data-action="delete">X</button>
          </div>
        </div>`;
      selHtml += `<option value="${f.filename}">${loc} (${coord}) - ${dt}</option>`;
    });
    container.innerHTML = html;
    select.innerHTML = selHtml;
  } catch (e) {
    console.error('Failed to load weather list:', e);
  }
}

async function onWeatherListClick(e) {
  const btn = e.target.closest('button');
  if (!btn) return;
  const item = btn.closest('.weather-item');
  if (!item) return;
  const filename = item.dataset.filename;
  if (btn.dataset.action === 'select') {
    await selectWeather(filename);
  } else if (btn.dataset.action === 'delete') {
    await deleteWeatherFile(filename);
  }
}

async function selectWeather(filename) {
  document.getElementById('pred-weather-file').value = filename;
  try {
    const data = await viewWeather(filename);
    if (data.error) { showToast('Error: ' + data.error, 'error'); return; }
    showToast(`"${filename}" selected`, 'success');
    document.querySelector('[data-page="predict"]').click();
    if (data.rows && data.rows.length > 0) {
      const first = data.rows[0];
      if (first.latitude && first.longitude) {
        document.getElementById('pred-lat').value = first.latitude;
        document.getElementById('pred-lon').value = first.longitude;
      }
    }
  } catch (e) {
    showToast('Error: ' + e.message, 'error');
  }
}

async function deleteWeatherFile(filename) {
  if (!confirm(`Delete "${filename}"?`)) return;
  try {
    await deleteWeather(filename);
    showToast('Deleted', 'success');
    loadList();
  } catch (e) {
    showToast('Delete error: ' + e.message, 'error');
  }
}

export function refreshWeatherList() {
  loadList();
}
