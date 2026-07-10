"""
YouTube parser.
YouTube ning rasmiy RSS tizimi orqali — API kerak emas, bloklanmaydi.
Feed URL: https://www.youtube.com/feeds/videos.xml?channel_id=CHANNEL_ID
         https://www.youtube.com/feeds/videos.xml?user=USERNAME (eski)

Qo'llab-quvvatlanadigan URL formatlar:
  - https://www.youtube.com/channel/UCxxxxx
  - https://www.youtube.com/c/ChannelName
  - https://www.youtube.com/@ChannelHandle
  - https://www.youtube.com/user/Username
  - to'g'ridan-to'g'ri channel ID (UC...)
"""
import re
from typing import Optional

import aiohttp
import feedparser
from bs4 import BeautifulSoup

from services.parsers.base import safe_fetch
from utils.logger import logger

YT_RSS_BY_ID = "https://www.youtube.com/feeds/videos.xml?channel_id={}"
YT_RSS_BY_USER = "https://www.youtube.com/feeds/videos.xml?user={}"


def _extract_channel_id_from_url(url: str) -> tuple[Optional[str], Optional[str]]:
    """
    Returns: (channel_id, username) — biri None bo'lishi mumkin.
    """
    # /channel/UCxxxx
    m = re.search(r'youtube\.com/channel/(UC[\w-]{10,})', url)
    if m:
        return m.group(1), None

    # @handle
    m = re.search(r'youtube\.com/@([\w.-]+)', url)
    if m:
        return None, m.group(1)

    # /c/Name yoki /user/Name
    m = re.search(r'youtube\.com/(?:c|user)/([\w.-]+)', url)
    if m:
        return None, m.group(1)

    # To'g'ridan-to'g'ri UCxxxx
    if re.match(r'^UC[\w-]{10,}$', url.strip()):
        return url.strip(), None

    return None, None


async def _resolve_channel_id(
    session: aiohttp.ClientSession, handle_or_name: str
) -> Optional[str]:
    """
    @handle yoki username dan channel_id ni oladi.
    YouTube sahifasini fetch qilib, meta tagdan channel_id ni ajratib oladi.
    """
    test_urls = [
        f"https://www.youtube.com/@{handle_or_name}",
        f"https://www.youtube.com/c/{handle_or_name}",
        f"https://www.youtube.com/user/{handle_or_name}",
    ]
    for u in test_urls:
        content = await safe_fetch(session, u)
        if not content:
            continue
        # <meta property="og:url" content="https://www.youtube.com/channel/UCxxxx">
        m = re.search(r'"channelId"\s*:\s*"(UC[\w-]{10,})"', content)
        if m:
            return m.group(1)
        m = re.search(r'youtube\.com/channel/(UC[\w-]{10,})', content)
        if m:
            return m.group(1)
    return None


async def get_latest_youtube_video(
    session: aiohttp.ClientSession, url: str
) -> Optional[str]:
    """
    YouTube kanalining oxirgi video ID sini qaytaradi.
    Returns: "VIDEO_ID" (11 belgi) yoki None
    """
    channel_id, handle = _extract_channel_id_from_url(url)

    if not channel_id and handle:
        channel_id = await _resolve_channel_id(session, handle)

    if not channel_id:
        logger.debug(f"YouTube channel_id topilmadi: {url[:60]}")
        return None

    feed_url = YT_RSS_BY_ID.format(channel_id)
    content = await safe_fetch(session, feed_url)
    if not content:
        return None

    try:
        feed = feedparser.parse(content)
        if feed.entries:
            entry = feed.entries[0]
            # yt:videoId yoki link dan video ID
            vid_id = entry.get("yt_videoid") or entry.get("id", "")
            if vid_id.startswith("yt:video:"):
                vid_id = vid_id.replace("yt:video:", "")
            if re.match(r'^[\w-]{11}$', vid_id):
                return vid_id
            # Link dan ID ajratish
            link = entry.get("link", "")
            m = re.search(r'v=([\w-]{11})', link)
            if m:
                return m.group(1)
    except Exception as e:
        logger.debug(f"YouTube RSS parse: {e}")

    return None


async def validate_youtube_source(url: str) -> tuple[bool, str, Optional[str]]:
    """
    YouTube URL ni tekshiradi va canonical URL qaytaradi.
    Returns: (is_valid, message, canonical_url)
    """
    channel_id, handle = _extract_channel_id_from_url(url)

    from services.parsers.base import make_session
    async with make_session() as s:
        if not channel_id and handle:
            channel_id = await _resolve_channel_id(s, handle)

        if not channel_id:
            return False, "❌ YouTube kanal ID topilmadi. Channel URL ni tekshiring.", None

        feed_url = YT_RSS_BY_ID.format(channel_id)
        content = await safe_fetch(s, feed_url)

    if not content:
        return False, "❌ YouTube RSS ga ulanib bo'lmadi.", None

    feed = feedparser.parse(content)
    if not feed.entries:
        return False, "❌ Kanalda hozircha video yo'q yoki kanal topilmadi.", None

    canonical = YT_RSS_BY_ID.format(channel_id)
    channel_title = feed.feed.get("title", channel_id)
    return True, f"✅ YouTube kanal topildi: <b>{channel_title}</b>", canonical
