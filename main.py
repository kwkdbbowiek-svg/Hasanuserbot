"""
main.py — Bot ishga tushirish nuqtasi.
Railway SIGTERM signalini to'g'ri ushlaydi.
Admin va User routerlari to'liq ajratilgan.
"""
import asyncio
import signal
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from config import settings
from database.engine import close_db, init_db
from handlers import admin_broadcast, admin_main, admin_payment, admin_tariff, user
from middlewares.bot_status import BotStatusMiddleware
from services.scheduler import setup_scheduler
from utils.logger import logger


async def on_startup(bot: Bot) -> None:
    logger.info("🚀 Bot ishga tushmoqda...")
    await init_db()
    try:
        await bot.send_message(
            settings.admin_id,
            "🟢 <b>Multi-Platform Bot ishga tushdi!</b>\n/admin — panel",
            parse_mode="HTML",
        )
    except Exception as e:
        logger.warning(f"Startup xabari yuborilmadi: {e}")


async def on_shutdown(bot: Bot) -> None:
    logger.info("🛑 Bot to'xtatilmoqda...")
    try:
        await bot.send_message(
            settings.admin_id,
            "🔴 <b>Bot to'xtatildi.</b>",
            parse_mode="HTML",
        )
    except Exception:
        pass
    await close_db()


async def main() -> None:
    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    # ── Middleware ──────────────────────────────────────────────
    dp.message.middleware(BotStatusMiddleware())

    # ── Router tartibi MUHIM:
    #    Admin routerlari AVVAL — ular IsAdmin filtrli
    #    User router KEYIN — u IsUser filtrli (admin bu yerga kirmaydi)
    dp.include_router(admin_main.router)
    dp.include_router(admin_tariff.router)
    dp.include_router(admin_payment.router)
    dp.include_router(admin_broadcast.router)
    dp.include_router(user.router)

    # ── Lifecycle ────────────────────────────────────────────────
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    # ── Scheduler ────────────────────────────────────────────────
    scheduler = setup_scheduler(bot)
    scheduler.start()
    logger.info(f"⏰ Scheduler: har {settings.check_interval_seconds}s tekshiruv.")

    # ── Polling ──────────────────────────────────────────────────
    try:
        logger.info("📡 Polling boshlandi...")
        await dp.start_polling(
            bot,
            allowed_updates=dp.resolve_used_update_types(),
            drop_pending_updates=True,
        )
    finally:
        scheduler.shutdown(wait=False)
        await bot.session.close()
        logger.info("✅ Bot to'xtatildi.")


def _handle_sigterm(signum, frame) -> None:
    """Railway SIGTERM signalini graceful shutdown bilan ushlaydi."""
    logger.info(f"Signal {signum} qabul qilindi, to'xtatilmoqda...")
    sys.exit(0)


if __name__ == "__main__":
    # Railway va Docker SIGTERM yuboradi — to'g'ri ushlash
    signal.signal(signal.SIGTERM, _handle_sigterm)

    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot to'xtatildi.")
    except Exception as e:
        logger.critical(f"Kritik xato: {e}", exc_info=True)
        sys.exit(1)
