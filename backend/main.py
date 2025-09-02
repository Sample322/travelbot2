"""Основной файл сервера FastAPI для мини‑приложения ИИ‑гид.

Сервер обеспечивает следующие REST‑эндпоинты:

- **/profile** `GET` — возвращает сохранённые предпочтения пользователя.
- **/profile** `POST` — обновляет предпочтения пользователя.
- **/generate_route** `POST` — составляет маршрут вокруг текущей геолокации.
- **/generate_trip** `POST` — планирует поездку в выбранный город.
- **/extend_plan** `POST` — продлевает срок хранения маршрута на 24 ч.
- **/static** — раздаёт файлы фронтенда.

При старте приложения выполняется инициализация базы данных и
запускается фоновая задача для очистки устаревших маршрутов.
"""

import asyncio
import json
import os
from datetime import date, datetime, timedelta
from typing import Dict, List

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import ai
from . import database
from . import utils
from .models import (
    Profile,
    GenerateRouteRequest,
    RoutePoint,
    RouteResponse,
    GenerateTripRequest,
    TripDayPlan,
    TripPoint,
    TripResponse,
    ExtendPlanRequest,
    TripAddPointRequest,
)


# Загрузка .env не используется, так как библиотека python-dotenv может отсутствовать.
# Переменные окружения должны быть определены при запуске контейнера.

app = FastAPI(title="Telegram AI Guide Backend")

# Разрешаем CORS для всех доменов (мини‑приложение загружается в Telegram
# через WebView, поэтому домен может быть разным)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Раздаём статические файлы из папки frontend
frontend_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))
app.mount("/static", StaticFiles(directory=frontend_path), name="static")


@app.on_event("startup")
async def startup_event() -> None:
    # Инициализация БД
    await database.init_db()
    # Запуск фоновой очистки
    asyncio.create_task(cleanup_expired_plans())


async def cleanup_expired_plans() -> None:
    """Запускает очистку устаревших планов каждый час."""
    while True:
        try:
            await database.cleanup_plans()
        except Exception as exc:
            print(f"Cleanup error: {exc}")
        await asyncio.sleep(3600)


@app.get("/profile")
async def get_profile(user_id: str) -> Dict:
    """Возвращает профиль пользователя."""
    profile = await database.get_profile(user_id)
    return profile


@app.post("/profile")
async def post_profile(profile: Profile) -> Dict[str, str]:
    """Обновляет профиль пользователя."""
    await database.update_profile(profile.user_id, profile.vacation_types, profile.cuisines)
    return {"status": "ok"}


def map_preferences_to_categories(vacation_types: List[str], cuisines: List[str], hunger: str) -> List[str]:
    """Преобразует предпочтения и уровень голода в список категорий.

    В рамках примера категории совпадают с ключами POI_CATEGORIES.
    Уровень голода влияет на приоритет гастрономических точек.
    """
    categories = []
    for vt in vacation_types:
        cat = vt.lower().strip()
        categories.append(cat)
    if hunger.lower() in {"high", "сильно", "голоден"}:
        categories.append("гастрономический")
    return list(dict.fromkeys(categories))


@app.post("/generate_route", response_model=RouteResponse)
async def generate_route(req: GenerateRouteRequest) -> RouteResponse:
    """Генерирует маршрут рядом с указанной точкой."""
    profile = await database.get_profile(req.user_id)
    categories = map_preferences_to_categories(profile.get("vacation_types", []), profile.get("cuisines", []), req.hunger)
    pois = await utils.search_poi(req.lat, req.lon, categories)
    # Ограничиваем список по времени: если пользователь имеет мало времени, убираем отдалённые точки
    # В этом примере просто берём первые N точек (N зависит от времени)
    max_points = max(1, int(req.time_hours * 2))  # ~2 точки в час
    selected = pois[:max_points]
    points: List[RoutePoint] = []
    # Генерируем описания через AI
    for poi in selected:
        name = poi.get("name")
        lat = poi.get("lat")
        lon = poi.get("lon")
        tags = poi.get("tags", {})
        description_prompt = (
            f"Кратко опиши (1-2 предложения) место {name} и его интересность для туриста. "
            f"Укажи особенности исходя из тегов: {json.dumps(tags, ensure_ascii=False)}."
        )
        try:
            description = await ai.call_ai(description_prompt, max_tokens=150)
        except Exception:
            description = "Информация недоступна."
        points.append(RoutePoint(name=name, lat=lat, lon=lon, description=description))
    # Добавляем стартовую точку как начало маршрута (текущая геопозиция)
    coords_list = [{"lat": req.lat, "lon": req.lon}] + [p.dict() for p in points]
    polyline = await utils.build_route(coords_list)
    # Сохраняем план
    plan_data = {
        "type": "route",
        "points": [p.dict() for p in points],
        "polyline": polyline,
    }
    plan_id = await database.save_plan(req.user_id, plan_data)
    return RouteResponse(plan_id=plan_id, points=points, polyline=polyline)


@app.post("/generate_trip", response_model=TripResponse)
async def generate_trip(req: GenerateTripRequest) -> TripResponse:
    """Планирует поездку в город и страну на указанный период."""
    # Геокодируем город
    try:
        lat, lon = await utils.geocode_location(req.city, req.country)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    # Получаем прогноз погоды
    weather_map = await utils.get_weather(lat, lon, req.start_date, req.end_date)
    # Получаем советы по особенностям и одежде через AI
    try:
        tips_prompt = (
            f"Перечисли 3-5 особенностей или полезных советов для туриста в городе {req.city}, {req.country}. "
            f"Упоминай местные правила, обычаи и то, что может быть необычным для путешественника."
        )
        tips = await ai.call_ai(tips_prompt, max_tokens=300)
    except Exception:
        tips = ""
    # Ищем интересы по дням
    num_days = (req.end_date - req.start_date).days + 1
    days: List[TripDayPlan] = []
    current_date = req.start_date
    profile = await database.get_profile(req.user_id)
    # Интересы объединяются: предпочтения из профиля + явные интересы
    categories = [p.lower().strip() for p in (profile.get("vacation_types", []) + req.interests)]
    for _ in range(num_days):
        # Поиск точек рядом с центром города
        pois = await utils.search_poi(lat, lon, categories, radius=3000, limit_per_category=3)
        day_points: List[TripPoint] = []
        for poi in pois[:5]:  # по 5 точек на день максимум
            name = poi.get("name")
            plat = poi.get("lat")
            plon = poi.get("lon")
            tags = poi.get("tags", {})
            price = tags.get("fee") or tags.get("price") or None
            # Описание и стоимость
            description_prompt = (
                f"Кратко опиши (1-2 предложения) место {name} в городе {req.city} и его ценность для туриста. "
                f"Если известна средняя цена билета или счёт, упомяни это. Теги: {json.dumps(tags, ensure_ascii=False)}."
            )
            try:
                description = await ai.call_ai(description_prompt, max_tokens=200)
            except Exception:
                description = "Информация недоступна."
            day_points.append(
                TripPoint(
                    name=name,
                    lat=plat,
                    lon=plon,
                    description=description,
                    price=price,
                    url=None,
                )
            )
        weather_descr = weather_map.get(current_date) or ""
        # Рекомендация по одежде на основе температуры
        clothing = ""
        try:
            temp_str = weather_descr.split("°C")[0].replace("≈", "").strip()
            temp = float(temp_str) if temp_str else None
            if temp is not None:
                if temp < 10:
                    clothing = "Возьмите тёплую одежду и верхнюю защиту от ветра. "
                elif temp < 20:
                    clothing = "Лёгкая куртка и удобная обувь подойдут. "
                else:
                    clothing = "Достаточно лёгкой одежды, не забудьте головной убор от солнца. "
        except Exception:
            pass
        notes = (clothing + tips).strip()
        days.append(TripDayPlan(date=current_date, weather=weather_descr, notes=notes, points=day_points))
        current_date += timedelta(days=1)
    plan_data = {
        "type": "trip",
        "city": req.city,
        "country": req.country,
        "lat": lat,
        "lon": lon,
        "categories": categories,
        "days": [day.dict() for day in days],
    }
    plan_id = await database.save_plan(req.user_id, plan_data)
    return TripResponse(plan_id=plan_id, days=days)


@app.post("/extend_plan")
async def extend_plan(req: ExtendPlanRequest) -> Dict[str, str]:
    """Продлевает срок хранения плана."""
    ok = await database.extend_plan(req.plan_id)
    if not ok:
        raise HTTPException(status_code=404, detail="План не найден")
    return {"status": "extended"}


@app.post("/trip_add_point")
async def trip_add_point(req: TripAddPointRequest) -> Dict[str, Any]:
    """Добавляет ещё одну точку интереса в существующий план поездки."""
    plan = await database.get_plan(req.plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="План не найден")
    if plan.get("type") != "trip":
        raise HTTPException(status_code=400, detail="Неверный тип плана")
    # Ищем нужный день
    date_str = req.date.isoformat()
    days = plan.get("days", [])
    day_index = None
    for i, d in enumerate(days):
        if d.get("date") == date_str:
            day_index = i
            break
    if day_index is None:
        raise HTTPException(status_code=404, detail="День не найден в плане")
    day = days[day_index]
    categories = plan.get("categories", [])
    lat = plan.get("lat")
    lon = plan.get("lon")
    # Поиск новых точек
    pois = await utils.search_poi(lat, lon, categories, radius=3000, limit_per_category=3)
    existing_names = {p.get("name") for p in day.get("points", [])}
    new_poi = None
    for poi in pois:
        if poi.get("name") not in existing_names:
            new_poi = poi
            break
    if not new_poi:
        raise HTTPException(status_code=400, detail="Нет новых точек для добавления")
    name = new_poi.get("name")
    tags = new_poi.get("tags", {})
    price = tags.get("fee") or tags.get("price") or None
    description_prompt = (
        f"Кратко опиши (1-2 предложения) место {name} в городе {plan.get('city')} и его ценность для туриста. "
        f"Теги: {json.dumps(tags, ensure_ascii=False)}."
    )
    try:
        description = await ai.call_ai(description_prompt, max_tokens=200)
    except Exception:
        description = "Информация недоступна."
    new_point = {
        "name": name,
        "lat": new_poi.get("lat"),
        "lon": new_poi.get("lon"),
        "description": description,
        "price": price,
        "url": None,
    }
    day["points"].append(new_point)
    # сохраняем изменение
    plan["days"][day_index] = day
    await database.update_plan(req.plan_id, plan)
    return {"status": "added", "day": day}


@app.get("/")
async def root() -> HTMLResponse:
    """Перенаправляет на главную страницу фронтенда."""
    index_file = os.path.join(frontend_path, "index.html")
    return HTMLResponse(open(index_file, "r", encoding="utf-8").read())