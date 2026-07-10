"""
Platform dispatcher — URL bo'yicha to'g'ri parserni chaqiradi.
"""
from typing import Optional
import aiohttp

from database.models import MonitoredSource
from services.parsers.web_parser import get_latest_web_content
from services.parsers.telegram_parser import get_latest_telegram_post
from services.parsers.youtube_parser import get_latest_youtube_video
from services.parsers.social_parser import (
    get_latest_instagram_post, get_latest_facebook_post
)
from utils.logger import logger


async def fetch_latest_content_id(
    session: aiohttp.ClientSession, source: MonitoredSource
) -> Optional[str]:
    """
    Platforma turiga qarab to'g'ri parser funksiyasini chaqiradi.
    Xato bo'lsa None qaytaradi — botni to'xtatmaydi.
    """
    try:
        if source.platform_type == MonitoredSource.PLATFORM_WEB:
            return await get_latest_web_content(session, source.source_url)

        elif source.platform_type == MonitoredSource.PLATFORM_TELEGRAM:
            return await get_latest_telegram_post(session, source.source_url)

        elif source.platform_type == MonitoredSource.PLATFORM_YOUTUBE:
            return await get_latest_youtube_video(session, source.source_url)

        elif source.platform_type == MonitoredSource.PLATFORM_INSTAGRAM:
            return await get_latest_instagram_post(session, source.source_url)

        elif source.platform_type == MonitoredSource.PLATFORM_FACEBOOK:
            return await get_latest_facebook_post(session, source.source_url)

        else:
            logger.warning(f"Noma'lum platform: {source.platform_type}")
            return None

    except Exception as e:
        logger.error(
            f"fetch_latest_content_id xato "
            f"(source_id={source.id}, platform={source.platform_type}): {e}"
        )
        return None
