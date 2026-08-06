"""
handlers/user.py — Foydalanuvchi botning shaxsiy chatida (DM) ishlatadigan
buyruqlar: /start, deep-link guruh tanlovi, anonim xabar va anonim iqrornoma yuborish.
Guruh sozlamalaridagi (show_fake_analysis) holati inobatga olinadi.
"""
import time

from aiogram import Router, F, Bot
from aiogram.filters import CommandStart, Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

import config
import database as db
from utils.fake_analysis import generate_detective_analysis
from utils.moderation import contains_cyrillic, contains_badword, contains_link_or_contact, is_night_mode
from utils.group_check import is_bot_admin

router = Router()
_last_sent: dict[int, float] = {}


class AnonStates(StatesGroup):
    waiting_message = State()
    waiting_confession = State()


class AddReasonStates(StatesGroup):
    waiting_reason = State()


def get_start_keyboard(code: str | None = None) -> InlineKeyboardMarkup:
    suffix = f":{code}" if code else ":default"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✉️ Anonim xabar yuborish", callback_data=f"send_anon{suffix}")],
        [InlineKeyboardButton(text="🎭 Anonim iqrornoma yuborish", callback_data=f"send_confession{suffix}")],
        [InlineKeyboardButton(text="➕ Yangi hazil sabab qo'shish", callback_data="add_reason")]
    ])


async def _enter_writing_mode(message: Message, state: FSMContext,
                              target_chat_id: int, target_title: str,
                              target_state: State) -> bool:
    user_id = message.from_user.id
    ban_remaining = await db.get_ban_remaining(user_id)
    if ban_remaining is not None:
        await message.answer(
            f"🚫 Siz vaqtinchalik bloklangansiz. Yana {ban_remaining} daqiqadan so'ng urinib ko'ring."
        )
        return False

    await state.set_state(target_state)
    await state.update_data(target_chat_id=target_chat_id, target_title=target_title)
    return True


@router.message(CommandStart(deep_link=True), F.chat.type == "private")
async def start_deep_link_handler(message: Message, command: CommandObject):
    payload = command.args or ""
    if not payload.startswith("g_"):
        await start_handler(message)
        return

    code = payload[2:]
    group = await db.get_group_by_code(code)

    if not group:
        await message.answer(
            "⚠️ Havola eskirgan yoki noto'g'ri.\n"
            "Iltimos, guruhda <b>/url</b> buyrug'ini qayta yuboring va yangi havoladan foydalaning."
        )
        return

    keyboard = get_start_keyboard(code)
    await message.answer(
        "👋 <b>LieDetector</b>ga xush kelibsiz!\n\n"
        f"📍 Siz <b>{group['title']}</b> guruhini tanladingiz.\n\n"
        "Qanday xabar yubormoqchisiz? Quyidagi tugmalardan birini bosing 👇",
        reply_markup=keyboard,
    )


@router.message(CommandStart(), F.chat.type == "private")
async def start_handler(message: Message):
    text = (
        "👋 <b>LieDetector</b> botiga xush kelibsiz!\n\n"
        "🕵️‍♂️ Bu yerda siz sinfdoshlaringizga <b>anonim xabarlar</b> yoki "
        "<b>anonim iqrornomalar</b> yuborishingiz, o'zingizning hazil sabablaringizni taklif qilishingiz va "
        "detektiv xizmatidan foydalanishingiz mumkin.\n\n"
        "Boshlash uchun quyidagi tugmalardan birini bosing 👇\n\n"
        "ℹ️ Barcha buyruqlar ro'yxati uchun /help yuboring."
    )
    await message.answer(text, reply_markup=get_start_keyboard())


@router.message(Command("help"), F.chat.type == "private")
async def help_handler(message: Message):
    text = (
        "📖 <b>LieDetector — buyruqlar ro'yxati</b>\n\n"
        "👤 <u>Shaxsiy chatda (bu yerda):</u>\n"
        "• /start — botni ishga tushirish\n"
        "• /help — shu yordam xabari\n\n"
        "👥 <u>Guruhda:</u>\n"
        "• /url — shu guruh uchun anonim xabar / iqrornoma havolasi\n"
        "• /settings — guruh sozlamalari (detektiv tahlilini yoqish/o'chirish)\n"
        "• /detector — reply qilib hazil \"yolg'on tahlili\" olish\n"
        "• /who_send — anonim xabarga reply qilib muallifni topish bo'yicha ovoz berish\n\n"
        "🌙 <i>Eslatma: Soat 23:00–07:00 oralig'ida kelgan xabarlar tungi tinchlik saqlanishi uchun ertalab soat 08:00 da yuboriladi.</i>"
    )
    await message.answer(text)


@router.callback_query(F.data.startswith("send_anon"))
async def send_anon_callback(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    code = parts[1] if len(parts) > 1 else "default"

    target_chat_id = config.GROUP_ID
    target_title = "standart guruh"

    if code != "default":
        group = await db.get_group_by_code(code)
        if group:
            target_chat_id = group["chat_id"]
            target_title = group["title"]

    ok = await _enter_writing_mode(
        callback.message, state, target_chat_id, target_title, AnonStates.waiting_message
    )
    if not ok:
        await callback.answer()
        return

    await callback.message.answer(
        f"✉️ <b>{target_title}</b> guruhiga anonim xabar yuborish rejimi yoqildi!\n\n"
        "✍️ Anonim yubormoqchi bo'lgan <b>matn</b>, <b>rasm</b> yoki <b>stiker</b>ingizni yuboring.\n\n"
        "📌 Qoidalar: faqat <b>lotin/inglizcha</b> harflar, so'kinishsiz, havola/username'siz yozing."
    )
    await callback.answer()


@router.callback_query(F.data.startswith("send_confession"))
async def send_confession_callback(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split(":")
    code = parts[1] if len(parts) > 1 else "default"

    target_chat_id = config.GROUP_ID
    target_title = "standart guruh"

    if code != "default":
        group = await db.get_group_by_code(code)
        if group:
            target_chat_id = group["chat_id"]
            target_title = group["title"]

    ok = await _enter_writing_mode(
        callback.message, state, target_chat_id, target_title, AnonStates.waiting_confession
    )
    if not ok:
        await callback.answer()
        return

    await callback.message.answer(
        f"🎭 <b>{target_title}</b> guruhiga Anonim Iqrornoma yozish rejimi yoqildi!\n\n"
        "Sinfdoshlaringizga aytolmay yurgan sirli yoki qiziqarli iqrornomangizni yozib yuboring.\n"
        "<i>Misol: 'Sinfdagi bir kishini 2 yildan beri yaxshi ko'raman...'</i>\n\n"
        f"📌 Xabaringiz <b>{target_title}</b> guruhiga <b>ANONIM IQRORNOMA #N</b> shaklida va munosabat bildiruvchi tugmalar bilan e'lon qilinadi!"
    )
    await callback.answer()


@router.callback_query(F.data == "add_reason")
async def add_reason_callback(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AddReasonStates.waiting_reason)
    await callback.message.answer(
        "📝 <b>Yangi hazil sabab taklif qilish</b>\n\n"
        "Detektor tahlilida chiqishi uchun o'zingizning kulgili sababingizni yozib yuboring.\n\n"
        "⚠️ Taklifingiz Admin ko'rib chiqqanidan so'ng bazaga qo'shiladi."
    )
    await callback.answer()


@router.message(AddReasonStates.waiting_reason, F.chat.type == "private")
async def receive_custom_reason(message: Message, state: FSMContext, bot: Bot):
    reason_text = message.text.strip() if message.text else ""

    if len(reason_text) < 10 or len(reason_text) > 200:
        await message.answer("⚠️ Hazil sabab matni 10 dan 200 belgigacha bo'lishi kerak.")
        return

    if contains_badword(reason_text) or contains_link_or_contact(reason_text):
        await message.answer("🚫 Sabab matnida taqiqlangan so'zlar yoki havolalar bor.")
        return

    pending_id = await db.add_pending_reason(message.from_user.id, reason_text)
    await state.clear()

    await message.answer("✅ Rahmat! Sizning hazil sababingiz Adminlarga yuborildi.")

    admin_kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"approve_reason:{pending_id}"),
            InlineKeyboardButton(text="❌ Rad etish", callback_data=f"reject_reason:{pending_id}"),
        ]
    ])

    admin_text = (
        "📩 <b>Yangi hazil sabab taklifi!</b>\n\n"
        f"✍️ Matn: <i>{reason_text}</i>\n"
        f"👤 Yuboruvchi: {message.from_user.full_name} (ID: <code>{message.from_user.id}</code>)"
    )

    for admin_id in config.ADMIN_IDS:
        try:
            await bot.send_message(admin_id, admin_text, reply_markup=admin_kb)
        except Exception:
            pass


async def _register_violation(message: Message, state: FSMContext, reason: str) -> bool:
    user_id = message.from_user.id
    await db.add_violation(user_id, reason)
    count = await db.count_recent_violations(user_id, since_minutes=60)

    if count >= config.MAX_VIOLATIONS:
        await db.ban_user(user_id, config.BAN_DURATION_MINUTES)
        await message.answer(
            f"🚫 Siz so'nggi 1 soat ichida {config.MAX_VIOLATIONS} marta qoida buzdingiz.\n"
            f"Shu sabab <b>{config.BAN_DURATION_MINUTES} daqiqaga</b> bloklandingiz."
        )
        await state.clear()
        return True

    return False


@router.message(
    AnonStates.waiting_confession,
    F.chat.type == "private",
    F.text,
)
async def receive_anon_confession(message: Message, state: FSMContext, bot: Bot):
    user_id = message.from_user.id
    data = await state.get_data()
    target_chat_id = data.get("target_chat_id", config.GROUP_ID)
    target_title = data.get("target_title", "guruh")

    ban_remaining = await db.get_ban_remaining(user_id)
    if ban_remaining is not None:
        await message.answer(f"🚫 Siz vaqtinchalik bloklangansiz. Yana {ban_remaining} daqiqadan so'ng urinib ko'ring.")
        await state.clear()
        return

    now = time.monotonic()
    last = _last_sent.get(user_id)
    if last is not None and (now - last) < config.COOLDOWN_SECONDS:
        wait_left = int(config.COOLDOWN_SECONDS - (now - last))
        await message.answer(f"⏳ Yana {wait_left} soniyadan so'ng urinib ko'ring.")
        return

    text_to_check = message.text
    if len(text_to_check) > config.MAX_MESSAGE_LENGTH:
        await message.answer(f"⚠️ Iqrornoma juda uzun! Maksimal {config.MAX_MESSAGE_LENGTH} belgi.")
        return

    if contains_cyrillic(text_to_check):
        await message.answer("⚠️ Kirill harflari bor. Faqat lotin/inglizcha yozing.")
        await _register_violation(message, state, "cyrillic")
        return

    if contains_badword(text_to_check):
        await message.answer("🚫 Taqiqlangan so'zlar aniqlandi.")
        await _register_violation(message, state, "badword")
        return

    if contains_link_or_contact(text_to_check):
        await message.answer("🚫 Havola yoki kontakt yuborish taqiqlangan.")
        await _register_violation(message, state, "link_or_contact")
        return

    if not await is_bot_admin(bot, target_chat_id):
        await message.answer(f"⚠️ Bot <b>{target_title}</b> guruhida admin emas.")
        return

    if is_night_mode():
        await db.queue_anonymous_message(
            user_id=user_id,
            username=message.from_user.username or "yo'q",
            full_name=message.from_user.full_name,
            chat_id=target_chat_id,
            content_type="confession",
            text_content=message.text,
        )
        _last_sent[user_id] = now
        await message.answer(
            "🌙 <b>Tungi rejim yoqilgan!</b> (23:00 - 07:00)\n\n"
            f"Iqrornomangiz qabul qilindi va <b>{target_title}</b> guruhiga <b>ertalab soat 08:00 da</b> yuboriladi! ⏰"
        )
        await state.clear()
        return

    settings = await db.get_group_settings(target_chat_id)
    analysis = await generate_detective_analysis() if settings["show_fake_analysis"] else ""
    conf_num = await db.get_next_confession_number(target_chat_id)

    conf_text = (
        f"🎭 <b>ANONIM IQRORNOMA #{conf_num}</b> 🎭\n\n"
        f"<i>\"{message.text}\"</i>"
        f"{analysis}"
    )

    try:
        sent_message = await bot.send_message(target_chat_id, conf_text)
    except Exception as e:
        await message.answer(f"❌ Xabarni yuborishda xatolik: {e}")
        await state.clear()
        return

    if sent_message:
        conf_id = await db.save_confession(user_id, target_chat_id, sent_message.message_id, conf_num, message.text)
        await db.save_message(
            user_id=user_id,
            username=message.from_user.username or "yo'q",
            full_name=message.from_user.full_name,
            chat_id=target_chat_id,
            group_message_id=sent_message.message_id,
            content_type="confession",
        )

        reaction_kb = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="👍 Qo'shilaman (0)", callback_data=f"c_like:{conf_id}"),
                InlineKeyboardButton(text="👎 Qo'shilmayman (0)", callback_data=f"c_dislike:{conf_id}"),
            ],
            [
                InlineKeyboardButton(text="🗳️ Muallifni topish (Ovoz berish)", callback_data=f"poll_guess:{target_chat_id}:{sent_message.message_id}")
            ]
        ])

        try:
            await bot.edit_message_reply_markup(target_chat_id, sent_message.message_id, reply_markup=reaction_kb)
        except Exception:
            pass

        _last_sent[user_id] = now

    await message.answer(f"✅ Anonim iqrornomangiz <b>{target_title}</b> guruhiga e'lon qilindi!")
    await state.clear()


@router.message(
    AnonStates.waiting_message,
    F.chat.type == "private",
    F.content_type.in_({"text", "photo", "sticker"}),
)
async def receive_anon_message(message: Message, state: FSMContext, bot: Bot):
    user_id = message.from_user.id

    data = await state.get_data()
    target_chat_id = data.get("target_chat_id", config.GROUP_ID)
    target_title = data.get("target_title", "guruh")

    ban_remaining = await db.get_ban_remaining(user_id)
    if ban_remaining is not None:
        await message.answer(f"🚫 Siz vaqtinchalik bloklangansiz. Yana {ban_remaining} daqiqadan so'ng urinib ko'ring.")
        await state.clear()
        return

    now = time.monotonic()
    last = _last_sent.get(user_id)
    if last is not None and (now - last) < config.COOLDOWN_SECONDS:
        wait_left = int(config.COOLDOWN_SECONDS - (now - last))
        await message.answer(f"⏳ Yana {wait_left} soniyadan so'ng urinib ko'ring.")
        return

    content_type = message.content_type
    text_to_check = message.text or message.caption

    if text_to_check:
        if len(text_to_check) > config.MAX_MESSAGE_LENGTH:
            await message.answer(f"⚠️ Xabar juda uzun! Maksimal {config.MAX_MESSAGE_LENGTH} belgi.")
            return

        if contains_cyrillic(text_to_check):
            await message.answer("⚠️ Kirill harflari bor. Faqat lotin/inglizcha yozing.")
            await _register_violation(message, state, "cyrillic")
            return

        if contains_badword(text_to_check):
            await message.answer("🚫 Taqiqlangan so'zlar aniqlandi.")
            await _register_violation(message, state, "badword")
            return

        if contains_link_or_contact(text_to_check):
            await message.answer("🚫 Havola yoki kontakt yuborish taqiqlangan.")
            await _register_violation(message, state, "link_or_contact")
            return

    if not await is_bot_admin(bot, target_chat_id):
        await message.answer(f"⚠️ Bot <b>{target_title}</b> guruhida admin emas.")
        return

    if is_night_mode():
        file_id = None
        if content_type == "photo":
            file_id = message.photo[-1].file_id
        elif content_type == "sticker":
            file_id = message.sticker.file_id

        await db.queue_anonymous_message(
            user_id=user_id,
            username=message.from_user.username or "yo'q",
            full_name=message.from_user.full_name,
            chat_id=target_chat_id,
            content_type=content_type,
            text_content=message.text,
            file_id=file_id,
            caption=message.caption,
        )

        _last_sent[user_id] = now
        await message.answer(
            "🌙 <b>Tungi rejim yoqilgan!</b> (23:00 - 07:00)\n\n"
            f"Xabaringiz <b>{target_title}</b> guruhiga <b>ertalab soat 08:00 da</b> yuboriladi! ⏰"
        )
        await state.clear()
        return

    settings = await db.get_group_settings(target_chat_id)
    analysis = await generate_detective_analysis() if settings["show_fake_analysis"] else ""
    sent_message = None

    try:
        if content_type == "text":
            caption = f"📩 <b>Yangi anonim xabar!</b>\n\n{message.text}{analysis}"
            sent_message = await bot.send_message(target_chat_id, caption)

        elif content_type == "photo":
            caption = "📩 <b>Yangi anonim xabar!</b>"
            if message.caption:
                caption += f"\n\n{message.caption}"
            caption += analysis
            sent_message = await bot.send_photo(
                target_chat_id, photo=message.photo[-1].file_id, caption=caption
            )

        elif content_type == "sticker":
            await bot.send_message(target_chat_id, "📩 <b>Yangi anonim stiker xabar!</b>")
            sent_message = await bot.send_sticker(
                target_chat_id, sticker=message.sticker.file_id
            )
            if analysis:
                await bot.send_message(target_chat_id, analysis.strip())

    except Exception as e:
        await message.answer(f"❌ Xabarni yuborishda xatolik: {e}")
        await state.clear()
        return

    if sent_message:
        await db.save_message(
            user_id=user_id,
            username=message.from_user.username or "yo'q",
            full_name=message.from_user.full_name,
            chat_id=target_chat_id,
            group_message_id=sent_message.message_id,
            content_type=content_type,
        )

        poll_kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🗳️ Muallifni topish (Ovoz berish)", callback_data=f"poll_guess:{target_chat_id}:{sent_message.message_id}")]
        ])
        try:
            await bot.send_message(
                target_chat_id,
                "🕵️‍♂️ <i>Ushbu xabarni kim yuborganini topish uchun 1 soatlik ovoz berishni boshlashingiz mumkin:</i>",
                reply_to_message_id=sent_message.message_id,
                reply_markup=poll_kb,
            )
        except Exception:
            pass

        _last_sent[user_id] = now

    await message.answer(f"✅ Xabaringiz <b>{target_title}</b> guruhiga anonim tarzda yuborildi!")
    await state.clear()


@router.message(AnonStates.waiting_message, F.chat.type == "private")
@router.message(AnonStates.waiting_confession, F.chat.type == "private")
async def wrong_content_type(message: Message):
    await message.answer("⚠️ Kechirasiz, faqat matn yuborishingiz mumkin.")
