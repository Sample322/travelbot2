"""Вспомогательные функции для работы с внешними сервисами (Overpass, OSRM, Nominatim, Open‑Meteo)."""

import json
from datetime import datetime, date, timedelta
from typing import Dict, List, Tuple, Optional, Any

import aiohttp

# Категории точек интереса в соответствии с предпочтениями
POI_CATEGORIES: Dict[str, List[str]] = {
    "активный": ["leisure=park", "leisure=sports_centre", "leisure=fitness_centre"],
    "прогулочный": ["tourism=attraction", "tourism=viewpoint", "historic=monument", "tourism=museum"],
    "гастрономический": ["amenity=restaurant", "amenity=cafe", "amenity=bar"],
    "концертный": ["amenity=theatre", "amenity=music_venue", "amenity=arts_centre"],
}


async def geocode_location(city: str, country: str) -> Tuple[float, float]:
    """Преобразует название города и страны в координаты (широта, долгота) с помощью Nominatim."""
    query = f"{city}, {country}"
    url = "https://nominatim.openstreetmap.org/search"
    params = {"q": query, "format": "json", "limit": 1}
    async with aiohttp.ClientSession() as session:
        async with session.get(url, params=params, headers={"User-Agent": "telegram-mini-app-guid/1.0"}) as resp:
            data = await resp.json()
            if not data:
                raise ValueError(f"Не удалось найти координаты для {query}")
            return float(data[0]["lat"]), float(data[0]["lon"])


async def search_poi(lat: float, lon: float, preferences: List[str], radius: int = 1500, limit_per_category: int = 5) -> List[Dict[str, Any]]:
    """Ищет точки интереса рядом с координатами.

    :param lat: широта центра поиска
    :param lon: долгота центра поиска
    :param preferences: список предпочтений (ключи POI_CATEGORIES)
    :param radius: радиус поиска в метрах
    :param limit_per_category: максимальное количество точек для каждой категории
    :returns: список точек со структурой {name, lat, lon, tags}
    """
    # Формируем часть запроса Overpass на основе категорий
    queries = []
    for pref in preferences:
        tags = POI_CATEGORIES.get(pref.lower().strip())
        if not tags:
            continue
        for tag in tags:
            key, value = tag.split("=")
            queries.append(f"node[\"{key}\"=\"{value}\"](around:{radius},{lat},{lon});")

    if not queries:
        return []

    overpass_query = f"""
    [out:json][timeout:25];
    (
    {' '.join(queries)}
    );
    out center {limit_per_category};
    """
    url = "http://overpass-api.de/api/interpreter"
    async with aiohttp.ClientSession() as session:
        async with session.post(url, data=overpass_query.encode("utf-8")) as resp:
            data = await resp.json()
            elements = data.get("elements", [])
            points: List[Dict[str, Any]] = []
            # Собираем уникальные точки
            seen = set()
            for elem in elements:
                lat_e = elem.get("lat")
                lon_e = elem.get("lon")
                if lat_e is None or lon_e is None:
                    continue
                name = elem.get("tags", {}).get("name") or elem.get("tags", {}).get("amenity") or "Место"
                key = (lat_e, lon_e)
                if key in seen:
                    continue
                seen.add(key)
                points.append({
                    "name": name,
                    "lat": lat_e,
                    "lon": lon_e,
                    "tags": elem.get("tags", {}),
                })
            return points[: limit_per_category * max(1, len(preferences))]


async def build_route(points: List[Dict[str, Any]]) -> Optional[str]:
    """Строит маршрут между заданными точками с помощью OSRM и возвращает polyline (в формате Polyline5).

    :param points: список словарей с ключами lat, lon
    :returns: строка Polyline или None в случае ошибки
    """
    if not points:
        return None
    coords = ";".join([f"{p['lon']},{p['lat']}" for p in points])
    url = f"https://router.project-osrm.org/route/v1/foot/{coords}"
    params = {"overview": "full", "geometries": "polyline"}
    async with aiohttp.ClientSession() as session:
        async with session.get(url, params=params) as resp:
            if resp.status != 200:
                return None
            data = await resp.json()
            routes = data.get("routes")
            if not routes:
                return None
            return routes[0]["geometry"]


async def get_weather(lat: float, lon: float, start: date, end: date) -> Dict[date, str]:
    """Получает прогноз погоды на несколько дней из Open‑Meteo.

    :param lat: широта
    :param lon: долгота
    :param start: дата начала периода
    :param end: дата конца периода
    :returns: словарь {дата: описание}
    """
    url = "https://api.open-meteo.com/v1/forecast"
    # Запрашиваем прогноз по часам, затем агрегируем
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "temperature_2m,weathercode",
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "timezone": "Europe/Amsterdam",
    }
    async with aiohttp.ClientSession() as session:
        async with session.get(url, params=params) as resp:
            data = await resp.json()
            hourly = data.get("hourly", {})
            temps = hourly.get("temperature_2m", [])
            times = hourly.get("time", [])
            weathercodes = hourly.get("weathercode", [])
            daily_summary: Dict[date, List[float]] = {}
            daily_code: Dict[date, List[int]] = {}
            for t_str, temp, code in zip(times, temps, weathercodes):
                t_dt = datetime.fromisoformat(t_str)
                d = t_dt.date()
                daily_summary.setdefault(d, []).append(temp)
                daily_code.setdefault(d, []).append(code)
            result: Dict[date, str] = {}
            for d, temps_d in daily_summary.items():
                avg_temp = sum(temps_d) / len(temps_d)
                codes = daily_code.get(d, [])
                # Простейший маппинг погоды по коду (условия упрощены)
                description = "ясно"
                if any(c >= 61 for c in codes):
                    description = "дождь"
                elif any(20 <= c < 40 for c in codes):
                    description = "облачно"
                result[d] = f"≈{round(avg_temp,1)}°C, {description}"
            return result