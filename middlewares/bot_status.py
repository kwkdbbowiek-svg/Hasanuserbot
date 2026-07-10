"""
BotStatusMiddleware:
- Admin uchun har doim ochiq.
- Bot OFF bo'lsa foydalanuvchilarga "texnik ishlar" xabari.
"""
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

from config import settings
from database.crud import get_setting
from database.engine import AsyncSessionFactory
from utils.logger import logger


class BotStatusMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message):
            return await handler(event, data)

        if event.from_user and event.from_user.id == settings.admin_id:
            return await handler(event, data)

        try:
            async with AsyncSessionFactory() as session:
                status = await get_setting(session, "bot_status")
        except Exception as e:
            logger.error(f"BotStatusMiddleware xato: {e}")
            return await handler(event, data)

        if status == "OFF":
            await event.answer(
                "🛠 Hozirda texnik ishlar ketmoqda.\nTez orada qaytamiz! ⏳"
            )
            return

        return await handler(event, data)
