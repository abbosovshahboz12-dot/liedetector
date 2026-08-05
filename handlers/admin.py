"""
handlers/admin.py — Faqat adminlar uchun: /who_sent, /stats, /checkbot buyruqlari
va foydalanuvchilar taklif qilgan hazil sabablarni tasdiqlash/rad etish.
"""
from aiogram import Router, F, Bot
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery

import config
import database as db
from utils.group_check import is_bot_admin

router = Router()


@router.message(Command("who_sent"), F.chat.type.in_({"group", "supergroup"}))
async def who_sent_handler(message: Message):
    if message.from_user.id not in config.ADMIN_IDS:
        await message.reply("🚫 Bu buyruq faqat adminlar uchun mo'ljallangan!")
        return

    if not message.reply_to_message:
        await message.reply(
            "⚠️ Muallifini bilmoqchi bo'lgan anonim xabarga <b>reply</b> qilib "
            "/who_sent buyrug'ini yuboring!"
        )
        return

    sender = await db.get_sender(message.chat.id, message.reply_to_message.message_id)

    if sender:
        username = f"@{sender['username']}" if sender["username"] != "yo'q" else "yo'q"
        text = (
            "🕵️‍♂️ <b>Xabar muallifi topildi!</b>\n\n"
            f"👤 Ism: {sender['full_name']}\n"
            f"🔗 Username: {username}\n"
            f"🆔 ID: <code>{sender['user_id']}</code>\n"
            f"🕒 Yuborilgan vaqt: {sender['sent_at']}"
        )
        await message.reply(text)
    else:
        await message.reply(
            "❌ Bu xabar bazada topilmadi. Ehtimol u anonim xabar emas yoki "
            "ma'lumot bazadan o'chirilgan."
        )


@router.message(Command("stats"))
async def stats_handler(message: Message):
    if message.from_user.id not in config.ADMIN_IDS:
        await message.reply("🚫 Bu buyruq faqat adminlar uchun mo'ljallangan!")
        return

    stats = await db.get_stats()
    text = (
        "📊 <b>Bot statistikasi</b>\n\n"
        f"✉️ Jami anonim xabarlar: <b>{stats['total_messages']}</b>\n"
        f"🕐 Oxirgi 24 soatda: <b>{stats['messages_24h']}</b>\n\n"
        f"🚫 Jami qoidabuzarliklar: <b>{stats['total_violations']}</b>\n"
        f"🕐 Oxirgi 24 soatda: <b>{stats['violations_24h']}</b>\n\n"
        f"⛔ Hozir bloklangan foydalanuvchilar: <b>{stats['currently_banned']}</b>\n"
        f"👥 Ro'yxatdan o'tgan guruhlar: <b>{stats['total_groups']}</b>\n"
        f"📝 Qo'shilgan custom hazil sabablar: <b>{stats['total_custom_reasons']}</b>"
    )
    await message.answer(text)


@router.message(Command("checkbot"), F.chat.type.in_({"group", "supergroup"}))
async def checkbot_handler(message: Message):
    if message.from_user.id not in config.ADMIN_IDS:
        await message.reply("🚫 Bu buyruq faqat adminlar uchun mo'ljallangan!")
        return

    if await is_bot_admin(message.bot, message.chat.id):
        await message.reply("✅ Bot ushbu guruhda admin sifatida ishlayapti.")
    else:
        await message.reply(
            "⚠️ Bot ushbu guruhda admin emas! Anonim xabarlar ishlamaydi.\n"
            "Iltimos, botni guruh sozlamalaridan admin qilib tayinlang."
        )


@router.callback_query(F.data.startswith("approve_reason:"))
async def approve_reason_callback(callback: CallbackQuery, bot: Bot):
    if callback.from_user.id not in config.ADMIN_IDS:
        await callback.answer("🚫 Ruxsat berilmagan!", show_alert=True)
        return

    reason_id = int(callback.data.split(":")[1])
    res = await db.approve_pending_reason(reason_id)

    if res:
        user_id, reason_text = res
        await callback.message.edit_text(
            f"✅ <b>Tasdiqlandi!</b>\n\nMatn: <i>{reason_text}</i>\n"
            f"Admin {callback.from_user.full_name} tomonidan bazaga qo'shildi."
        )
        try:
            await bot.send_message(
                user_id,
                f"🎉 Siz taklif qilgan hazil sabab Admin tomonidan tasdiqlandi va botga qo'shildi!\n\n"
                f"✍️ Matn: <i>{reason_text}</i>"
            )
        except Exception:
            pass
    else:
        await callback.message.edit_text("⚠️ Ushbu taklif allaqachon ko'rib chiqilgan yoki topilmadi.")

    await callback.answer()


@router.callback_query(F.data.startswith("reject_reason:"))
async def reject_reason_callback(callback: CallbackQuery, bot: Bot):
    if callback.from_user.id not in config.ADMIN_IDS:
        await callback.answer("🚫 Ruxsat berilmagan!", show_alert=True)
        return

    reason_id = int(callback.data.split(":")[1])
    res = await db.reject_pending_reason(reason_id)

    if res:
        user_id, reason_text = res
        await callback.message.edit_text(
            f"❌ <b>Rad etildi!</b>\n\nMatn: <i>{reason_text}</i>"
        )
        try:
            await bot.send_message(
                user_id,
                f"ℹ️ Siz taklif qilgan hazil sabab rad etildi.\nMatn: <i>{reason_text}</i>"
            )
        except Exception:
            pass
    else:
        await callback.message.edit_text("⚠️ Ushbu taklif allaqachon ko'rib chiqilgan yoki topilmadi.")

    await callback.answer()
