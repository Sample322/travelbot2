// Общий модуль для мини‑приложения

(() => {
  const tg = window.Telegram && window.Telegram.WebApp ? window.Telegram.WebApp : {};
  if (tg.ready) {
    tg.ready();
  }

  // Получаем идентификатор пользователя из initDataUnsafe
  const userId = tg.initDataUnsafe && tg.initDataUnsafe.user ? String(tg.initDataUnsafe.user.id) : '';

  // Базовый URL — текущий хост; так как API и фронт находятся на одном домене, используем относительный путь
  const apiBase = '';

  async function apiRequest(path, options = {}) {
    const { method = 'GET', body } = options;
    const fetchOptions = {
      method,
      headers: { 'Content-Type': 'application/json' },
    };
    if (body) {
      fetchOptions.body = JSON.stringify(body);
    }
    const response = await fetch(`${apiBase}${path}`, fetchOptions);
    if (!response.ok) {
      const text = await response.text();
      throw new Error(text);
    }
    return await response.json();
  }

  function showAlert(message) {
    if (tg.showAlert) {
      tg.showAlert(message);
    } else {
      alert(message);
    }
  }

  async function copyToClipboard(text) {
    try {
      await navigator.clipboard.writeText(text);
      showAlert('Скопировано в буфер обмена');
    } catch (err) {
      console.error(err);
      showAlert('Не удалось скопировать');
    }
  }

  // Экспортируем функции в глобальный scope, чтобы их могли вызывать страницы
  window.TGMiniApp = {
    tg,
    userId,
    apiRequest,
    showAlert,
    copyToClipboard,
  };
})();