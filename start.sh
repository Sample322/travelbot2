#!/bin/bash
# Скрипт запуска сервиса и телеграм‑бота

set -e

# Запускаем сервер FastAPI в фоне
python -m uvicorn project.backend.main:app --host 0.0.0.0 --port 8000 &
FASTAPI_PID=$!

# Запускаем телеграм‑бота в фоне
python project/bot/bot.py &
BOT_PID=$!

# Ждём завершения любого процесса
wait -n

# Если один из процессов завершился, завершаем оба
kill $FASTAPI_PID $BOT_PID 2>/dev/null || true