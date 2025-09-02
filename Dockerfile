FROM python:3.11-slim

# Устанавливаем рабочую директорию внутри контейнера
WORKDIR /app

# Копируем код приложения
COPY project/backend/ ./project/backend/
COPY project/frontend/ ./project/frontend/
COPY project/bot/ ./project/bot/
COPY project/start.sh ./start.sh
COPY project/backend/requirements.txt ./requirements.txt

# Устанавливаем зависимости
RUN pip install --no-cache-dir -r requirements.txt

# Делаем скрипт запуска исполняемым
RUN chmod +x /app/start.sh

# Открываем порт для сервера (FastAPI по умолчанию на 8000)
EXPOSE 8000

# Точка входа
CMD ["/app/start.sh"]