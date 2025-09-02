/* Логика страницы планирования путешествия */

document.addEventListener('DOMContentLoaded', () => {
  const { userId, apiRequest, showAlert, copyToClipboard } = window.TGMiniApp;
  const form = document.getElementById('trip-form');
  const resultsDiv = document.getElementById('trip-results');
  const daysContainer = document.getElementById('days-container');
  const copyBtn = document.getElementById('copy-trip');
  let planId = null;
  let days = [];
  form.addEventListener('submit', async e => {
    e.preventDefault();
    const city = document.getElementById('city').value.trim();
    const country = document.getElementById('country').value.trim();
    const start = document.getElementById('start-date').value;
    const end = document.getElementById('end-date').value;
    const budget = parseFloat(document.getElementById('trip-budget').value);
    // Проверка дат
    if (new Date(start) > new Date(end)) {
      showAlert('Дата окончания должна быть позже даты начала');
      return;
    }
    // Интересы
    const interests = Array.from(document.querySelectorAll('input[name="interest"]:checked')).map(el => el.value);
    const custom = document.getElementById('interest-custom').value.trim();
    if (custom) interests.push(custom);
    try {
      const body = {
        user_id: userId,
        city: city,
        country: country,
        start_date: start,
        end_date: end,
        budget: budget,
        interests: interests,
      };
      const resp = await apiRequest('/generate_trip', { method: 'POST', body });
      planId = resp.plan_id;
      days = resp.days;
      renderDays();
      resultsDiv.style.display = 'block';
    } catch (err) {
      console.error(err);
      showAlert('Ошибка генерации плана');
    }
  });

  function renderDays() {
    daysContainer.innerHTML = '';
    days.forEach((day, index) => {
      const card = document.createElement('div');
      card.className = 'day-card';
      const dateHeading = document.createElement('h3');
      dateHeading.textContent = formatDate(day.date);
      card.appendChild(dateHeading);
      if (day.weather) {
        const weatherEl = document.createElement('p');
        weatherEl.textContent = 'Погода: ' + day.weather;
        card.appendChild(weatherEl);
      }
      if (day.notes) {
        const notesEl = document.createElement('p');
        notesEl.className = 'notes';
        notesEl.textContent = day.notes;
        card.appendChild(notesEl);
      }
      // список точек
      day.points.forEach(p => {
        const div = document.createElement('div');
        div.className = 'point';
        div.innerHTML = `<strong>${p.name}</strong><br/>${p.description}`;
        if (p.price) {
          div.innerHTML += `<br/><em>Цена/средний чек: ${p.price}</em>`;
        }
        card.appendChild(div);
      });
      // кнопка добавить точку
      const addBtn = document.createElement('button');
      addBtn.textContent = 'Добавить точку';
      addBtn.addEventListener('click', () => addPoint(day.date, index));
      card.appendChild(addBtn);
      daysContainer.appendChild(card);
    });
  }

  async function addPoint(dateStr, index) {
    if (!planId) return;
    try {
      const body = { plan_id: planId, date: dateStr, kind: null };
      const resp = await apiRequest('/trip_add_point', { method: 'POST', body });
      days[index] = resp.day;
      renderDays();
    } catch (err) {
      console.error(err);
      showAlert('Не удалось добавить точку');
    }
  }

  copyBtn.addEventListener('click', async () => {
    if (!days.length || !planId) return;
    const textParts = [];
    days.forEach(day => {
      const parts = [`${formatDate(day.date)}:`];
      day.points.forEach(p => {
        parts.push(` • ${p.name} — ${p.description}`);
      });
      if (day.notes) {
        parts.push(`Примечания: ${day.notes}`);
      }
      textParts.push(parts.join('\n'));
    });
    await copyToClipboard(textParts.join('\n\n'));
    try {
      await apiRequest('/extend_plan', { method: 'POST', body: { plan_id: planId } });
    } catch (err) {
      console.error(err);
    }
  });

  function formatDate(d) {
    // d может быть строкой YYYY-MM-DD
    const dateObj = new Date(d);
    const options = { day: 'numeric', month: 'long', year: 'numeric' };
    return dateObj.toLocaleDateString('ru-RU', options);
    }
});