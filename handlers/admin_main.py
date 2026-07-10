"""
Admin asosiy panel: statistika, bot on/off, karta sozlamalari.
Faqat IsAdmin filteri bilan ochiladi.
"""
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from config import settings
from database.crud import count_all_active_sources, count_users, get_setting, set_setting
from database.engine import AsyncSessionFactory
from filters.roles import IsAdmin
from keyboards.admin_kb import admin_back_kb, admin_menu_kb
from utils.logger import logger

router = Router(name="admin_main")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


class CardEditForm(StatesGroup):
    waiting_for_card = State()


# ──────────────────────── /admin ─────────────────────────────

@router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext) -> None:
    await state.clear()
    async with AsyncSessionFactory() as session:
        bot_status = await get_setting(session, "bot_status") or "ON"
        card = await get_setting(session, "admin_card") or settings.admin_card

    await message.answer(
        f"🛠 <b>Admin paneli</b>\n💳 Karta: <code>{card}</code>",
        parse_mode="HTML",
        reply_markup=admin_menu_kb(bot_status),
    )


@router.callback_query(F.data == "adm_menu")
async def cb_admin_menu(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    async with AsyncSessionFactory() as session:
        bot_status = await get_setting(session, "bot_status") or "ON"
        card = await get_setting(session, "admin_card") or settings.admin_card

    await call.message.edit_text(
        f"🛠 <b>Admin paneli</b>\n💳 Karta: <code>{card}</code>",
        parse_mode="HTML",
        reply_markup=admin_menu_kb(bot_status),
    )
    await call.answer()


# ──────────────────────── STATISTIKA ─────────────────────────

@router.callback_query(F.data == "adm_stats")
async def cb_admin_stats(call: CallbackQuery) -> None:
    async with AsyncSessionFactory() as session:
        users = await count_users(session)
        sources = await count_all_active_sources(session)
        bot_status = await get_setting(session, "bot_status") or "ON"
        card = await get_setting(session, "admin_card") or settings.admin_card

    st = "🟢 ON" if bot_status == "ON" else "🔴 OFF"
    text = (
        f"📊 <b>Statistika</b>\n\n"
        f"👥 Jami foydalanuvchilar: <b>{users['total']}</b>\n"
        f"💳 Aktiv obunachiler: <b>{users['paid']}</b>\n"
        f"🔗 Kuzatilayotgan manbalar: <b>{sources}</b>\n"
        f"🤖 Bot holati: <b>{st}</b>\n"
        f"💳 To'lov kartasi: <code>{card}</code>"
    )
    await call.message.edit_text(text, parse_mode="HTML", reply_markup=admin_back_kb())
    await call.answer()


# ──────────────────────── BOT ON/OFF ─────────────────────────

@router.callback_query(F.data.in_({"bot_on", "bot_off"}))
async def cb_bot_toggle(call: CallbackQuery) -> None:
    new_status = "ON" if call.data == "bot_on" else "OFF"
    async with AsyncSessionFactory() as session:
        await set_setting(session, "bot_status", new_status)
        card = await get_setting(session, "admin_card") or settings.admin_card

    emoji = "🟢" if new_status == "ON" else "🔴"
    await call.answer(f"{emoji} Bot {new_status}!", show_alert=True)
    await call.message.edit_text(
        f"🛠 <b>Admin paneli</b>\n💳 Karta: <code>{card}</code>\n{emoji} Bot {new_status}",
        parse_mode="HTML",
        reply_markup=admin_menu_kb(new_status),
    )
    logger.info(f"Bot status: {new_status}")


# ──────────────────────── KARTA SOZLASH ──────────────────────

@router.callback_query(F.data == "adm_card")
async def cb_card_edit_start(call: CallbackQuery, state: FSMContext) -> None:
    async with AsyncSessionFactory() as session:
        card = await get_setting(session, "admin_card") or settings.admin_card

    await state.set_state(CardEditForm.waiting_for_card)
    await call.message.edit_text(
        f"💳 <b>To'lov karta raqamini o'zgartirish</b>\n\n"
        f"Hozirgi karta: <code>{card}</code>\n\n"
        f"Yangi karta raqamini yuboring (16 raqam):\n"
        f"<i>Misol: 8600 1234 5678 9012</i>",
        parse_mode="HTML",
        reply_markup=admin_back_kb(),
    )
    await call.answer()


@router.message(CardEditForm.waiting_for_card)
async def process_new_card(message: Message, state: FSMContext) -> None:
    raw = message.text.strip() if message.text else ""
    # Faqat raqam va bo'shliqlarni qoldirish
    digits_only = raw.replace(" ", "").replace("-", "")
    if not digits_only.isdigit() or len(digits_only) < 13 or len(digits_only) > 19:
        await message.answer(
            "❌ Karta raqami 13-19 ta raqamdan iborat bo'lishi kerak.\nQayta kiriting:",
            reply_markup=admin_back_kb(),
        )
        return

    # 4 tadan guruhlash (8600 1234 5678 9012)
    formatted = " ".join(digits_only[i:i+4] for i in range(0, len(digits_only), 4))

    async with AsyncSessionFactory() as session:
        await set_setting(session, "admin_card", formatted)

    await state.clear()
    logger.info(f"Admin karta yangilandi: {formatted}")

    async with AsyncSessionFactory() as session:
        bot_status = await get_setting(session, "bot_status") or "ON"

    await message.answer(
        f"✅ <b>Karta raqami yangilandi!</b>\n\n"
        f"💳 Yangi karta: <code>{formatted}</code>",
        parse_mode="HTML",
        reply_markup=admin_menu_kb(bot_status),
    )
