"""
utils/moderation.py — Anonim xabarlarni yuborishdan oldin tekshirish:
1) Matnda krill (rus/o'zbek kirill) harflari bor-yo'qligi
2) Taqiqlangan so'zlar (badwords) bor-yo'qligi
3) Havola/username/telefon raqamlar bor-yo'qligi
4) Tungi rejim (Night-mode: 23:00 - 07:00) tekshiruvi
"""
import re
from datetime import datetime

# --- 1) Krill harflarni aniqlash --------------------------------------
CYRILLIC_PATTERN = re.compile(r"[\u0400-\u04FF]")


def contains_cyrillic(text: str) -> bool:
    """Matnda kamida bitta kirill harfi bo'lsa True qaytaradi."""
    return bool(CYRILLIC_PATTERN.search(text))


# --- 2) Taqiqlangan so'zlar (badwords) filtri ---------------------------
BAD_WORDS = [
    # --- Inglizcha ---
    "fuck", "shit", "bitch", "asshole", "bastard", "dick", "pussy",
    "cunt", "whore", "slut", "faggot", "nigger", "motherfucker",
    # --- Ruscha (lotin transliteratsiyada ham) ---
    "blyat", "blyad", "suka", "pizdec", "pidor", "mudak", "gandon",
    "hui", "huy", "ebat", "ebal", "kozel",
    # --- O'zbekcha (lotin, keng tarqalgan haqoratlar) ---
    "kot", "kotak", "join", "gandon", "qotoq", "amaki emas",
    "sikish", "sikil", "sika", "jalab", "qashqir emas",
]

_LEET_MAP = str.maketrans({
    "0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t",
    "@": "a", "$": "s",
})


def _normalize(text: str) -> str:
    return text.lower().translate(_LEET_MAP)


def contains_badword(text: str) -> bool:
    normalized = _normalize(text)
    for word in BAD_WORDS:
        if re.search(r"\b" + re.escape(word) + r"\b", normalized):
            return True
    return False


# --- 3) Havola / username / telefon raqamlarni aniqlash -----------------
LINK_PATTERN = re.compile(
    r"(https?://\S+|www\.\S+|t\.me/\S+|@[a-zA-Z][a-zA-Z0-9_]{3,})",
    re.IGNORECASE,
)
PHONE_PATTERN = re.compile(r"(\+?\d[\d\-\s]{7,}\d)")


def contains_link_or_contact(text: str) -> bool:
    return bool(LINK_PATTERN.search(text)) or bool(PHONE_PATTERN.search(text))


# --- 4) Tungi rejim (Night-mode: 23:00 - 07:00) -------------------------
def is_night_mode() -> bool:
    """Hozirgi vaqt tungi soat 23:00 va 07:00 orasida bo'lsa True qaytaradi."""
    hour = datetime.now().hour
    return hour >= 23 or hour < 7
