"""
Foydalanuvchi handlerlari.
Admin filtri: IsUser — admin bu handlerlarga kira olmaydi.
"""
from datetime import timezone, datetime

from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from config import settings
from database.crud import (
    add_source, count_user_sources, delete_source,
    get_all_tariffs, get_or_create_user, get_user_sources,
    get_tariff_by_id, get_setting,
)
from database.engine import AsyncSessionFactory
from database.models import MonitoredSource
from filters.roles import IsUser
from keyboards.user_kb import (
    back_kb, cancel_kb, confirm_delete_kb, main_menu_kb,
    my_sources_kb, platform_choose_kb, tariff_list_kb,
)
from services.parsers.telegram_parser import validate_telegram_source
from services.parsers.web_parser import validate_web_url
from services.parsers.youtube_parser import validate_youtube_source
from services.parsers.social_parser import (
    validate_instagram_source, validate_facebook_source,
)
from states.forms import AddSourceForm, PaymentForm
from utils.logger import logger

router = Router(name="user")
router.message.filter(IsUser())
router.callback_query.filter(IsUser())

PLATFORM_HINTS = {
    "web": (
        "🌐 <b>Web sayt / RSS</b>\n\n"
        "Sayt yoki RSS feed havolasini yuboring.\n"
        "<i>Misol:\n"
        "https://kun.uz\n"
        "https://daryo.uz\n"
        "https://gazeta.uz/rss</i>"
    ),
    "telegram": (
        "✈️ <b>Telegram kanal</b>\n\n"
        "Kanal usernameni yuboring.\n"
        "<i>Misol:\n"
        "@bbcuzbek\n"
        "t.me/kun_uz\n"
        "dunyonews</i>\n\n"
        "⚠️ Faqat <b>ochiq</b> kanallar kuzatiladi."
    ),
    "youtube": (
        "▶️ <b>YouTube kanal</b>\n\n"
        "Kanal URL ni yuboring.\n"
        "<i>Misol:\n"
        "https://youtube.com/@ChannelName\n"
        "https://youtube.com/channel/UCxxxxxx</i>"
    ),
}


# ─────────────────────────── /start ──────────────────────────

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    async with AsyncSessionFactory() as session:
        user, created = await get_or_create_user(
            session, message.from_user.id, message.from_user.username
        )
        tariffs = await get_all_tariffs(session)

    name = message.from_user.full_name or "Foydalanuvchi"

    # Aktiv paket bor-yo'qligini tekshirish
    if user.has_active_plan:
        days_left = (user.expires_at - datetime.now(timezone.utc)).days
        text = (
            f"👋 Salom, <b>{name}</b>!\n\n"
            f"✅ Sizning faol paketingiz: <b>{user.tariff.name}</b>\n"
            f"📅 {days_left} kun qoldi\n"
            f"🔢 Manba limiti: <b>{user.tariff.source_limit}</b>\n\n"
            f"Asosiy menyu:"
        )
        await message.answer(text, parse_mode="HTML", reply_markup=main_menu_kb())
    else:
        # Paket yo'q — faqat sotib olish
        if not tariffs:
            await message.answer(
                f"👋 Salom, <b>{name}</b>!\n\n"
                f"Hozirda mavjud paketlar yo'q. Tez orada qo'shamiz!",
                parse_mode="HTML",
            )
            return

        text = (
            f"👋 Salom, <b>{name}</b>!\n\n"
            f"🤖 <b>Multi-Platform Monitoring Botiga</b> xush kelibsiz!\n\n"
            f"Bot web saytlar, Telegram kanallar, YouTube, Instagram va "
            f"Facebook dan yangilanishlarni kuzatadi.\n\n"
            f"⚠️ Foydalanish uchun avval paket sotib olishingiz kerak.\n"
            f"Quyidagi paketlardan birini tanlang:"
        )
        from keyboards.user_kb import buy_plan_menu_kb
        await message.answer(text, parse_mode="HTML", reply_markup=buy_plan_menu_kb(tariffs))

    if created:
        logger.info(f"Yangi user: {message.from_user.id} @{message.from_user.username}")


# ─────────────────────── ASOSIY MENYU ────────────────────────

@router.callback_query(F.data == "main_menu")
async def cb_main_menu(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    async with AsyncSessionFactory() as session:
        user, _ = await get_or_create_user(session, call.from_user.id)

    if not user.has_active_plan:
        async with AsyncSessionFactory() as session:
            tariffs = await get_all_tariffs(session)
        from keyboards.user_kb import buy_plan_menu_kb
        await call.message.edit_text(
            "⚠️ Sizda faol paket yo'q. Paket sotib oling:",
            reply_markup=buy_plan_menu_kb(tariffs),
        )
        await call.answer()
        return

    days_left = (user.expires_at - datetime.now(timezone.utc)).days
    await call.message.edit_text(
        f"🏠 <b>Asosiy menyu</b>\n"
        f"📦 {user.tariff.name} | ⏳ {days_left} kun",
        parse_mode="HTML",
        reply_markup=main_menu_kb(),
    )
    await call.answer()


# ─────────────────────── OBUNA HOLATI ────────────────────────

@router.callback_query(F.data == "my_plan")
async def cb_my_plan(call: CallbackQuery) -> None:
    async with AsyncSessionFactory() as session:
        user, _ = await get_or_create_user(session, call.from_user.id)

    if not user.has_active_plan:
        async with AsyncSessionFactory() as session:
            tariffs = await get_all_tariffs(session)
        from keyboards.user_kb import buy_plan_menu_kb
        await call.message.edit_text(
            "❌ Faol paket yo'q. Paket sotib oling:",
            reply_markup=buy_plan_menu_kb(tariffs),
        )
        await call.answer()
        return

    days_left = (user.expires_at - datetime.now(timezone.utc)).days
    async with AsyncSessionFactory() as session:
        src_count = await count_user_sources(session, user.id)

    text = (
        f"💳 <b>Obuna holati</b>\n\n"
        f"📦 Paket: <b>{user.tariff.name}</b>\n"
        f"📅 Tugash: <b>{user.expires_at.strftime('%d.%m.%Y')}</b>\n"
        f"⏳ Qolgan kun: <b>{max(0, days_left)}</b>\n"
        f"🔢 Manba: <b>{src_count}/{user.tariff.source_limit}</b>\n"
    )
    await call.message.edit_text(text, parse_mode="HTML", reply_markup=back_kb())
    await call.answer()


# ─────────────────────── PAKETLAR ────────────────────────────

@router.callback_query(F.data == "show_plans")
async def cb_show_plans(call: CallbackQuery) -> None:
    async with AsyncSessionFactory() as session:
        tariffs = await get_all_tariffs(session)
    if not tariffs:
        await call.answer("Hozirda paketlar mavjud emas.", show_alert=True)
        return
    text = "📦 <b>Mavjud paketlar:</b>"
    await call.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=tariff_list_kb(tariffs),
    )
    await call.answer()


@router.callback_query(F.data.startswith("buy_"))
async def cb_buy_tariff_start(call: CallbackQuery, state: FSMContext) -> None:
    """Paket sotib olish boshlash — PaymentForm ga o'tkazadi."""
    tariff_id = int(call.data.split("_", 1)[1])
    async with AsyncSessionFactory() as session:
        tariff = await get_tariff_by_id(session, tariff_id)
        card = await get_setting(session, "admin_card") or settings.admin_card

    if not tariff:
        await call.answer("Paket topilmadi.", show_alert=True)
        return

    await state.set_state(PaymentForm.waiting_for_receipt)
    await state.update_data(tariff_id=tariff_id)

    await call.message.edit_text(
        f"💳 <b>{tariff.name}</b> paketi uchun to'lov\n\n"
        f"💰 To'lov miqdori: <b>{tariff.price:,} so'm</b>\n\n"
        f"Quyidagi karta raqamiga to'lovni amalga oshiring:\n"
        f"<code>{card}</code>\n\n"
        f"To'lovdan so'ng <b>to'lov chekini</b> (rasm yoki matn) yuboring:",
        parse_mode="HTML",
        reply_markup=cancel_kb(),
    )
    await call.answer()


@router.message(PaymentForm.waiting_for_receipt)
async def process_receipt(message: Message, state: FSMContext) -> None:
    from aiogram import Bot
    from database.crud import create_payment
    from keyboards.admin_kb import payment_review_kb as adm_pay_kb

    data = await state.get_data()
    tariff_id = data.get("tariff_id")

    file_id = None
    receipt_text = None

    if message.photo:
        file_id = message.photo[-1].file_id
        receipt_text = message.caption
    elif message.document:
        file_id = message.document.file_id
        receipt_text = message.caption
    elif message.text:
        receipt_text = message.text
    else:
        await message.answer("❌ Rasm, fayl yoki matn yuboring.", reply_markup=cancel_kb())
        return

    async with AsyncSessionFactory() as session:
        user, _ = await get_or_create_user(session, message.from_user.id)
        payment = await create_payment(
            session, user.id, tariff_id, file_id, receipt_text
        )
        async with AsyncSessionFactory() as s2:
            from database.crud import get_tariff_by_id
            tariff = await get_tariff_by_id(s2, tariff_id)

    await message.answer(
        "✅ <b>Chekingiz qabul qilindi!</b>\n\nAdmin ko'rib chiqib, paketni faollashtiradi.",
        parse_mode="HTML",
        reply_markup=back_kb(),
    )

    # Adminga yuborish
    uname = message.from_user.username or "yo'q"
    caption = (
        f"💰 <b>Yangi to'lov #{payment.id}</b>\n\n"
        f"👤 @{uname} | <code>{message.from_user.id}</code>\n"
        f"📦 Paket: <b>{tariff.name}</b> ({tariff.price:,} so'm)\n"
    )
    if receipt_text:
        caption += f"📝 {receipt_text[:200]}"

    bot: Bot = message.bot
    try:
        if file_id and message.photo:
            await bot.send_photo(settings.admin_id, file_id, caption=caption,
                                 parse_mode="HTML", reply_markup=adm_pay_kb(payment.id))
        elif file_id and message.document:
            await bot.send_document(settings.admin_id, file_id, caption=caption,
                                    parse_mode="HTML", reply_markup=adm_pay_kb(payment.id))
        else:
            await bot.send_message(settings.admin_id, caption, parse_mode="HTML",
                                   reply_markup=adm_pay_kb(payment.id))
    except Exception as e:
        logger.error(f"Adminga to'lov yuborish: {e}")

    await state.clear()


# ─────────────────────── MANBA QO'SHISH ──────────────────────

@router.callback_query(F.data == "add_source")
async def cb_add_source_start(call: CallbackQuery, state: FSMContext) -> None:
    async with AsyncSessionFactory() as session:
        user, _ = await get_or_create_user(session, call.from_user.id)

    if not user.has_active_plan:
        await call.answer("⚠️ Avval paket sotib oling!", show_alert=True)
        return

    async with AsyncSessionFactory() as session:
        user2, _ = await get_or_create_user(session, call.from_user.id)
        src_count = await count_user_sources(session, user2.id)

    if src_count >= user2.tariff.source_limit:
        await call.message.edit_text(
            f"⛔ <b>Manba limitiga yetdingiz!</b>\n\n"
            f"Sizning paketingizda maksimum <b>{user2.tariff.source_limit}</b> ta manba.\n"
            f"Ko'proq manba qo'shish uchun yuqori paket sotib oling.",
            parse_mode="HTML",
            reply_markup=back_kb(),
        )
        await call.answer()
        return

    await call.message.edit_text(
        f"➕ <b>Manba qo'shish</b>\n\n"
        f"Qaysi platformadan kuzatmoqchisiz?\n"
        f"({src_count}/{user2.tariff.source_limit} manba ishlatilgan)",
        parse_mode="HTML",
        reply_markup=platform_choose_kb(),
    )
    await state.set_state(AddSourceForm.choose_platform)
    await call.answer()


@router.callback_query(AddSourceForm.choose_platform, F.data.startswith("platform_"))
async def cb_choose_platform(call: CallbackQuery, state: FSMContext) -> None:
    platform = call.data.replace("platform_", "")
    if platform not in MonitoredSource.PLATFORMS:
        await call.answer("Noto'g'ri platforma.", show_alert=True)
        return

    await state.update_data(platform=platform)
    await state.set_state(AddSourceForm.waiting_for_url)

    await call.message.edit_text(
        PLATFORM_HINTS.get(platform, "URL yuboring:"),
        parse_mode="HTML",
        reply_markup=cancel_kb(),
    )
    await call.answer()


@router.message(AddSourceForm.waiting_for_url)
async def process_source_url(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    platform = data.get("platform", "web")
    url = (message.text or "").strip()

    if not url:
        await message.answer("❌ URL yuboring.", reply_markup=cancel_kb())
        return

    # URL ni normalize
    if platform == "web" and not url.startswith(("http://", "https://")):
        url = "https://" + url

    wait = await message.answer("🔍 Tekshirilmoqda...")

    # Platform ga qarab validatsiya
    validators = {
        "web": validate_web_url,
        "telegram": validate_telegram_source,
        "youtube": validate_youtube_source,
        "instagram": validate_instagram_source,
        "facebook": validate_facebook_source,
    }

    canonical_url = url
    is_valid = False
    msg = ""

    try:
        validator = validators[platform]
        result = await validator(url)
        if len(result) == 3:
            is_valid, msg, canon = result
            if canon:
                canonical_url = canon
        else:
            is_valid, msg = result
    except Exception as e:
        logger.error(f"Validatsiya xato: {e}")
        is_valid = False
        msg = "❌ Tekshirishda xato yuz berdi."

    if not is_valid:
        await wait.edit_text(f"{msg}\n\nBoshqa URL yuboring yoki bekor qiling.",
                             reply_markup=cancel_kb())
        return

    # Takror qo'shilmasin
    async with AsyncSessionFactory() as session:
        user, _ = await get_or_create_user(session, message.from_user.id)
        existing = await get_user_sources(session, user.id)
        for s in existing:
            if s.source_url.rstrip("/") == canonical_url.rstrip("/"):
                await wait.edit_text("⚠️ Bu manba allaqachon qo'shilgan!",
                                     reply_markup=back_kb())
                await state.clear()
                return

    # Label tuzish
    label_map = {
        "telegram": url.replace("https://t.me/s/", "@").replace("https://t.me/", "@"),
        "youtube": url[:40],
        "instagram": url.replace("https://www.instagram.com/", "@").rstrip("/"),
        "facebook": canonical_url.replace("https://www.facebook.com/", "fb/"),
        "web": canonical_url[:40],
    }
    label = label_map.get(platform, canonical_url[:40])

    async with AsyncSessionFactory() as session:
        user2, _ = await get_or_create_user(session, message.from_user.id)
        await add_source(session, user2.id, platform, canonical_url, label)

    await wait.edit_text(
        f"✅ <b>Manba qo'shildi!</b>\n\n{msg}\n\n"
        f"Bot har <b>1 daqiqada</b> bu manbani tekshiradi.",
        parse_mode="HTML",
        reply_markup=back_kb(),
    )
    logger.info(f"Manba qo'shildi: user={message.from_user.id}, {platform}:{canonical_url[:60]}")
    await state.clear()


# ─────────────────────── MANBALARIM ──────────────────────────

@router.callback_query(F.data == "my_sources")
async def cb_my_sources(call: CallbackQuery) -> None:
    async with AsyncSessionFactory() as session:
        user, _ = await get_or_create_user(session, call.from_user.id)
        sources = await get_user_sources(session, user.id)

    if not sources:
        await call.message.edit_text(
            "📋 Hali manba qo'shilmagan.\n➕ tugmasi bilan qo'shing.",
            reply_markup=back_kb(),
        )
        await call.answer()
        return

    limit_text = f"{len(sources)}/{user.tariff.source_limit}" if user.tariff else str(len(sources))
    await call.message.edit_text(
        f"📋 <b>Manbalarim</b> ({limit_text})\n🗑 — o'chirish",
        parse_mode="HTML",
        reply_markup=my_sources_kb(sources),
    )
    await call.answer()


@router.callback_query(F.data.startswith("del_src_"))
async def cb_delete_source_confirm(call: CallbackQuery) -> None:
    src_id = int(call.data.split("_")[-1])
    await call.message.edit_text(
        "⚠️ Bu manbani o'chirishni tasdiqlaysizmi?",
        reply_markup=confirm_delete_kb(src_id),
    )
    await call.answer()


@router.callback_query(F.data.startswith("confirm_del_"))
async def cb_delete_source(call: CallbackQuery) -> None:
    src_id = int(call.data.split("_")[-1])
    async with AsyncSessionFactory() as session:
        user, _ = await get_or_create_user(session, call.from_user.id)
        deleted = await delete_source(session, src_id, user.id)

    if deleted:
        await call.answer("✅ O'chirildi.", show_alert=True)
    else:
        await call.answer("❌ Topilmadi.", show_alert=True)

    # Yangilangan ro'yxat
    async with AsyncSessionFactory() as session:
        user2, _ = await get_or_create_user(session, call.from_user.id)
        sources = await get_user_sources(session, user2.id)

    if not sources:
        await call.message.edit_text("📋 Manba ro'yxati bo'sh.", reply_markup=back_kb())
    else:
        await call.message.edit_text(
            f"📋 <b>Manbalarim</b> ({len(sources)} ta)",
            parse_mode="HTML",
            reply_markup=my_sources_kb(sources),
        )


# ─────────────────── PaymentForm tariff tanlash ──────────────

@router.callback_query(F.data.startswith("choose_tariff_"))
async def cb_choose_tariff(call: CallbackQuery, state: FSMContext) -> None:
    tariff_id = int(call.data.split("_")[-1])
    async with AsyncSessionFactory() as session:
        tariff = await get_tariff_by_id(session, tariff_id)
        card = await get_setting(session, "admin_card") or settings.admin_card

    if not tariff:
        await call.answer("Paket topilmadi.", show_alert=True)
        return
    await state.set_state(PaymentForm.waiting_for_receipt)
    await state.update_data(tariff_id=tariff_id)
    await call.message.edit_text(
        f"💳 <b>{tariff.name}</b> uchun to'lov\n\n"
        f"💰 <b>{tariff.price:,} so'm</b>\n"
        f"📦 {tariff.duration_days} kun | {tariff.source_limit} ta manba\n\n"
        f"To'lov kartasi: <code>{card}</code>\n\n"
        f"To'lov chekini (rasm yoki matn) yuboring:",
        parse_mode="HTML",
        reply_markup=cancel_kb(),
    )
    await call.answer()
