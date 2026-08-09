let map, clickMarker, sitesMarkers = [], trajectoryLayers = [];
let sitesHeatLayers = [];
let activeHeatIdx = -1;
let onSitesClick = null;

const COLORS = ['#4caf50', '#ff9800', '#f44336'];

function sigmaToRadius(sigma) {
  return Math.min(45, Math.max(15, Math.round(sigma * 8)));
}
function sigmaToBlur(radius) {
  return Math.max(8, Math.round(radius * 0.6));
}
function predHeatRadius() {
  const sigma = parseFloat(document.getElementById('pred-heat-sigma').value) || 3.0;
  return sigmaToRadius(sigma);
}
function predHeatBlur() {
  return sigmaToBlur(predHeatRadius());
}
function siteHeatRadius() {
  const sigma = parseFloat(document.getElementById('sites-heat-sigma').value) || 3.0;
  return sigmaToRadius(sigma);
}
function siteHeatBlur() {
  return sigmaToBlur(siteHeatRadius());
}

export function initMap() {
  map = L.map('map', {
    center: [47.92, 106.92],
    zoom: 5,
    zoomControl: true,
  });

  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; OS Contributors',
    maxZoom: 18,
  }).addTo(map);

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
        document.getElementById('weather-lat').value = '47.92';
        document.getElementById('weather-lon').value = '106.92';
      }
    );
  }

  map.on('click', (e) => {
    const lat = e.latlng.lat.toFixed(4);
    const lng = e.latlng.lng.toFixed(4);
    const active = document.querySelector('.nav-btn.active');
    if (active) {
      switch (active.dataset.page) {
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
          clearSitesMarkers();
          if (onSitesClick) onSitesClick(lat, lng);
          break;
      }
    }
    setClickMarker(e.latlng.lat, e.latlng.lng);
  });

  return map;
}

export function getMap() { return map; }
export function setSitesClickHandler(handler) { onSitesClick = handler; }

function setClickMarker(lat, lng) {
  if (clickMarker) map.removeLayer(clickMarker);
  clickMarker = L.circleMarker([lat, lng], {
    color: '#4fc3f7', fillColor: '#4fc3f7', fillOpacity: 0.8, radius: 8,
  }).addTo(map);
  clickMarker.bindPopup(`Center: ${lat.toFixed(4)}, ${lng.toFixed(4)}`).openPopup();
}

function numberedIcon(num, color) {
  return L.divIcon({
    html: `<div style="
      width:32px;height:32px;border-radius:50%;
      background:${color};color:#fff;
      display:flex;align-items:center;justify-content:center;
      font-weight:700;font-size:16px;
      box-shadow:0 2px 6px rgba(0,0,0,0.4);
      border:2px solid #fff;
    ">${num}</div>`,
    className: '',
    iconSize: [32, 32],
    iconAnchor: [16, 16],
    popupAnchor: [0, -18],
  });
}

export function showSitesResults(sites, onMarkerClick) {
  clearSitesMarkers();
  sites.forEach((site, i) => {
    const num = i + 1;
    const color = COLORS[i];
    const m = L.marker([site.latitude, site.longitude], {
      icon: numberedIcon(num, color),
    }).addTo(map);

    const hasPred = site.prediction && site.prediction.heatmap && site.prediction.heatmap.length > 0;

    m.bindPopup(`
      <b>#${num} Launch Site</b><br/>
      Score: ${site.score}<br/>
      Lat: ${site.latitude}, Lon: ${site.longitude}<br/>
      ${site.distance_km} km from center<br/>
      ${site.reasons}<br/>
      ${hasPred
        ? `<button class="btn-toggle-heat" data-idx="${i}" style="
             margin-top:6px;padding:4px 10px;background:#4fc3f7;
             color:#1a1a2e;border:none;border-radius:4px;cursor:pointer;
             font-size:12px;font-weight:600;
           ">Toggle Landing Heatmap</button>`
        : '<span style="color:#999;font-size:11px">No prediction data</span>'}
    `);

    m.on('popupopen', () => {
      const btn = document.querySelector('.btn-toggle-heat');
      if (btn) btn.onclick = () => { if (onMarkerClick) onMarkerClick(i); };
    });

    m.siteIdx = i;
    if (onMarkerClick) {
      m.on('click', () => onMarkerClick(i));
    }
    sitesMarkers.push(m);
  });

  const allPoints = sites.map(s => [s.latitude, s.longitude]);
  if (allPoints.length) {
    map.fitBounds(L.latLngBounds(allPoints).pad(0.3));
  }
}

export function showSiteHeatmap(siteData, idx) {
  if (!siteData.prediction || !siteData.prediction.heatmap || !siteData.prediction.heatmap.length) {
    return;
  }
  if (activeHeatIdx === idx && sitesHeatLayers[idx] && map.hasLayer(sitesHeatLayers[idx])) {
    clearHeatmaps();
    return;
  }
  clearHeatmaps();
  activeHeatIdx = idx;

  const hl = L.heatLayer(siteData.prediction.heatmap, {
    radius: siteHeatRadius(),
    blur: siteHeatBlur(),
    maxZoom: 10,
    max: 1.0,
    gradient: {
      0.0: COLORS[idx] + '00',
      0.3: COLORS[idx] + '66',
      0.6: COLORS[idx] + 'aa',
      1.0: COLORS[idx],
    },
  }).addTo(map);

  if (siteData.prediction.ideal) {
    const ideal = siteData.prediction.ideal;
    if (ideal.ascent && ideal.ascent.length) {
      const coords = ideal.ascent.map(p => [p.latitude, p.longitude]);
      const line = L.polyline(coords, { color: COLORS[idx], weight: 2, opacity: 0.5, dashArray: '4, 4' }).addTo(map);
      trajectoryLayers.push(line);
    }
    if (ideal.descent && ideal.descent.length) {
      const coords = ideal.descent.map(p => [p.latitude, p.longitude]);
      const line = L.polyline(coords, { color: COLORS[idx], weight: 2, opacity: 0.5, dashArray: '2, 6' }).addTo(map);
      trajectoryLayers.push(line);
    }
    if (ideal.landing) {
      const m = L.circleMarker([ideal.landing.latitude, ideal.landing.longitude], {
        color: COLORS[idx], fillColor: COLORS[idx], fillOpacity: 0.9, radius: 6,
      }).addTo(map);
      m.bindPopup(`<b>#${idx + 1} Predicted Landing</b>`);
      trajectoryLayers.push(m);
    }
    if (ideal.burst) {
      const m = L.circleMarker([ideal.burst.latitude, ideal.burst.longitude], {
        color: '#fff', fillColor: COLORS[idx], fillOpacity: 0.7, radius: 5,
      }).addTo(map);
      m.bindPopup(`<b>#${idx + 1} Burst</b><br>${ideal.burst.altitude.toLocaleString()} m`);
      trajectoryLayers.push(m);
    }
  }

  sitesHeatLayers[idx] = hl;
}

export function clearHeatmaps() {
  sitesHeatLayers.forEach(l => { if (l && map.hasLayer(l)) map.removeLayer(l); });
  sitesHeatLayers = [];
  trajectoryLayers.forEach(l => map.removeLayer(l));
  trajectoryLayers = [];
  activeHeatIdx = -1;
}

export function clearSitesMarkers() {
  clearHeatmaps();
  sitesMarkers.forEach(m => map.removeLayer(m));
  sitesMarkers = [];
}

export function drawPrediction(ideal, launchLat, launchLon, heatmapData) {
  clearHeatmaps();
  clearSitesMarkers();

  if (heatmapData && heatmapData.length > 0) {
    const hl = L.heatLayer(heatmapData, {
      radius: predHeatRadius(),
      blur: predHeatBlur(),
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
    trajectoryLayers.push(hl);
  }
  if (launchLat && launchLon) {
    const m = L.circleMarker([launchLat, launchLon], {
      color: '#2196f3', fillColor: '#2196f3', fillOpacity: 0.8, radius: 10,
    }).addTo(map);
    m.bindPopup('<b>Launch Point</b>');
    trajectoryLayers.push(m);
  }
  if (ideal.ascent && ideal.ascent.length > 0) {
    const coords = ideal.ascent.map(p => [p.latitude, p.longitude]);
    const line = L.polyline(coords, { color: '#2196f3', weight: 3, opacity: 0.7 }).addTo(map);
    trajectoryLayers.push(line);
  }
  if (ideal.descent && ideal.descent.length > 0) {
    const coords = ideal.descent.map(p => [p.latitude, p.longitude]);
    const line = L.polyline(coords, { color: '#f44336', weight: 3, opacity: 0.7, dashArray: '8, 6' }).addTo(map);
    trajectoryLayers.push(line);
  }
  if (ideal.burst) {
    const m = L.circleMarker([ideal.burst.latitude, ideal.burst.longitude], {
      color: '#ff9800', fillColor: '#ff9800', fillOpacity: 0.8, radius: 8,
    }).addTo(map);
    m.bindPopup(`<b>Burst Point</b><br>Altitude: ${ideal.burst.altitude.toLocaleString()} m`);
    trajectoryLayers.push(m);
  }
  if (ideal.landing) {
    const m = L.circleMarker([ideal.landing.latitude, ideal.landing.longitude], {
      color: '#f44336', fillColor: '#f44336', fillOpacity: 0.8, radius: 10,
    }).addTo(map);
    m.bindPopup('<b>Landing Point</b>');
    trajectoryLayers.push(m);
  }
  const allPoints = [];
  if (ideal.ascent) ideal.ascent.forEach(p => allPoints.push([p.latitude, p.longitude]));
  if (ideal.descent) ideal.descent.forEach(p => allPoints.push([p.latitude, p.longitude]));
  if (allPoints.length > 0) {
    map.fitBounds(L.latLngBounds(allPoints).pad(0.2));
  }
}

export function clearTrajectory() {
  clearHeatmaps();
  trajectoryLayers.forEach(l => map.removeLayer(l));
  trajectoryLayers = [];
}
