/* Логика страницы подбора маршрута */

document.addEventListener('DOMContentLoaded', () => {
  const { userId, apiRequest, showAlert, copyToClipboard } = window.TGMiniApp;
  let currentLat = null;
  let currentLon = null;
  const geoLoading = document.getElementById('geo-loading');
  const geoManual = document.getElementById('geo-manual');
  const routeForm = document.getElementById('route-form');
  const resultsDiv = document.getElementById('results');
  const mapDiv = document.getElementById('map');
  const pointList = document.getElementById('point-list');
  const copyBtn = document.getElementById('copy-route');
  let planId = null;
  let generatedPoints = [];
  // Определяем геолокацию
  if (navigator.geolocation) {
    navigator.geolocation.getCurrentPosition(
      pos => {
        currentLat = pos.coords.latitude;
        currentLon = pos.coords.longitude;
        geoLoading.style.display = 'none';
        routeForm.style.display = 'block';
      },
      err => {
        console.warn('Geolocation error', err);
        geoLoading.style.display = 'none';
        geoManual.style.display = 'block';
        routeForm.style.display = 'block';
      },
      { enableHighAccuracy: true, timeout: 5000 }
    );
  } else {
    geoLoading.style.display = 'none';
    geoManual.style.display = 'block';
    routeForm.style.display = 'block';
  }

  routeForm.addEventListener('submit', async e => {
    e.preventDefault();
    // Получаем координаты либо из геолокации, либо из ручного ввода
    if (currentLat === null || currentLon === null) {
      const latVal = parseFloat(document.getElementById('manual-lat').value);
      const lonVal = parseFloat(document.getElementById('manual-lon').value);
      if (isNaN(latVal) || isNaN(lonVal)) {
        showAlert('Введите корректные координаты');
        return;
      }
      currentLat = latVal;
      currentLon = lonVal;
    }
    const timeHours = parseFloat(document.getElementById('time').value);
    const hunger = document.getElementById('hunger').value;
    const budget = parseFloat(document.getElementById('budget').value);
    const transport = document.getElementById('transport').value;
    // Отправляем запрос на сервер
    try {
      const body = {
        user_id: userId,
        lat: currentLat,
        lon: currentLon,
        time_hours: timeHours,
        hunger: hunger,
        budget: budget,
        transport: transport,
      };
      const resp = await apiRequest('/generate_route', { method: 'POST', body });
      planId = resp.plan_id;
      generatedPoints = resp.points;
      // Отрисовываем карту
      resultsDiv.style.display = 'block';
      drawMap(currentLat, currentLon, resp);
      renderPoints(resp.points);
    } catch (err) {
      console.error(err);
      showAlert('Ошибка формирования маршрута');
    }
  });

  function drawMap(lat, lon, resp) {
    // Инициализируем карту
    mapDiv.innerHTML = '';
    const map = L.map(mapDiv).setView([lat, lon], 14);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OSM</a> contributors',
    }).addTo(map);
    // Добавляем маркеры
    L.marker([lat, lon]).addTo(map).bindPopup('Вы здесь');
    resp.points.forEach(p => {
      const marker = L.marker([p.lat, p.lon]).addTo(map);
      const popupContent = `<strong>${p.name}</strong><br/>${p.description.replace(/\n/g, '<br/>')}`;
      marker.bindPopup(popupContent);
    });
    // Добавляем линию маршрута
    if (resp.polyline) {
      const coords = decodePolyline(resp.polyline, 5);
      L.polyline(coords, { color: '#0077ff', weight: 3 }).addTo(map);
    }
  }

  function renderPoints(points) {
    pointList.innerHTML = '';
    points.forEach(p => {
      const div = document.createElement('div');
      div.className = 'point';
      div.innerHTML = `<strong>${p.name}</strong><br/>${p.description}`;
      if (p.url) {
        const a = document.createElement('a');
        a.href = p.url;
        a.target = '_blank';
        a.textContent = 'Подробнее';
        div.appendChild(document.createElement('br'));
        div.appendChild(a);
      }
      pointList.appendChild(div);
    });
  }

  copyBtn.addEventListener('click', async () => {
    if (!generatedPoints.length || !planId) return;
    const text = generatedPoints.map(p => `${p.name} — ${p.description}`).join('\n\n');
    await copyToClipboard(text);
    // Продлеваем план на сервере
    try {
      await apiRequest('/extend_plan', { method: 'POST', body: { plan_id: planId } });
    } catch (err) {
      console.error(err);
    }
  });

  // Расшифровка polyline (классический алгоритм Google)
  function decodePolyline(str, precision) {
    precision = Math.pow(10, -(precision || 5));
    let index = 0,
      lat = 0,
      lon = 0,
      coordinates = [];
    while (index < str.length) {
      let b,
        shift = 0,
        result = 0;
      do {
        b = str.charCodeAt(index++) - 63;
        result |= (b & 0x1f) << shift;
        shift += 5;
      } while (b >= 0x20);
      const deltaLat = (result & 1) ? ~(result >> 1) : (result >> 1);
      lat += deltaLat;
      shift = 0;
      result = 0;
      do {
        b = str.charCodeAt(index++) - 63;
        result |= (b & 0x1f) << shift;
        shift += 5;
      } while (b >= 0x20);
      const deltaLon = (result & 1) ? ~(result >> 1) : (result >> 1);
      lon += deltaLon;
      coordinates.push([lat * precision, lon * precision]);
    }
    return coordinates;
  }
});