"""
Telegram ochiq kanal parseri.
t.me/s/kanal_nomi veb-sahifasidan regex orqali oxirgi post ID sini oladi.
"""
import re
from typing import Optional
from urllib.parse import urlparse

import aiohttp

from services.parsers.base import safe_fetch
from utils.logger import logger

TG_PREVIEW_BASE = "https://t.me/s/"


def extract_channel_username(url: str) -> Optional[str]:
    """
    Quyidagi formatlardan kanal username sini ajratib oladi:
      - https://t.me/kanal_nomi
      - https://t.me/s/kanal_nomi
      - @kanal_nomi
      - kanal_nomi
    """
    url = url.strip()
    if url.startswith("@"):
        return url[1:].lower()

    parsed = urlparse(url)
    if parsed.netloc in ("t.me", "www.t.me", "telegram.me", "telegram.org"):
        path = parsed.path.strip("/")
        if path.startswith("s/"):
            return path[2:].split("/")[0].lower()
        part = path.split("/")[0]
        return part.lower() if part else None

    # To'g'ridan-to'g'ri username
    if re.match(r'^[a-zA-Z][a-zA-Z0-9_]{3,}$', url):
        return url.lower()

    return None


async def get_latest_telegram_post(
    session: aiohttp.ClientSession, url: str
) -> Optional[str]:
    """
    Telegram kanal preview sahifasidan oxirgi post ID ni qaytaradi.
    Returns: "kanal/post_id" yoki None
    """
    username = extract_channel_username(url)
    if not username:
        logger.debug(f"Telegram username ajratib bo'lmadi: {url}")
        return None

    preview_url = TG_PREVIEW_BASE + username
    content = await safe_fetch(session, preview_url)
    if not content:
        return None

    try:
        # Pattern 1: data-post="kanal/123"  ← asosiy va ishonchli
        matches = re.findall(r'data-post="([^"]+)"', content)
        if matches:
            return matches[-1]  # oxirgisi = eng yangi post

        # Pattern 2: href="https://t.me/kanal/123"
        links = re.findall(r'href="https://t\.me/([a-zA-Z0-9_]+/\d+)"', content)
        if links:
            return links[-1]

        # Pattern 3: /s/kanal?before=123
        m = re.search(r'/s/' + re.escape(username) + r'\?before=(\d+)', content)
        if m:
            # before qiymati oxirgi ko'rsatilgan postdan keyingisi, shuning uchun +1
            post_num = int(m.group(1))
            return f"{username}/{post_num}"

    except Exception as e:
        logger.debug(f"Telegram parse xato ({username}): {e}")

    return None


async def validate_telegram_source(url: str) -> tuple[bool, str, Optional[str]]:
    """
    Telegram kanal URL ni tekshiradi.
    Returns: (is_valid, message, canonical_url)
    """
    username = extract_channel_username(url)
    if not username:
        return (
            False,
            "❌ Telegram kanal username aniqlanmadi.\n"
            "Format: @kanal_nomi yoki t.me/kanal_nomi",
            None,
        )

    preview_url = TG_PREVIEW_BASE + username
    from services.parsers.base import make_session

    async with make_session() as s:
        content = await safe_fetch(s, preview_url)

    if not content:
        return False, f"❌ @{username} — ulanib bo'lmadi.", None

    # Ochiq kanal belgisi: data-post yoki tgme_widget_message mavjud
    has_posts = bool(
        re.search(r'data-post="[^"]+"', content) or
        re.search(r'href="https://t\.me/[a-zA-Z0-9_]+/\d+"', content)
    )

    if not has_posts:
        # Kanal mavjud lekin postlar yo'qmi yoki yopiqmi?
        if "tgme_page_title" in content or username.lower() in content.lower():
            return (
                False,
                f"❌ @{username} — kanal yopiq (private) yoki hali post yo'q.",
                None,
            )
        return False, f"❌ @{username} — kanal topilmadi.", None

    return True, f"✅ Kanal topildi: @{username}", preview_url
