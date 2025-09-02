"""Модуль для работы с SQLite базой данных."""

import asyncio
import json
import os
import time
import uuid
from typing import Any, Dict, Optional

import aiosqlite

DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(os.path.dirname(__file__), "database.db"))


async def init_db() -> None:
    """Создаёт таблицы, если их ещё нет."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS profiles (
                user_id TEXT PRIMARY KEY,
                vacation_types TEXT,
                cuisines TEXT
            );
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS plans (
                id TEXT PRIMARY KEY,
                user_id TEXT,
                data TEXT,
                expires_at INTEGER
            );
            """
        )
        await db.commit()


async def get_profile(user_id: str) -> Dict[str, Any]:
    """Возвращает профиль пользователя или пустой профиль."""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT vacation_types, cuisines FROM profiles WHERE user_id = ?",
            (user_id,),
        )
        row = await cursor.fetchone()
        if row:
            vacation_types = json.loads(row[0]) if row[0] else []
            cuisines = json.loads(row[1]) if row[1] else []
            return {"user_id": user_id, "vacation_types": vacation_types, "cuisines": cuisines}
        return {"user_id": user_id, "vacation_types": [], "cuisines": []}


async def update_profile(user_id: str, vacation_types: Any, cuisines: Any) -> None:
    """Создаёт или обновляет профиль пользователя."""
    vt_json = json.dumps(vacation_types)
    cu_json = json.dumps(cuisines)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO profiles (user_id, vacation_types, cuisines)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET vacation_types = excluded.vacation_types, cuisines = excluded.cuisines;
            """,
            (user_id, vt_json, cu_json),
        )
        await db.commit()


async def save_plan(user_id: str, data: Dict[str, Any]) -> str:
    """Сохраняет план и возвращает его идентификатор."""
    plan_id = str(uuid.uuid4())
    expires_at = int(time.time()) + 24 * 3600
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO plans (id, user_id, data, expires_at) VALUES (?, ?, ?, ?)",
            (plan_id, user_id, json.dumps(data), expires_at),
        )
        await db.commit()
    return plan_id


async def get_plan(plan_id: str) -> Optional[Dict[str, Any]]:
    """Возвращает сохранённый план по идентификатору."""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT data FROM plans WHERE id = ?", (plan_id,))
        row = await cursor.fetchone()
        if row:
            return json.loads(row[0])
        return None


async def extend_plan(plan_id: str) -> bool:
    """Продлевает срок хранения плана на 24 часа."""
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "UPDATE plans SET expires_at = expires_at + ? WHERE id = ?",
            (24 * 3600, plan_id),
        )
        await db.commit()
        return cursor.rowcount > 0


async def update_plan(plan_id: str, data: Dict[str, Any]) -> None:
    """Обновляет данные плана."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE plans SET data = ? WHERE id = ?",
            (json.dumps(data), plan_id),
        )
        await db.commit()


async def cleanup_plans() -> None:
    """Удаляет устаревшие планы (с истекшим expires_at)."""
    current_ts = int(time.time())
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM plans WHERE expires_at < ?", (current_ts,))
        await db.commit()