"""
handlers/group.py — Guruh ichida ishlaydigan "Soxta Yolg'on Detektori"
(/detector), /url, /settings (guruh sozlamalari), avtomatik adminlik,
Anonim xabar muallifini topish bo'yicha 1 soatlik Ovoz Berish (/who_send) va
Anonim Iqrornomalarga (Confession Cards) reaksiyalar.
"""
import asyncio

from aiogram import Router, F, Bot
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, ChatMemberUpdated, CallbackQuery

import config
import database as db
from utils.fake_analysis import generate_detektor_result, get_bot_meme_reply
from utils.group_check import is_bot_admin

router = Router()
_active_poll_tasks: set[tuple[int, int]] = set()


@router.my_chat_member()
async def on_bot_chat_member_updated(event: ChatMemberUpdated):
    old_status = event.old_chat_member.status
    new_status = event.new_chat_member.status
    chat_id = event.chat.id
    title = event.chat.title or "Guruh"

    if new_status in ("administrator", "creator") and old_status not in ("administrator", "creator"):
        code = await db.register_group(chat_id, title)
        deep_link = f"https://t.me/{config.BOT_USERNAME}?start=g_{code}"

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✉️ Anonim xabar / Iqrornoma yozish", url=deep_link)]
        ])

        await event.bot.send_message(
            chat_id,
            f"🎉 <b>LieDetector boti {title} guruhida admin sifatida tasdiqlandi!</b>\n\n"
            "Endi guruh a'zolari mutlaqo anonim tarzda xabarlar va iqrornomalar yuborishlari hamda "
            "<code>/detector</code> buyrug'idan foydalanishlari mumkin.\n\n"
            "👇 Anonim xabar yoki iqrornoma yozish uchun quyidagi tugmani bosing:",
            reply_markup=keyboard,
        )
    elif new_status == "member" and old_status not in ("member", "administrator", "creator"):
        await event.bot.send_message(
            chat_id,
            "👋 <b>LieDetector boti guruhga qo'shildi!</b>\n\n"
            "⚠️ <b>Diqqat:</b> Bot anonim xabarlarni yetkazishi va to'g'ri ishlashi uchun "
            "iltimos, botni guruh sozlamalaridan <b>admin</b> qilib tayinlang!",
        )


@router.message(CommandStart(), F.chat.type.in_({"group", "supergroup"}))
async def start_in_group(message: Message):
    await _send_group_link(message)


@router.message(Command("url"), F.chat.type.in_({"group", "supergroup"}))
async def anon_link_handler(message: Message):
    await _send_group_link(message)


async def _send_group_link(message: Message) -> None:
    bot: Bot = message.bot
    chat_id = message.chat.id
    title = message.chat.title or "Noma'lum guruh"

    bot_is_admin = await is_bot_admin(bot, chat_id)
    code = await db.register_group(chat_id, title)
    deep_link = f"https://t.me/{config.BOT_USERNAME}?start=g_{code}"

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✉️ Anonim xabar / Iqrornoma yozish", url=deep_link)]
    ])

    if not bot_is_admin:
        await message.reply(
            f"⚠️ <b>DIQQAT!</b> Bot <b>{title}</b> guruhida hali <b>admin emas</b>!\n\n"
            "Bot anonim xabarlarni guruhga yetkazib bera olishi uchun iltimos, "
            "botni guruh sozlamalaridan <b>admin</b> qilib tayinlang.\n\n"
            "📌 Admin qilgach, quyidagi tugma orqali yozishingiz mumkin:",
            reply_markup=keyboard,
        )
    else:
        await message.reply(
            f"🕵️‍♂️ <b>{title}</b> guruhiga anonim xabar yoki iqrornoma yubormoqchimisiz?\n"
            "Quyidagi tugmani bosing — shaxsiy chatga o'tasiz va darhol tanlab yozishingiz mumkin!",
            reply_markup=keyboard,
        )


@router.message(Command("detector", "detektor"), F.chat.type.in_({"group", "supergroup"}))
async def detector_handler(message: Message):
    if not message.reply_to_message:
        await message.reply(
            "⚠️ Iltimos, tekshirmoqchi bo'lgan xabarga <b>reply</b> qilib "
            "/detector buyrug'ini yuboring!"
        )
        return

    target = message.reply_to_message.from_user

    if target and target.is_bot:
        meme = get_bot_meme_reply()
        scanning_msg = await message.reply("Skannerlanmoqda... 🔍")
        await asyncio.sleep(2)
        await scanning_msg.edit_text(meme)
        return

    scanning_msg = await message.reply("Skannerlanmoqda... 🔍")
    await asyncio.sleep(2)

    result = await generate_detektor_result()
    await scanning_msg.edit_text(result)


# ------------------------------------------------------------------
# ⚙️ Guruh Sozlamalari (/settings)
# ------------------------------------------------------------------

async def _is_user_group_admin(bot: Bot, chat_id: int, user_id: int) -> bool:
    if user_id in config.ADMIN_IDS:
        return True
    try:
        member = await bot.get_chat_member(chat_id, user_id)
        return member.status in ("administrator", "creator")
    except Exception:
        return False


def _build_settings_keyboard(chat_id: int, is_on: bool) -> InlineKeyboardMarkup:
    status_label = "🟢 Yoqilgan (ON)" if is_on else "🔴 O'chirilgan (OFF)"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"🕵️‍♂️ Detektiv tahlili: {status_label}", callback_data=f"toggle_analysis:{chat_id}")]
    ])


@router.message(Command("settings"), F.chat.type.in_({"group", "supergroup"}))
async def settings_command(message: Message, bot: Bot):
    chat_id = message.chat.id
    user_id = message.from_user.id

    if not await _is_user_group_admin(bot, chat_id, user_id):
        await message.reply("⚠️ Sozlamalarni o'zgartirish uchun guruhda <b>admin</b> bo'lishingiz kerak!")
        return

    settings = await db.get_group_settings(chat_id)
    is_on = settings["show_fake_analysis"]
    status_str = "🟢 Yoqilgan" if is_on else "🔴 O'chirilgan"

    text = (
        f"⚙️ <b>{message.chat.title} GURUH SOZLAMALARI</b>\n\n"
        f"🕵️‍♂️ Soxta Detektiv Tahlili: <b>{status_str}</b>\n\n"
        "<i>Tugma orqali anonim xabarlar hamda iqrornomalar ostida detektiv tahlili ko'rinishini yoqishingiz yoki o'chirishingiz mumkin.</i>"
    )

    kb = _build_settings_keyboard(chat_id, is_on)
    await message.reply(text, reply_markup=kb)


@router.callback_query(F.data.startswith("toggle_analysis:"))
async def toggle_analysis_callback(callback: CallbackQuery, bot: Bot):
    parts = callback.data.split(":")
    chat_id = int(parts[1])
    user_id = callback.from_user.id

    if not await _is_user_group_admin(bot, chat_id, user_id):
        await callback.answer("⚠️ Sozlamalarni faqat guruh adminlari o'zgartira oladi!", show_alert=True)
        return

    new_is_on = await db.toggle_fake_analysis_setting(chat_id)
    status_str = "🟢 Yoqilgan" if new_is_on else "🔴 O'chirilgan"

    text = (
        f"⚙️ <b>{callback.message.chat.title} GURUH SOZLAMALARI</b>\n\n"
        f"🕵️‍♂️ Soxta Detektiv Tahlili: <b>{status_str}</b>\n\n"
        "<i>Tugma orqali anonim xabarlar hamda iqrornomalar ostida detektiv tahlili ko'rinishini yoqishingiz yoki o'chirishingiz mumkin.</i>"
    )

    kb = _build_settings_keyboard(chat_id, new_is_on)
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception:
        pass

    await callback.answer(f"✅ Soxta detektiv tahlili {status_str}!")


# ------------------------------------------------------------------
# 🎭 Anonim Iqrornoma Reaksiyalari (Like / Dislike)
# ------------------------------------------------------------------

@router.callback_query(F.data.startswith("c_like:") | F.data.startswith("c_dislike:"))
async def confession_reaction_callback(callback: CallbackQuery):
    action, conf_id_str = callback.data.split(":")
    conf_id = int(conf_id_str)
    vote_type = "like" if action == "c_like" else "dislike"

    res = await db.vote_confession(conf_id, callback.from_user.id, vote_type)

    if res["status"] == "already_voted":
        await callback.answer("⚠️ Siz ushbu iqrornomaga allaqachon munosabat bildirgansiz!", show_alert=True)
        return

    likes = res["likes"]
    dislikes = res["dislikes"]

    chat_id = callback.message.chat.id
    msg_id = callback.message.message_id

    new_kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=f"👍 Qo'shilaman ({likes})", callback_data=f"c_like:{conf_id}"),
            InlineKeyboardButton(text=f"👎 Qo'shilmayman ({dislikes})", callback_data=f"c_dislike:{conf_id}"),
        ],
        [
            InlineKeyboardButton(text="🗳️ Muallifni topish (Ovoz berish)", callback_data=f"poll_guess:{chat_id}:{msg_id}")
        ]
    ])

    try:
        await callback.message.edit_reply_markup(reply_markup=new_kb)
    except Exception:
        pass

    await callback.answer("✅ Munosabatingiz qabul qilindi!")


# ------------------------------------------------------------------
# 🗳️ Anonim Xabar Muallifini Topish (/who_send, /who_sent, /ovoz)
# ------------------------------------------------------------------

async def _schedule_poll_evaluation(bot: Bot, chat_id: int, target_msg_id: int, delay_seconds: int = 3600):
    poll_key = (chat_id, target_msg_id)
    if poll_key in _active_poll_tasks:
        return
    _active_poll_tasks.add(poll_key)

    await asyncio.sleep(delay_seconds)

    await db.mark_poll_finished(chat_id, target_msg_id)
    poll_data = await db.get_poll_votes(chat_id, target_msg_id)
    total_votes = poll_data["total_votes"]
    results = poll_data["results"]

    if total_votes < 4:
        text = (
            "⏱ <b>1 soatlik Ovoz berish muddati tugadi!</b>\n\n"
            f"⚠️ Kamida <b>4 kishi</b> ovoz berishi kerak edi (hozircha {total_votes} kishi ovoz berdi).\n"
            "Shu sababli anonim xabar muallifi fosh etilmadi."
        )
    else:
        top_guess = results[0]["name"] if results else "hech kim"
        top_count = results[0]["count"] if results else 0

        sender = await db.get_sender(chat_id, target_msg_id)
        if sender:
            real_name = sender["full_name"]
            real_user = f"@{sender['username']}" if sender["username"] != "yo'q" else real_name

            is_correct = top_guess.lower() in real_name.lower() or (sender["username"] != "yo'q" and top_guess.lower() in sender["username"].lower())

            verdict = "🎉 <b>Guruh haqiqatni TOPDI!</b>" if is_correct else "😄 <b>Guruh topa olmadi!</b>"

            text = (
                "🗳️ <b>OVOZ BERISH NATIJALARI (1 soat yakunlandi)</b>\n\n"
                f"📊 Jami ovozlar: <b>{total_votes} ta</b>\n"
                f"🏆 Eng ko'p taxmin qilingan nomzod: <b>{top_guess}</b> ({top_count} ta ovoz)\n\n"
                f"🕵️‍♂️ <b>HAQIQIY MUALLIF:</b> <b>{real_name}</b> ({real_user})\n\n"
                f"{verdict}"
            )
        else:
            text = "⏱ <b>Ovoz berish yakunlandi!</b> Ma'lumot topilmadi."

    try:
        await bot.send_message(chat_id, text, reply_to_message_id=target_msg_id)
    except Exception:
        pass

    _active_poll_tasks.discard(poll_key)


@router.callback_query(F.data.startswith("poll_guess:"))
async def poll_guess_callback(callback: CallbackQuery):
    await callback.answer(
        "🗳️ Muallifni taxmin qilish uchun guruhda xabarga reply qilib:\n"
        "/who_send <Ism yoki Username>\n"
        "buyrug'ini yuboring!",
        show_alert=True
    )


@router.message(Command("who_send", "who_sent", "ovoz"), F.chat.type.in_({"group", "supergroup"}))
async def who_send_handler(message: Message, bot: Bot):
    if not message.reply_to_message:
        await message.reply(
            "⚠️ Iltimos, muallifini taxmin qilayotgan anonim xabarga <b>reply</b> qilib:\n"
            "<code>/who_send <Ism yoki Username></code> deb yozing!"
        )
        return

    target_msg_id = message.reply_to_message.message_id
    chat_id = message.chat.id
    voter_id = message.from_user.id

    text_parts = message.text.split(maxsplit=1)

    # Parametrsiz yozilgan bo'lsa -> joriy ovozlar holatini ko'rsatish
    if len(text_parts) < 2:
        votes_info = await db.get_poll_votes(chat_id, target_msg_id)
        total = votes_info["total_votes"]
        results = votes_info["results"]
        top_guess = results[0]["name"] if results else "hali yo'q"

        await message.reply(
            "🗳️ <b>ANONIM XABAR MUALLIFINI TOPISH (/who_send)</b>\n\n"
            f"📊 Hozircha ovozlar soni: <b>{total} ta</b>\n"
            f"🏆 Eng ko'p taxmin qilingan nomzod: <b>{top_guess}</b>\n\n"
            "✍️ Ovoz berish uchun ushbu xabarga reply qilib:\n"
            "<code>/who_send <Ism yoki Username></code>\n"
            "deb yozing! <i>(1 soat ichida kamida 4 ovoz to'plansa muallif fosh etiladi).</i>"
        )
        return

    guess_name = text_parts[1].strip()

    res = await db.record_poll_vote(chat_id, target_msg_id, voter_id, guess_name)

    if res == "already_voted":
        await message.reply("⚠️ Siz ushbu anonim xabar uchun allaqachon ovoz bergansiz!")
        return
    elif res == "finished":
        await message.reply("⏱ Ushbu xabar uchun ovoz berish muddati tugagan!")
        return

    asyncio.create_task(_schedule_poll_evaluation(bot, chat_id, target_msg_id, delay_seconds=3600))

    votes_info = await db.get_poll_votes(chat_id, target_msg_id)
    total = votes_info["total_votes"]

    await message.reply(
        f"✅ Ovozingiz qabul qilindi! (Taxmin: <b>{guess_name}</b>)\n"
        f"📊 Hozircha jami ovozlar: <b>{total} ta</b> (1 soatdan so'ng, kamida 4 ovoz to'plansa natija e'lon qilinadi)."
    )
