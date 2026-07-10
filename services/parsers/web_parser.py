"""
Web saytlar uchun parser:
  1. Avval to'g'ridan RSS/Atom feed URL ni tekshiradi.
  2. RSS topilmasa HTML dan birinchi maqola URL ni oladi.
  3. Cookie/redirect muammolarini bartaraf etadi.
"""
import re
from typing import Optional
from urllib.parse import urljoin, urlparse

import aiohttp
import feedparser
from bs4 import BeautifulSoup

from services.parsers.base import safe_fetch, safe_fetch_with_cookies
from utils.logger import logger

# Keng qo'llaniladigan RSS URL patternlari (prioritet tartibida)
RSS_PATHS = [
    "/rss", "/rss.xml", "/feed", "/feed/", "/feed.xml",
    "/atom.xml", "/feeds/posts/default", "/?feed=rss2",
    "/rss/all", "/news/rss", "/api/rss",
]

# Maqola linklari uchun CSS selektorlar (prioritet tartibida)
ARTICLE_SELECTORS = [
    "article h2 a[href]",
    "article h3 a[href]",
    ".post-title a[href]",
    ".entry-title a[href]",
    ".news-item__title a[href]",
    ".article-title a[href]",
    "h2.title a[href]",
    "h3.title a[href]",
    ".item-title a[href]",
    "article a[href]",
    ".post a[href]",
    "h2 a[href]",
    "h3 a[href]",
]


def _is_rss(content: str) -> bool:
    s = content.strip()[:800]
    return (
        "<?xml" in s or
        "<rss" in s or
        "<feed" in s.lower() or
        "<atom" in s.lower() or
        "xmlns:atom" in s
    )


def _parse_rss(content: str) -> Optional[str]:
    try:
        feed = feedparser.parse(content)
        if feed.entries:
            e = feed.entries[0]
            link = e.get("link") or e.get("id") or ""
            if link.startswith("http"):
                return link
    except Exception as ex:
        logger.debug(f"RSS parse: {ex}")
    return None


def _extract_rss_link_from_html(content: str, base_url: str) -> Optional[str]:
    """HTML <link rel='alternate'> dan RSS URL topadi."""
    try:
        soup = BeautifulSoup(content, "lxml")
        for link in soup.find_all("link", rel=True):
            rel = link.get("rel", [])
            rel_str = " ".join(rel) if isinstance(rel, list) else rel
            type_str = link.get("type", "")
            if "alternate" in rel_str and ("rss" in type_str or "atom" in type_str):
                href = link.get("href", "")
                if href:
                    return urljoin(base_url, href)
    except Exception:
        pass
    return None


def _parse_html_for_article(content: str, base_url: str) -> Optional[str]:
    """HTML dan birinchi maqola URL ni ajratadi."""
    try:
        soup = BeautifulSoup(content, "lxml")

        # Navigatsiya, footer, reklama bloklarini olib tashlash
        for tag in soup.select("nav, footer, header, .sidebar, #sidebar, .ad, .ads, .banner"):
            tag.decompose()

        base_domain = urlparse(base_url).netloc

        for sel in ARTICLE_SELECTORS:
            links = soup.select(sel)
            for a in links:
                href = a.get("href", "")
                if not href or href.startswith(("#", "javascript:", "mailto:")):
                    continue
                full = urljoin(base_url, href)
                p = urlparse(full)
                if p.scheme not in ("http", "https") or not p.netloc:
                    continue
                # Bir xil domendan bo'lsin (tashqi reklamalarga ketmasin)
                if base_domain and p.netloc != base_domain:
                    continue
                # Juda qisqa bo'lmasin (bosh sahifa linki emas)
                if len(p.path) < 3:
                    continue
                return full

        # Fallback: domendan birinchi link
        for a in soup.find_all("a", href=True):
            full = urljoin(base_url, a["href"])
            p = urlparse(full)
            if (
                p.scheme in ("http", "https") and
                p.netloc == base_domain and
                len(p.path) > 3
            ):
                return full
    except Exception as ex:
        logger.debug(f"HTML parse ({base_url[:40]}): {ex}")
    return None


async def get_latest_web_content(
    session: aiohttp.ClientSession, url: str
) -> Optional[str]:
    """
    URL dan eng oxirgi maqola/post havolasini qaytaradi.
    Ketma-ket urinishlar:
    1. URL to'g'ridan fetch (RSS bo'lsa parse qiladi)
    2. HTML dan <link rel="alternate"> RSS topadi
    3. Keng tarqalgan RSS path larni sinab ko'radi
    4. HTML dan maqola link topadi
    5. Cookie bilan retry (consent redirect uchun)
    """
    # 1. To'g'ridan fetch
    content = await safe_fetch(session, url)

    if content:
        if _is_rss(content):
            return _parse_rss(content)

        # 2. HTML dan RSS topish
        rss_url = _extract_rss_link_from_html(content, url)
        if rss_url:
            rss_content = await safe_fetch(session, rss_url)
            if rss_content:
                result = _parse_rss(rss_content)
                if result:
                    return result

        # Consent redirect emas, to'g'ri sahifami?
        if _is_consent_page(content, url):
            # Cookie bilan qayta urinish
            content = await safe_fetch_with_cookies(session, url)

    if not content:
        return None

    # 3. RSS path discovery
    base = _get_base_url(url)
    for path in RSS_PATHS:
        rss_url = base + path
        rss_content = await safe_fetch(session, rss_url)
        if rss_content and _is_rss(rss_content):
            result = _parse_rss(rss_content)
            if result:
                return result

    # 4. HTML parse
    return _parse_html_for_article(content, url)


def _is_consent_page(content: str, url: str) -> bool:
    """Cookie consent / age gate sahifasimi tekshiradi."""
    lower = content.lower()
    indicators = [
        "consent", "cookie", "gdpr", "age-gate",
        "/page/consent", "accept cookies", "privacy",
    ]
    return any(ind in lower for ind in indicators) and len(content) < 50000


def _get_base_url(url: str) -> str:
    """https://example.com/path -> https://example.com"""
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}"


async def validate_web_url(url: str) -> tuple[bool, str]:
    """URL ni tekshiradi. Returns: (is_valid, message)"""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return False, "❌ URL `http://` yoki `https://` bilan boshlanishi kerak."
    if not parsed.netloc:
        return False, "❌ Noto'g'ri URL format."

    from services.parsers.base import make_session
    async with make_session() as s:
        content = await safe_fetch(s, url)

    if content is None:
        return False, "❌ Saytga ulanib bo'lmadi. Manzilni tekshiring."
    return True, "✅ Sayt muvaffaqiyatli tekshirildi."
