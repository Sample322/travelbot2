"""Интеграция с ИИ‑агентом timeweb.cloud.

В этом модуле определена функция `call_ai`, отправляющая промпт модели GPT‑5 mini.
Модель GPT‑5 mini — облегчённая версия GPT‑5, отличающаяся высокой скоростью и
доступной стоимостью. Она поддерживает контекст до 400 тыс. токенов и выдачу
до 128 тыс. токенов, имеет срез знаний на 31 мая 2024 года и подходит для
конкретных и чётких задач【620976565863313†screenshot】.

Перед использованием необходимо указать переменные окружения:

- `TIMEWEB_AI_ENDPOINT` — URL endpoint API (например `https://api.timeweb.cloud/ai/v1/gpt-5-mini`).
- `TIMEWEB_AI_KEY` — API‑ключ, полученный в панели timeweb.cloud.

Функция `call_ai` построена по аналогии с официальным API OpenAI: в теле
запроса передаются модель, массив сообщений и максимальное количество токенов.
Если сервис timeweb.cloud использует иной формат, скорректируйте код согласно
официальной документации.
"""

import os
from typing import Any, Dict, List

import aiohttp


async def call_ai(prompt: str, max_tokens: int = 1024) -> str:
    """Отправляет запрос ИИ‑агенту и возвращает ответ.

    :param prompt: текст запроса пользователя (на русском).
    :param max_tokens: максимальное количество токенов в ответе.
    :returns: строка с ответом модели.
    :raises RuntimeError: если API не настроен или возникла ошибка запроса.
    """
    endpoint = os.environ.get("TIMEWEB_AI_ENDPOINT")
    api_key = os.environ.get("TIMEWEB_AI_KEY")
    if not endpoint or not api_key:
        raise RuntimeError(
            "TIMEWEB_AI_ENDPOINT и TIMEWEB_AI_KEY должны быть заданы в переменных окружения"
        )

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    # Запрос построен по схеме OpenAI API. Скорректируйте при необходимости.
    payload: Dict[str, Any] = {
        "model": "gpt-5-mini",
        "messages": [
            {"role": "system", "content": "Ты — помощник‑гид. Отвечай кратко, по делу и на русском языке."},
            {"role": "user", "content": prompt},
        ],
        "max_tokens": max_tokens,
    }
    async with aiohttp.ClientSession() as session:
        async with session.post(endpoint, json=payload, headers=headers, timeout=aiohttp.ClientTimeout(total=60)) as resp:
            if resp.status != 200:
                text = await resp.text()
                raise RuntimeError(f"AI request failed: {resp.status} {text}")
            data = await resp.json()
            # Ответ формата, совместимого с OpenAI: choices[0].message.content
            choices = data.get("choices")
            if not choices:
                raise RuntimeError(f"AI response missing choices: {data}")
            return choices[0]["message"]["content"]