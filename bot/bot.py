"""Телеграм‑бот для запуска мини‑приложения ИИ‑гид.

Бот реагирует на команду `/start` и отправляет пользователю клавиатуру с
кнопкой для открытия WebApp. URL WebApp берётся из переменной
окружения `WEBAPP_URL`. Убедитесь, что этот URL указывает на ваш сервер с
развёрнутым фронтендом (например, `https://your-domain.com`).
"""

import os
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
from telegram.ext import Application, CommandHandler, ContextTypes


WEBAPP_URL = os.environ.get("WEBAPP_URL", "http://localhost:8000")


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Отправляет приветствие и кнопку для открытия мини‑приложения."""
    keyboard = [
        [InlineKeyboardButton("Открыть ИИ‑гид", web_app=WebAppInfo(url=f"{WEBAPP_URL}/index.html"))]
    ]
    await update.message.reply_text(
        text=(
            "Привет! Это ИИ‑гид по путешествиям. Нажми кнопку ниже, чтобы открыть мини‑приложение и настроить предпочтения."
        ),
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


def build_bot() -> Application:
    """Создаёт экземпляр бота."""
    token = os.environ.get("BOT_TOKEN")
    if not token:
        raise RuntimeError("Переменная окружения BOT_TOKEN не задана")
    application = Application.builder().token(token).build()
    application.add_handler(CommandHandler("start", start_command))
    return application


def main() -> None:
    """Запускает бота в режиме polling."""
    application = build_bot()
    application.run_polling()


if __name__ == "__main__":
    main()