"""
Instagram va Facebook — hozircha qo'llab-quvvatlanmaydi.
(Instagram login talab qiladi, Facebook anti-scraping kuchli)
Bu fayl arxitektura uchun saqlab qolingan.
"""
from typing import Optional
import aiohttp


async def get_latest_instagram_post(session: aiohttp.ClientSession, url: str) -> Optional[str]:
    return None


async def get_latest_facebook_post(session: aiohttp.ClientSession, url: str) -> Optional[str]:
    return None


async def validate_instagram_source(url: str) -> tuple[bool, str, Optional[str]]:
    return False, "❌ Instagram hozircha qo'llab-quvvatlanmaydi.", None


async def validate_facebook_source(url: str) -> tuple[bool, str, Optional[str]]:
    return False, "❌ Facebook hozircha qo'llab-quvvatlanmaydi.", None
