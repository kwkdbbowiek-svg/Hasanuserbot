from typing import List
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from database.models import Tariff


def admin_menu_kb(bot_status: str = "ON") -> InlineKeyboardMarkup:
    status_text = "🔴 Botni o'chirish" if bot_status == "ON" else "🟢 Botni yoqish"
    status_cb = "bot_off" if bot_status == "ON" else "bot_on"

    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📊 Statistika", callback_data="adm_stats"))
    builder.row(InlineKeyboardButton(text="📦 Tariflar", callback_data="adm_tariffs"))
    builder.row(InlineKeyboardButton(text="💰 To'lovlar", callback_data="adm_payments"))
    builder.row(InlineKeyboardButton(text="📢 Reklama", callback_data="adm_broadcast"))
    builder.row(InlineKeyboardButton(text="💳 Karta sozlash", callback_data="adm_card"))
    builder.row(InlineKeyboardButton(text=status_text, callback_data=status_cb))
    return builder.as_markup()


def tariffs_admin_kb(tariffs: List[Tariff]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for t in tariffs:
        builder.row(
            InlineKeyboardButton(
                text=f"📦 {t.name} ({t.price:,} so'm)",
                callback_data=f"adm_tariff_{t.id}",
            )
        )
    builder.row(InlineKeyboardButton(text="➕ Yangi tarif", callback_data="adm_tariff_new"))
    builder.row(InlineKeyboardButton(text="🔙 Orqaga", callback_data="adm_menu"))
    return builder.as_markup()


def tariff_detail_kb(tariff_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✏️ Tahrirlash", callback_data=f"adm_tariff_edit_{tariff_id}"),
        InlineKeyboardButton(text="🗑 O'chirish", callback_data=f"adm_tariff_del_{tariff_id}"),
    )
    builder.row(InlineKeyboardButton(text="🔙 Orqaga", callback_data="adm_tariffs"))
    return builder.as_markup()


def tariff_edit_fields_kb(tariff_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📝 Nomi", callback_data=f"edit_field_name_{tariff_id}"))
    builder.row(InlineKeyboardButton(text="💰 Narxi", callback_data=f"edit_field_price_{tariff_id}"))
    builder.row(InlineKeyboardButton(text="📅 Kunlar", callback_data=f"edit_field_days_{tariff_id}"))
    builder.row(InlineKeyboardButton(text="🔢 Manba limiti", callback_data=f"edit_field_limit_{tariff_id}"))
    builder.row(InlineKeyboardButton(text="🔙 Orqaga", callback_data=f"adm_tariff_{tariff_id}"))
    return builder.as_markup()


def payment_review_kb(payment_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"pay_approve_{payment_id}"),
        InlineKeyboardButton(text="❌ Rad etish", callback_data=f"pay_reject_{payment_id}"),
    )
    return builder.as_markup()


def broadcast_confirm_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ Yuborish", callback_data="bc_confirm"),
        InlineKeyboardButton(text="❌ Bekor", callback_data="bc_cancel"),
    )
    return builder.as_markup()


def admin_back_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🔙 Admin menyu", callback_data="adm_menu"))
    return builder.as_markup()


def cancel_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="❌ Bekor", callback_data="adm_menu"))
    return builder.as_markup()
