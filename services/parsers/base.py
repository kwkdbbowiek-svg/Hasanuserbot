"""
Barcha parserlar uchun umumiy HTTP yordamchi funksiyalar.
User-Agent rotatori va xavfsiz fetch shu yerda.
fake-useragent ishlatilmaydi — offline ishonchli UA ro'yxati yetarli.
"""
import asyncio
import random
from typing import Optional

import aiohttp
from utils.logger import logger

# Ishonchli User-Agent ro'yxati — har doim offline ishlaydi
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:124.0) Gecko/20100101 Firefox/124.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36 Edg/125.0.0.0",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:126.0) Gecko/20100101 Firefox/126.0",
]

TIMEOUT = aiohttp.ClientTimeout(total=15, connect=8)


def _random_headers() -> dict:
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
        "Accept-Encoding": "gzip, deflate, br",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
    }


async def safe_fetch(
    session: aiohttp.ClientSession,
    url: str,
    retries: int = 2,
) -> Optional[str]:
    """
    URL dan HTML/XML kontent oladi.
    Xato bo'lsa logga yozadi, None qaytaradi — botni to'xtatmaydi.
    """
    for attempt in range(retries + 1):
        try:
            async with session.get(
                url,
                timeout=TIMEOUT,
                headers=_random_headers(),
                allow_redirects=True,
                ssl=False,
            ) as resp:
                if resp.status == 200:
                    return await resp.text(errors="replace")
                if resp.status in (403, 429) and attempt < retries:
                    await asyncio.sleep(2 ** attempt)
                    continue
                logger.debug(f"HTTP {resp.status}: {url[:60]}")
                return None
        except asyncio.TimeoutError:
            logger.debug(f"Timeout ({attempt+1}/{retries+1}): {url[:60]}")
            if attempt < retries:
                await asyncio.sleep(1)
        except aiohttp.ClientError as e:
            logger.debug(f"ClientError: {url[:60]} — {e}")
            return None
        except Exception as e:
            logger.warning(f"safe_fetch kutilmagan xato ({url[:60]}): {e}")
            return None
    return None


async def safe_fetch_with_cookies(
    session: aiohttp.ClientSession,
    url: str,
) -> Optional[str]:
    """
    Cookie consent sahifalarini bypass qilish uchun:
    cookie qabul qilingan deb belgilab fetch qiladi.
    """
    headers = _random_headers()
    headers["Cookie"] = (
        "cookieconsent_status=dismiss; "
        "gdpr=1; "
        "cookie_consent=accepted; "
        "age_verified=1"
    )
    try:
        async with session.get(
            url,
            timeout=TIMEOUT,
            headers=headers,
            allow_redirects=True,
            ssl=False,
        ) as resp:
            if resp.status == 200:
                return await resp.text(errors="replace")
    except Exception as e:
        logger.debug(f"safe_fetch_with_cookies xato ({url[:60]}): {e}")
    return None


def make_session() -> aiohttp.ClientSession:
    """Har bir parsing sikli uchun yangi session."""
    connector = aiohttp.TCPConnector(
        limit=100,
        limit_per_host=5,
        ssl=False,
        ttl_dns_cache=300,
    )
    return aiohttp.ClientSession(connector=connector)
