"""
Role-based filtlar.
IsAdmin  — faqat ADMIN_ID ga ruxsat beradi.
IsUser   — admin bo'lmagan foydalanuvchilarga ruxsat beradi.
"""
from aiogram.filters import BaseFilter
from aiogram.types import Message, CallbackQuery

from config import settings


class IsAdmin(BaseFilter):
    """Faqat admin uchun."""
    async def __call__(self, event) -> bool:
        if isinstance(event, (Message, CallbackQuery)):
            return event.from_user.id == settings.admin_id
        return False


class IsUser(BaseFilter):
    """Admin bo'lmagan hamma uchun."""
    async def __call__(self, event) -> bool:
        if isinstance(event, (Message, CallbackQuery)):
            return event.from_user.id != settings.admin_id
        return False
