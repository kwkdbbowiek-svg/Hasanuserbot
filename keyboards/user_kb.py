from typing import List
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from database.models import MonitoredSource, Tariff

PLATFORM_EMOJIS = {
    "web": "🌐",
    "telegram": "✈️",
    "youtube": "▶️",
    "instagram": "📸",
    "facebook": "👍",
}


def buy_plan_menu_kb(tariffs: List[Tariff]) -> InlineKeyboardMarkup:
    """Faqat paketlar ro'yxati — tekin rejim yo'q."""
    builder = InlineKeyboardBuilder()
    for t in tariffs:
        builder.row(
            InlineKeyboardButton(
                text=f"📦 {t.name} — {t.price:,} so'm ({t.duration_days} kun)",
                callback_data=f"buy_{t.id}",
            )
        )
    return builder.as_markup()


def main_menu_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="➕ Manba qo'shish", callback_data="add_source"))
    builder.row(InlineKeyboardButton(text="📋 Manbalarim", callback_data="my_sources"))
    builder.row(InlineKeyboardButton(text="💳 Obuna holati", callback_data="my_plan"))
    builder.row(InlineKeyboardButton(text="📦 Paketlarni ko'rish", callback_data="show_plans"))
    return builder.as_markup()


def platform_choose_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="🌐 Web sayt / RSS", callback_data="platform_web"),
        InlineKeyboardButton(text="✈️ Telegram kanal", callback_data="platform_telegram"),
    )
    builder.row(
        InlineKeyboardButton(text="▶️ YouTube kanal", callback_data="platform_youtube"),
    )
    builder.row(InlineKeyboardButton(text="❌ Bekor qilish", callback_data="main_menu"))
    return builder.as_markup()


def my_sources_kb(sources: List[MonitoredSource]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for src in sources:
        emoji = PLATFORM_EMOJIS.get(src.platform_type, "🔗")
        label = src.source_label or src.source_url[:30] + "..."
        builder.row(
            InlineKeyboardButton(text=f"{emoji} {label}", callback_data=f"src_info_{src.id}"),
            InlineKeyboardButton(text="🗑", callback_data=f"del_src_{src.id}"),
        )
    builder.row(InlineKeyboardButton(text="🔙 Orqaga", callback_data="main_menu"))
    return builder.as_markup()


def confirm_delete_kb(source_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ O'chirish", callback_data=f"confirm_del_{source_id}"),
        InlineKeyboardButton(text="❌ Bekor", callback_data="my_sources"),
    )
    return builder.as_markup()


def tariff_list_kb(tariffs: List[Tariff]) -> InlineKeyboardMarkup:
    """Paket tanlash (to'lov uchun)."""
    builder = InlineKeyboardBuilder()
    for t in tariffs:
        builder.row(
            InlineKeyboardButton(
                text=f"📦 {t.name} | {t.price:,} so'm | {t.duration_days} kun | {t.source_limit} manba",
                callback_data=f"choose_tariff_{t.id}",
            )
        )
    builder.row(InlineKeyboardButton(text="🔙 Orqaga", callback_data="main_menu"))
    return builder.as_markup()


def cancel_kb(back_cb: str = "main_menu") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="❌ Bekor qilish", callback_data=back_cb))
    return builder.as_markup()


def back_kb(cb: str = "main_menu") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🏠 Asosiy menyu", callback_data=cb))
    return builder.as_markup()


# Alias — eski payment.py bilan muvofiqlashish uchun
def back_to_menu_kb() -> InlineKeyboardMarkup:
    return back_kb()
