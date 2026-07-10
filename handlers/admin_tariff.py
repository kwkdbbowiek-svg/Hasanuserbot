"""
Admin: Tariflar CRUD — qo'shish, ko'rish, tahrirlash, o'chirish.
"""
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from database.crud import (
    create_tariff, delete_tariff, get_all_tariffs,
    get_tariff_by_id, update_tariff,
)
from database.engine import AsyncSessionFactory
from filters.roles import IsAdmin
from keyboards.admin_kb import (
    admin_back_kb, cancel_kb, tariff_detail_kb,
    tariff_edit_fields_kb, tariffs_admin_kb,
)
from states.forms import TariffCreateForm, TariffEditForm
from utils.logger import logger

router = Router(name="admin_tariff")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


# ─────────────────── TARIFLAR RO'YXATI ───────────────────────

@router.callback_query(F.data == "adm_tariffs")
async def cb_tariffs_list(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    async with AsyncSessionFactory() as session:
        tariffs = await get_all_tariffs(session, active_only=False)

    if not tariffs:
        from aiogram.utils.keyboard import InlineKeyboardBuilder as Bldr
        from aiogram.types import InlineKeyboardButton as IKB
        b = Bldr()
        b.row(IKB(text="➕ Yangi tarif", callback_data="adm_tariff_new"))
        b.row(IKB(text="🔙 Orqaga", callback_data="adm_menu"))
        await call.message.edit_text(
            "📦 Hozirda tariflar yo'q.", reply_markup=b.as_markup()
        )
        await call.answer()
        return

    await call.message.edit_text(
        "📦 <b>Tariflar</b>", parse_mode="HTML",
        reply_markup=tariffs_admin_kb(tariffs),
    )
    await call.answer()


# ─────────────────── TARIF DETALI ────────────────────────────

@router.callback_query(F.data.regexp(r"^adm_tariff_(\d+)$"))
async def cb_tariff_detail(call: CallbackQuery) -> None:
    tariff_id = int(call.data.split("_")[-1])
    async with AsyncSessionFactory() as session:
        t = await get_tariff_by_id(session, tariff_id)

    if not t:
        await call.answer("Tarif topilmadi.", show_alert=True)
        return

    status = "✅ Aktiv" if t.is_active else "❌ Noaktiv"
    text = (
        f"📦 <b>{t.name}</b>\n\n"
        f"💰 Narxi: <b>{t.price:,} so'm</b>\n"
        f"📅 Muddat: <b>{t.duration_days} kun</b>\n"
        f"🔢 Manba limiti: <b>{t.source_limit}</b>\n"
        f"📊 Holati: {status}"
    )
    await call.message.edit_text(
        text, parse_mode="HTML", reply_markup=tariff_detail_kb(tariff_id)
    )
    await call.answer()


# ─────────────────── YANGI TARIF YARATISH ────────────────────

@router.callback_query(F.data == "adm_tariff_new")
async def cb_tariff_new_start(call: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(TariffCreateForm.name)
    await call.message.edit_text(
        "➕ <b>Yangi tarif yaratish</b>\n\n1️⃣ Tarif nomini yuboring:",
        parse_mode="HTML",
        reply_markup=cancel_kb(),
    )
    await call.answer()


@router.message(TariffCreateForm.name)
async def tariff_name_step(message: Message, state: FSMContext) -> None:
    await state.update_data(name=message.text.strip())
    await state.set_state(TariffCreateForm.price)
    await message.answer("2️⃣ Narxini kiriting (so'mda, faqat raqam):\n<i>Misol: 50000</i>",
                         parse_mode="HTML", reply_markup=cancel_kb())


@router.message(TariffCreateForm.price)
async def tariff_price_step(message: Message, state: FSMContext) -> None:
    try:
        price = int(message.text.replace(" ", "").replace(",", ""))
        if price <= 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ Narx musbat butun son bo'lishi kerak.", reply_markup=cancel_kb())
        return
    await state.update_data(price=price)
    await state.set_state(TariffCreateForm.duration_days)
    await message.answer("3️⃣ Muddatini kiriting (kun):\n<i>Misol: 30</i>",
                         parse_mode="HTML", reply_markup=cancel_kb())


@router.message(TariffCreateForm.duration_days)
async def tariff_days_step(message: Message, state: FSMContext) -> None:
    try:
        days = int(message.text.strip())
        if days <= 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ Kun musbat son bo'lishi kerak.", reply_markup=cancel_kb())
        return
    await state.update_data(duration_days=days)
    await state.set_state(TariffCreateForm.source_limit)
    await message.answer("4️⃣ Manba limitini kiriting:\n<i>Misol: 10</i>",
                         parse_mode="HTML", reply_markup=cancel_kb())


@router.message(TariffCreateForm.source_limit)
async def tariff_limit_step(message: Message, state: FSMContext) -> None:
    try:
        limit = int(message.text.strip())
        if limit <= 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ Limit musbat son bo'lishi kerak.", reply_markup=cancel_kb())
        return

    data = await state.get_data()
    await state.update_data(source_limit=limit)
    await state.set_state(TariffCreateForm.confirm)

    text = (
        f"✅ <b>Tarif ma'lumotlari:</b>\n\n"
        f"📝 Nomi: <b>{data['name']}</b>\n"
        f"💰 Narxi: <b>{data['price']:,} so'm</b>\n"
        f"📅 Muddat: <b>{data['duration_days']} kun</b>\n"
        f"🔢 Limit: <b>{limit} manba</b>\n\n"
        f"Saqlash kerakmi?"
    )
    from aiogram.utils.keyboard import InlineKeyboardBuilder
    from aiogram.types import InlineKeyboardButton
    b = InlineKeyboardBuilder()
    b.row(
        InlineKeyboardButton(text="✅ Saqlash", callback_data="tariff_save"),
        InlineKeyboardButton(text="❌ Bekor", callback_data="adm_tariffs"),
    )
    await message.answer(text, parse_mode="HTML", reply_markup=b.as_markup())


@router.callback_query(TariffCreateForm.confirm, F.data == "tariff_save")
async def tariff_save(call: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    async with AsyncSessionFactory() as session:
        t = await create_tariff(
            session,
            name=data["name"],
            price=data["price"],
            duration_days=data["duration_days"],
            source_limit=data["source_limit"],
        )
    await state.clear()
    logger.info(f"Yangi tarif yaratildi: {t.name}")
    await call.message.edit_text(
        f"✅ <b>{t.name}</b> tarifi yaratildi!",
        parse_mode="HTML",
        reply_markup=admin_back_kb(),
    )
    await call.answer("✅ Saqlandi!")


# ─────────────────── TARIF TAHRIRLASH ────────────────────────

@router.callback_query(F.data.regexp(r"^adm_tariff_edit_(\d+)$"))
async def cb_tariff_edit_start(call: CallbackQuery, state: FSMContext) -> None:
    tariff_id = int(call.data.split("_")[-1])
    await state.set_state(TariffEditForm.choose_field)
    await state.update_data(tariff_id=tariff_id)
    await call.message.edit_text(
        "✏️ Qaysi maydonni o'zgartirmoqchisiz?",
        reply_markup=tariff_edit_fields_kb(tariff_id),
    )
    await call.answer()


@router.callback_query(TariffEditForm.choose_field, F.data.regexp(r"^edit_field_(\w+)_(\d+)$"))
async def cb_tariff_edit_field(call: CallbackQuery, state: FSMContext) -> None:
    parts = call.data.split("_")
    field = parts[2]   # name, price, days, limit
    tariff_id = int(parts[3])
    await state.update_data(field=field, tariff_id=tariff_id)
    await state.set_state(TariffEditForm.waiting_value)

    hints = {
        "name": "Yangi nomni yuboring:",
        "price": "Yangi narxni kiriting (so'mda):",
        "days": "Yangi muddatni kiriting (kun):",
        "limit": "Yangi manba limitini kiriting:",
    }
    await call.message.edit_text(hints.get(field, "Yangi qiymat:"), reply_markup=cancel_kb())
    await call.answer()


@router.message(TariffEditForm.waiting_value)
async def tariff_edit_apply(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    field = data["field"]
    tariff_id = data["tariff_id"]
    raw = message.text.strip()

    field_map = {"name": "name", "price": "price", "days": "duration_days", "limit": "source_limit"}
    db_field = field_map.get(field)
    if not db_field:
        await message.answer("❌ Noto'g'ri maydon.")
        await state.clear()
        return

    # Raqamli maydonlarni parse qilish
    if field in ("price", "days", "limit"):
        try:
            value = int(raw.replace(" ", "").replace(",", ""))
            if value <= 0:
                raise ValueError
        except ValueError:
            await message.answer("❌ Musbat son kiriting.", reply_markup=cancel_kb())
            return
    else:
        value = raw

    async with AsyncSessionFactory() as session:
        await update_tariff(session, tariff_id, **{db_field: value})

    await state.clear()
    await message.answer(
        f"✅ Tarif yangilandi!", reply_markup=admin_back_kb()
    )
    logger.info(f"Tarif #{tariff_id} yangilandi: {db_field}={value}")


# ─────────────────── TARIF O'CHIRISH ─────────────────────────

@router.callback_query(F.data.regexp(r"^adm_tariff_del_(\d+)$"))
async def cb_tariff_delete(call: CallbackQuery) -> None:
    tariff_id = int(call.data.split("_")[-1])
    async with AsyncSessionFactory() as session:
        await delete_tariff(session, tariff_id)
    logger.info(f"Tarif #{tariff_id} o'chirildi.")
    await call.answer("🗑 O'chirildi.", show_alert=True)
    async with AsyncSessionFactory() as session:
        tariffs = await get_all_tariffs(session, active_only=False)
    await call.message.edit_text(
        "📦 <b>Tariflar</b>", parse_mode="HTML",
        reply_markup=tariffs_admin_kb(tariffs) if tariffs else admin_back_kb(),
    )
