"""
Admin: Smart Broadcast — barcha foydalanuvchilarga istalgan turdagi xabar yuborish.
"""
import asyncio

from aiogram import F, Router, Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramBadRequest, TelegramRetryAfter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from database.crud import get_all_active_users, set_user_inactive
from database.engine import AsyncSessionFactory
from filters.roles import IsAdmin
from keyboards.admin_kb import admin_back_kb, broadcast_confirm_kb, cancel_kb
from states.forms import BroadcastForm
from utils.logger import logger

router = Router(name="admin_broadcast")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


@router.callback_query(F.data == "adm_broadcast")
async def cb_broadcast_start(call: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(BroadcastForm.waiting_for_message)
    await call.message.edit_text(
        "📢 <b>Reklama tarqatish</b>\n\n"
        "Barcha foydalanuvchilarga yubormoqchi bo'lgan xabarni yuboring.\n"
        "<i>Matn, rasm, video, audio yoki hujjat bo'lishi mumkin.</i>",
        parse_mode="HTML",
        reply_markup=cancel_kb(),
    )
    await call.answer()


@router.message(BroadcastForm.waiting_for_message)
async def process_broadcast_msg(message: Message, state: FSMContext) -> None:
    await state.update_data(msg_id=message.message_id, chat_id=message.chat.id)
    await state.set_state(BroadcastForm.confirm)
    await message.answer(
        "👆 Yuqoridagi xabar barcha foydalanuvchilarga yuboriladi.\nTasdiqlaysizmi?",
        reply_markup=broadcast_confirm_kb(),
    )


@router.callback_query(BroadcastForm.confirm, F.data == "bc_cancel")
async def cb_broadcast_cancel(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await call.message.edit_text("❌ Reklama bekor qilindi.", reply_markup=admin_back_kb())
    await call.answer()


@router.callback_query(BroadcastForm.confirm, F.data == "bc_confirm")
async def cb_broadcast_send(call: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    msg_id = data["msg_id"]
    chat_id = data["chat_id"]
    await state.clear()

    await call.message.edit_text("⏳ Yuborilmoqda...")

    async with AsyncSessionFactory() as session:
        users = await get_all_active_users(session)

    total = len(users)
    sent = failed = blocked = 0

    for user in users:
        try:
            await bot.copy_message(
                chat_id=user.telegram_id,
                from_chat_id=chat_id,
                message_id=msg_id,
            )
            sent += 1
            # Har 30 ta xabarda kichik pauza (flood control)
            if sent % 30 == 0:
                await asyncio.sleep(1)

        except TelegramRetryAfter as e:
            await asyncio.sleep(e.retry_after + 1)
            try:
                await bot.copy_message(user.telegram_id, chat_id, msg_id)
                sent += 1
            except Exception:
                failed += 1

        except TelegramForbiddenError:
            async with AsyncSessionFactory() as s:
                await set_user_inactive(s, user.telegram_id)
            blocked += 1

        except (TelegramBadRequest, Exception) as e:
            logger.warning(f"Broadcast xato ({user.telegram_id}): {e}")
            failed += 1

    report = (
        f"📢 <b>Reklama tugadi!</b>\n\n"
        f"👥 Jami: <b>{total}</b>\n"
        f"✅ Yuborildi: <b>{sent}</b>\n"
        f"🚫 Bloklagan: <b>{blocked}</b>\n"
        f"❌ Xato: <b>{failed}</b>"
    )
    await call.message.edit_text(report, parse_mode="HTML", reply_markup=admin_back_kb())
    logger.info(f"Broadcast: total={total}, sent={sent}, blocked={blocked}, failed={failed}")
    await call.answer()
