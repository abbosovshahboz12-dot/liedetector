"""
utils/group_check.py — Botning maqsadli guruhda (config.GROUP_ID) admin
ekanligini tekshirish uchun yordamchi funksiya.
"""
from aiogram import Bot


async def is_bot_admin(bot: Bot, chat_id: int) -> bool:
    """
    Bot berilgan chat_id guruhida admin (yoki creator/egasi) ekanligini
    tekshiradi. Agar bot guruhga umuman qo'shilmagan bo'lsa yoki boshqa
    xatolik yuz bersa, False qaytaradi (xabar yuborishga urinmaydi).
    """
    try:
        me = await bot.get_me()
        member = await bot.get_chat_member(chat_id, me.id)
        return member.status in ("administrator", "creator")
    except Exception:
        return False
