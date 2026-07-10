"""
APScheduler — har 60 soniyada ishlaydigan monitoring tizimi.
asyncio.gather orqali barcha manbalar parallel tekshiriladi.
"""
import asyncio
from datetime import datetime, timezone
from typing import Optional

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramBadRequest
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from config import settings
from database.crud import (
    deactivate_all_user_sources,
    deactivate_expired_users,
    get_all_active_sources,
    set_user_inactive,
    update_last_content_id,
)
from database.engine import AsyncSessionFactory
from database.models import MonitoredSource
from services.parsers.base import make_session
from services.parsers.dispatcher import fetch_latest_content_id
from utils.logger import logger


# ══════════════════════ ASOSIY MONITORING ══════════════════════

async def check_all_sources(bot: Bot) -> None:
    """
    1. Muddati tugagan foydalanuvchilarni deaktivatsiya qiladi.
    2. Barcha aktiv manbalarni PARALLEL (asyncio.gather) tekshiradi.
    """
    logger.info("⏰ Monitoring sikli boshlandi...")

    # ─── 1. Muddati tugaganlarni tekshirish ───
    async with AsyncSessionFactory() as session:
        expired_users = await deactivate_expired_users(session)

    for user in expired_users:
        await _notify_expired(bot, user)
        # Manbalarini to'xtatish
        async with AsyncSessionFactory() as session:
            stopped = await deactivate_all_user_sources(session, user.id)
        logger.info(f"Muddati tugadi: user_id={user.id}, {stopped} ta manba to'xtatildi.")

    # ─── 2. Barcha aktiv manbalarni olish ───
    async with AsyncSessionFactory() as session:
        sources = await get_all_active_sources(session)

    if not sources:
        logger.info("Aktiv manba yo'q, skip.")
        return

    logger.info(f"Tekshirilmoqda: {len(sources)} ta manba...")

    # ─── 3. Parallel tekshirish (semaphore bilan cheklash) ───
    semaphore = asyncio.Semaphore(settings.max_concurrent_requests)

    async with make_session() as http_session:
        tasks = [
            _check_single_source(bot, source, http_session, semaphore)
            for source in sources
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)

    # Exception larni log qilish
    for i, r in enumerate(results):
        if isinstance(r, Exception):
            logger.error(f"check task xato (source #{i}): {r}")

    logger.info("✅ Monitoring sikli yakunlandi.")


async def _check_single_source(
    bot: Bot,
    source: MonitoredSource,
    http_session,
    semaphore: asyncio.Semaphore,
) -> None:
    """Bitta manbani tekshiradi. Semaphore bilan parallel requestlarni cheklaydi."""
    async with semaphore:
        try:
            latest_id = await fetch_latest_content_id(http_session, source)
            if not latest_id:
                return

            # Yangi kontent aniqlandi
            if latest_id != source.last_content_id:
                # Birinchi marta qo'shilganda (None) faqat saqlaydi, xabar yubormasdan
                if source.last_content_id is not None:
                    await _send_new_content_notification(bot, source, latest_id)

                async with AsyncSessionFactory() as session:
                    await update_last_content_id(session, source.id, latest_id)

                logger.info(
                    f"Yangi: source_id={source.id} "
                    f"[{source.platform_type}] {latest_id[:60]}"
                )

        except TelegramForbiddenError:
            async with AsyncSessionFactory() as session:
                await set_user_inactive(session, source.user.telegram_id)
            logger.warning(f"Bloklangan: {source.user.telegram_id}")

        except Exception as e:
            logger.error(f"_check_single_source (id={source.id}): {e}")


# ══════════════════════ XABAR YUBORISH ══════════════════════════

_PLATFORM_EMOJIS = {
    "web": "🌐",
    "telegram": "✈️",
    "youtube": "▶️",
    "instagram": "📸",
    "facebook": "👍",
}

_PLATFORM_LABELS = {
    "web": "Web sayt",
    "telegram": "Telegram kanal",
    "youtube": "YouTube",
    "instagram": "Instagram",
    "facebook": "Facebook",
}


async def _send_new_content_notification(
    bot: Bot, source: MonitoredSource, latest_id: str
) -> None:
    emoji = _PLATFORM_EMOJIS.get(source.platform_type, "🔔")
    label = _PLATFORM_LABELS.get(source.platform_type, source.platform_type)
    name = source.source_label or source.source_url[:40]

    # Platform ga qarab havola tuzish
    link = _build_content_link(source, latest_id)

    text = (
        f"{emoji} <b>Yangi {label} yangilanishi!</b>\n\n"
        f"📌 <b>{name}</b>\n"
    )
    if link:
        text += f"🔗 <a href='{link}'>Ko'rish →</a>"
    else:
        text += f"<code>{latest_id[:100]}</code>"

    try:
        await bot.send_message(
            chat_id=source.user.telegram_id,
            text=text,
            parse_mode="HTML",
            disable_web_page_preview=False,
        )
    except TelegramForbiddenError:
        raise
    except TelegramBadRequest as e:
        logger.warning(f"BadRequest xabarda ({source.user.telegram_id}): {e}")
    except Exception as e:
        logger.error(f"Xabar yuborish xato ({source.user.telegram_id}): {e}")


def _build_content_link(source: MonitoredSource, content_id: str) -> Optional[str]:
    """Content ID dan havola tuzadi."""
    p = source.platform_type

    if p == "web":
        return content_id if content_id.startswith("http") else None

    elif p == "telegram":
        # content_id = "kanal_nomi/1234"
        if "/" in content_id:
            return f"https://t.me/{content_id}"
        return None

    elif p == "youtube":
        if "/" in content_id:  # reel/xxx holat yo'q, bu yt uchun
            return None
        return f"https://www.youtube.com/watch?v={content_id}"

    elif p == "instagram":
        if content_id.startswith("reel/"):
            return f"https://www.instagram.com/{content_id}/"
        return f"https://www.instagram.com/p/{content_id}/"

    elif p == "facebook":
        username = source.source_url.rstrip("/").split("/")[-1]
        return f"https://www.facebook.com/{username}/posts/{content_id}"

    return None


async def _notify_expired(bot: Bot, user) -> None:
    try:
        await bot.send_message(
            chat_id=user.telegram_id,
            text=(
                "⏰ <b>Obuna muddatingiz tugadi!</b>\n\n"
                "Barcha kuzatuvlaringiz to'xtatildi.\n"
                "Davom etish uchun /start — yangi paket sotib oling. 👇"
            ),
            parse_mode="HTML",
        )
    except Exception:
        pass


# ══════════════════════ SCHEDULER SETUP ══════════════════════════

def setup_scheduler(bot: Bot) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_job(
        func=check_all_sources,
        trigger=IntervalTrigger(seconds=settings.check_interval_seconds),
        kwargs={"bot": bot},
        id="monitor_all_sources",
        name="Multi-platform monitoring",
        replace_existing=True,
        misfire_grace_time=30,
        coalesce=True,  # Bir nechta o'tkazib yuborilsa faqat bittasini ishga tushiradi
    )
    return scheduler
