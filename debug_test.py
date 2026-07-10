import asyncio, re
from services.parsers.base import make_session, safe_fetch


async def main():
    async with make_session() as s:
        c = await safe_fetch(s, "https://t.me/s/bbcuzbek")
        if not c:
            print("Kontent yoq"); return
        print("Uzunlik:", len(c))

        # Har xil patternlarni sinab ko'rish
        p1 = re.findall(r'data-post="([^"]+)"', c)
        p2 = re.findall(r"data-post='([^']+)'", c)
        p3 = re.findall(r'"post_id"\s*:\s*"([^"]+)"', c)
        p4 = re.findall(r't\.me/([a-zA-Z0-9_]+/\d+)', c)
        p5 = re.findall(r'href="https://t\.me/([^"]+/\d+)"', c)
        p6 = re.findall(r'<div[^>]+class="[^"]*tgme_widget_message[^"]*"[^>]*>', c[:500])

        print("p1 (data-post double):", p1[-3:])
        print("p2 (data-post single):", p2[-3:])
        print("p3 (post_id):", p3[-3:])
        print("p4 (t.me/kanal/id):", p4[-5:])
        print("p5 (href t.me/id):", p5[-3:])
        print("p6 (widget div):", p6[:2])

        # HTML fragment ko'rish
        idx = c.find("tgme_widget")
        if idx > 0:
            print("\ntgme_widget fragment:")
            print(c[idx:idx+300])
        else:
            print("\ntgme_widget YOQ")
            # message degan narsa bormi
            idx2 = c.find("message")
            print("'message' pozitsiyasi:", idx2)
            print(c[idx2:idx2+200] if idx2 > 0 else "YOQ")


asyncio.run(main())
