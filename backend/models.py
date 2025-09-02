"""Pydantic модели для API."""

from datetime import date
from pydantic import BaseModel, Field
from typing import List, Optional


class Profile(BaseModel):
    """Предпочтения пользователя."""
    user_id: str = Field(..., description="Уникальный идентификатор пользователя Telegram")
    vacation_types: List[str] = Field(default_factory=list, description="Предпочтительные типы отдыха")
    cuisines: List[str] = Field(default_factory=list, description="Любимые кухни")


class GenerateRouteRequest(BaseModel):
    """Запрос на построение маршрута возле текущей геолокации."""
    user_id: str
    lat: float
    lon: float
    time_hours: float = Field(..., description="Сколько часов пользователь готов выделить на маршрут")
    hunger: str = Field(..., description="Уровень голода: high, medium, low")
    budget: float = Field(..., description="Бюджет в местной валюте")
    transport: str = Field(..., description="Способ передвижения: foot, mixed (пеший+общественный), transit")


class RoutePoint(BaseModel):
    """Точка маршрута."""
    name: str
    lat: float
    lon: float
    description: str
    url: Optional[str] = None


class RouteResponse(BaseModel):
    plan_id: str
    points: List[RoutePoint]
    polyline: Optional[str] = None


class GenerateTripRequest(BaseModel):
    """Запрос на планирование поездки."""
    user_id: str
    city: str
    country: str
    start_date: date
    end_date: date
    budget: float
    interests: List[str] = Field(default_factory=list, description="Интересы: активный, прогулочный, гастрономический, концертный и т.д.")


class TripPoint(BaseModel):
    """Точка интереса в рамках дня."""
    name: str
    lat: float
    lon: float
    description: str
    price: Optional[str] = None
    url: Optional[str] = None


class TripDayPlan(BaseModel):
    date: date
    weather: Optional[str] = None
    notes: Optional[str] = None
    points: List[TripPoint] = Field(default_factory=list)


class TripResponse(BaseModel):
    plan_id: str
    days: List[TripDayPlan]


class ExtendPlanRequest(BaseModel):
    plan_id: str


# ----- Модели для расширения плана -----

class TripAddPointRequest(BaseModel):
    """Запрос на добавление дополнительной точки в план поездки."""
    plan_id: str
    date: date
    # тип точки пока не различается: заведение (еда) или другая точка интереса
    kind: Optional[str] = None