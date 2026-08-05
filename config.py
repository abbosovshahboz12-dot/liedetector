"""
config.py — Bot uchun barcha sozlamalar shu yerda saqlanadi.
Haqiqiy qiymatlarni .env faylida yoki muhit o'zgaruvchilarida belgilang.
"""
import os
from dotenv import load_dotenv

load_dotenv()  # .env faylidan o'zgaruvchilarni yuklaydi

# BotFather'dan olingan token
BOT_TOKEN = os.getenv("BOT_TOKEN", "SIZNING_BOT_TOKENINGIZ_BU_YERGA")

# Anonim xabarlar yuboriladigan sinf guruhi ID si (manfiy son bo'ladi)
# ID ni bilish uchun botni guruhga admin qilib qo'shing va @userinfobot yoki
# botga /start yuborib logdan ko'rishingiz mumkin.
GROUP_ID = int(os.getenv("GROUP_ID", "-1001234567890"))

# /who_sent buyrug'ini ishlata oladigan adminlarning Telegram ID lari
# Bir nechta ID vergul bilan ajratiladi: "123456789,987654321"
ADMIN_IDS = [int(x) for x in os.getenv("ADMIN_IDS", "123456789").split(",") if x.strip()]

# Botning @username'i (guruhda /start yozilganda DM'ga yo'naltirish uchun)
BOT_USERNAME = os.getenv("BOT_USERNAME", "liedetectoruzbot")

# --- Anonim xabar cheklovlari ---

# Ikki anonim xabar orasidagi minimal kutish vaqti (soniyalarda)
COOLDOWN_SECONDS = 45

# Anonim xabar/izohning maksimal uzunligi (belgilarda)
MAX_MESSAGE_LENGTH = 500

# Necha marta qoida buzilsa (1 soat ichida), foydalanuvchi vaqtinchalik bloklanadi
MAX_VIOLATIONS = 3

# Bloklash davomiyligi (daqiqalarda)
BAN_DURATION_MINUTES = 60
