let map, clickMarker, sitesMarkers = [], trajectoryLayers = [];
let onSitesClick = null;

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
    if (onSitesClick) onSitesClick(lat, lng);
    setClickMarker(e.latlng.lat, e.latlng.lng);
  });

  return map;
}

export function getMap() {
  return map;
}

export function setSitesClickHandler(handler) {
  onSitesClick = handler;
}

function setClickMarker(lat, lng) {
  if (clickMarker) map.removeLayer(clickMarker);
  clickMarker = L.circleMarker([lat, lng], {
    color: '#4fc3f7', fillColor: '#4fc3f7', fillOpacity: 0.8, radius: 8,
  }).addTo(map);
  clickMarker.bindPopup(`Center: ${lat.toFixed(4)}, ${lng.toFixed(4)}`).openPopup();
}

export function showSitesResults(sites) {
  clearSitesMarkers();
  const colors = ['#4caf50', '#ff9800', '#f44336'];
  sites.forEach((site, i) => {
    const m = L.circleMarker([site.latitude, site.longitude], {
      color: colors[i], fillColor: colors[i], fillOpacity: 0.8, radius: 10 + (3 - i) * 2,
    }).addTo(map);
    m.bindPopup(`
      <b>#${i + 1} Site</b><br/>
      Score: ${site.score}<br/>
      ${site.latitude}, ${site.longitude}<br/>
      ${site.distance_km} km from center<br/>
      ${site.reasons}
    `);
    sitesMarkers.push(m);
  });
  const allPoints = sites.map(s => [s.latitude, s.longitude]);
  const bounds = L.latLngBounds(allPoints);
  map.fitBounds(bounds.pad(0.3));
}

export function clearSitesMarkers() {
  sitesMarkers.forEach(m => map.removeLayer(m));
  sitesMarkers = [];
}

export function drawPrediction(ideal, launchLat, launchLon, heatmapData) {
  clearTrajectory();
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
  trajectoryLayers.forEach(l => map.removeLayer(l));
  trajectoryLayers = [];
}
