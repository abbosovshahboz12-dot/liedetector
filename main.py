"""
main.py — LieDetector botini ishga tushiruvchi asosiy fayl.
Render Web Service uchun HTTP Health-Check Server va Self-Ping (har 4 daqiqada)
tizimini o'z ichiga oladi.
"""
import os
import asyncio
import logging
import aiohttp
from aiohttp import web

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

import config
import database as db
from handlers import main_router
from utils.group_check import is_bot_admin
from utils.moderation import is_night_mode
from utils.fake_analysis import generate_detective_analysis


async def handle_health_check(request):
    """Render Web Service uchun Health Check HTTP endpoint."""
    return web.Response(text="OK - LieDetector Bot Active", status=200)


async def start_http_server():
    """aiohttp yordamida yengil HTTP serverini yurgizadi."""
    app = web.Application()
    app.router.add_get('/', handle_health_check)
    app.router.add_get('/ping', handle_health_check)
    port = int(os.getenv("PORT", 8080))
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', port)
    await site.start()
    logging.info("🌐 HTTP Health-Check Server %s-portda ishga tushdi.", port)


async def self_ping_loop():
    """
    Render Web Service uyquga ketmasligi uchun (24/7 ishlab turishi uchun)
    har 4 daqiqada (240 soniyada) o'ziga HTTP ping yuboradi.
    """
    await asyncio.sleep(10)
    port = int(os.getenv("PORT", 8080))
    render_url = os.getenv("RENDER_EXTERNAL_URL", f"http://127.0.0.1:{port}")

    async with aiohttp.ClientSession() as session:
        while True:
            try:
                url = f"{render_url}/ping"
                async with session.get(url, timeout=10) as response:
                    logging.info("⏰ Self-Ping bajarildi: %s (Status: %s)", url, response.status)
            except Exception as e:
                logging.warning("Self-Ping urinishida ogohlantirish: %s", e)
            await asyncio.sleep(240)


async def night_queue_processor(bot: Bot):
    """
    Tunda (23:00-07:00) navbatga olingan xabarlarni kuzatib boradi va
    soat 07:00 / 08:00 dan so'ng ularni guruhlarga avtomatik yuboradi.
    """
    while True:
        try:
            if not is_night_mode():
                pending_messages = await db.get_pending_queued_messages()
                if pending_messages:
                    logging.info("☀️ Ertalabki navbatdagi %s ta anonim xabar yuborilmoqda...", len(pending_messages))

                    for item in pending_messages:
                        target_chat_id = item["chat_id"]
                        settings = await db.get_group_settings(target_chat_id)
                        analysis = await generate_detective_analysis() if settings["show_fake_analysis"] else ""
                        sent_message = None

                        try:
                            if item["content_type"] == "text":
                                caption = f"📩 <b>Yangi anonim xabar! (Tungi navbatdan)</b>\n\n{item['text_content']}{analysis}"
                                sent_message = await bot.send_message(target_chat_id, caption)

                            elif item["content_type"] == "confession":
                                conf_num = await db.get_next_confession_number(target_chat_id)
                                conf_text = f"🎭 <b>ANONIM IQRORNOMA #{conf_num}</b> 🎭\n\n<i>\"{item['text_content']}\"</i>{analysis}"
                                sent_message = await bot.send_message(target_chat_id, conf_text)
                                if sent_message:
                                    conf_id = await db.save_confession(item["user_id"], target_chat_id, sent_message.message_id, conf_num, item['text_content'])
                                    reaction_kb = InlineKeyboardMarkup(inline_keyboard=[
                                        [
                                            InlineKeyboardButton(text="👍 Qo'shilaman (0)", callback_data=f"c_like:{conf_id}"),
                                            InlineKeyboardButton(text="👎 Qo'shilmayman (0)", callback_data=f"c_dislike:{conf_id}"),
                                        ],
                                        [
                                            InlineKeyboardButton(text="🗳️ Muallifni topish (Ovoz berish)", callback_data=f"poll_guess:{target_chat_id}:{sent_message.message_id}")
                                        ]
                                    ])
                                    await bot.edit_message_reply_markup(target_chat_id, sent_message.message_id, reply_markup=reaction_kb)

                            elif item["content_type"] == "photo":
                                caption = "📩 <b>Yangi anonim xabar! (Tungi navbatdan)</b>"
                                if item["caption"]:
                                    caption += f"\n\n{item['caption']}"
                                caption += analysis
                                sent_message = await bot.send_photo(target_chat_id, photo=item["file_id"], caption=caption)

                            elif item["content_type"] == "sticker":
                                await bot.send_message(target_chat_id, "📩 <b>Yangi anonim stiker xabar! (Tungi navbatdan)</b>")
                                sent_message = await bot.send_sticker(target_chat_id, sticker=item["file_id"])
                                if analysis:
                                    await bot.send_message(target_chat_id, analysis.strip())

                        except Exception as e:
                            logging.error("Navbatdagi xabarni yuborishda xatolik: %s", e)

                        if sent_message and item["content_type"] != "confession":
                            await db.save_message(
                                user_id=item["user_id"],
                                username=item["username"] or "yo'q",
                                full_name=item["full_name"],
                                chat_id=target_chat_id,
                                group_message_id=sent_message.message_id,
                                content_type=item["content_type"],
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

                        await db.mark_queued_message_sent(item["id"])
                        await asyncio.sleep(1)

        except Exception as err:
            logging.error("Tungi navbat processorida xatolik: %s", err)

        await asyncio.sleep(60)


async def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
    )

    bot = Bot(
        token=config.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(main_router)

    await db.init_db()
    logging.info("✅ Ma'lumotlar bazasi tayyor.")

    await bot.delete_webhook(drop_pending_updates=True)

    if await is_bot_admin(bot, config.GROUP_ID):
        logging.info("✅ Bot standart GROUP_ID (%s) guruhida admin sifatida tasdiqlandi.", config.GROUP_ID)
    else:
        logging.warning(
            "⚠️ DIQQAT: Bot standart GROUP_ID (%s) guruhida admin emas!",
            config.GROUP_ID,
        )

    # Render Web Service uchun HTTP Health-Check Server va Self-Ping'ni yurgizish
    await start_http_server()
    asyncio.create_task(self_ping_loop())

    # Tungi rejim navbat processorini fonda yurgizish
    asyncio.create_task(night_queue_processor(bot))

    logging.info("🚀 LieDetector bot ishga tushmoqda...")

    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("🛑 Bot to'xtatildi.")
