"""
Admin: To'lovlarni tasdiqlash / rad etish.
"""
from aiogram import F, Router, Bot
from aiogram.types import CallbackQuery

from database.crud import (
    activate_user_tariff, get_payment_by_id, get_pending_payments, update_payment_status,
)
from database.engine import AsyncSessionFactory
from filters.roles import IsAdmin
from keyboards.admin_kb import admin_back_kb, payment_review_kb
from utils.logger import logger

router = Router(name="admin_payment")
router.callback_query.filter(IsAdmin())


@router.callback_query(F.data == "adm_payments")
async def cb_payments_list(call: CallbackQuery) -> None:
    async with AsyncSessionFactory() as session:
        payments = await get_pending_payments(session)

    if not payments:
        await call.message.edit_text(
            "💰 Kutayotgan to'lovlar yo'q. ✅", reply_markup=admin_back_kb()
        )
        await call.answer()
        return

    await call.message.edit_text(
        f"💰 <b>{len(payments)} ta kutayotgan to'lov:</b>",
        parse_mode="HTML",
        reply_markup=admin_back_kb(),
    )

    for p in payments:
        u = p.user
        uname = f"@{u.username}" if u.username else f"ID:{u.telegram_id}"
        text = (
            f"💳 <b>To'lov #{p.id}</b>\n"
            f"👤 {uname} | <code>{u.telegram_id}</code>\n"
            f"📦 Paket: <b>{p.tariff.name}</b> ({p.tariff.price:,} so'm)\n"
            f"📅 {p.created_at.strftime('%d.%m.%Y %H:%M')}"
        )
        if p.receipt_text:
            text += f"\n📝 {p.receipt_text[:150]}"

        try:
            if p.receipt_file_id:
                await call.message.answer_photo(
                    p.receipt_file_id, caption=text, parse_mode="HTML",
                    reply_markup=payment_review_kb(p.id),
                )
            else:
                await call.message.answer(
                    text, parse_mode="HTML", reply_markup=payment_review_kb(p.id)
                )
        except Exception:
            await call.message.answer(
                text + "\n<i>(Media yuklanmadi)</i>",
                parse_mode="HTML",
                reply_markup=payment_review_kb(p.id),
            )

    await call.answer()


@router.callback_query(F.data.startswith("pay_approve_"))
async def cb_approve_payment(call: CallbackQuery, bot: Bot) -> None:
    pid = int(call.data.split("_")[-1])
    async with AsyncSessionFactory() as session:
        payment = await get_payment_by_id(session, pid)
        if not payment:
            await call.answer("❌ Topilmadi.", show_alert=True)
            return
        if payment.status != "pending":
            await call.answer("⚠️ Allaqachon ko'rib chiqilgan.", show_alert=True)
            return
        user = await activate_user_tariff(session, payment.user_id, payment.tariff_id)
        await update_payment_status(session, pid, "approved")

    # Foydalanuvchiga xabar
    try:
        await bot.send_message(
            user.telegram_id,
            f"🎉 <b>Tabriklaymiz! {payment.tariff.name} paketi faollashtirildi!</b>\n\n"
            f"📅 Muddati: <b>{user.expires_at.strftime('%d.%m.%Y')}</b> gacha\n"
            f"🔢 Manba limiti: <b>{payment.tariff.source_limit}</b>\n\n"
            f"Endi manbalar qo'shishingiz mumkin! /start",
            parse_mode="HTML",
        )
    except Exception as e:
        logger.error(f"Tasdiqlash xabari yuborilmadi: {e}")

    await call.message.edit_reply_markup(reply_markup=None)
    await call.message.answer(f"✅ To'lov #{pid} tasdiqlandi. Foydalanuvchiga xabar yuborildi.")
    await call.answer("✅ Tasdiqlandi!")
    logger.info(f"To'lov #{pid} tasdiqlandi, user_id={payment.user_id}")


@router.callback_query(F.data.startswith("pay_reject_"))
async def cb_reject_payment(call: CallbackQuery, bot: Bot) -> None:
    pid = int(call.data.split("_")[-1])
    async with AsyncSessionFactory() as session:
        payment = await get_payment_by_id(session, pid)
        if not payment:
            await call.answer("❌ Topilmadi.", show_alert=True)
            return
        if payment.status != "pending":
            await call.answer("⚠️ Allaqachon ko'rib chiqilgan.", show_alert=True)
            return
        await update_payment_status(session, pid, "rejected")
        tid = payment.user.telegram_id
        tariff_name = payment.tariff.name

    try:
        await bot.send_message(
            tid,
            f"❌ <b>{tariff_name} paketi uchun to'lovingiz rad etildi.</b>\n\n"
            f"Chek to'g'ri kelmadi. Qayta to'lov qilib, chekni yuboring.",
            parse_mode="HTML",
        )
    except Exception as e:
        logger.error(f"Rad xabari yuborilmadi: {e}")

    await call.message.edit_reply_markup(reply_markup=None)
    await call.message.answer(f"❌ To'lov #{pid} rad etildi.")
    await call.answer("❌ Rad etildi.")
    logger.info(f"To'lov #{pid} rad etildi")
