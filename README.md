# 🕵️‍♂️ LieDetector (@liedetectoruzbot)

Sinfdoshlar o'rtasida anonim xabar almashish va hazil-mutoyiba "yolg'on
detektori" funksiyalariga ega Telegram bot. Python 3.10+ va aiogram 3.x
asosida yozilgan.

## 📁 Loyiha tuzilishi

```
liedetector_bot/
├── main.py                 # Botni ishga tushiruvchi asosiy fayl
├── config.py                # Token, GROUP_ID, ADMIN_IDS sozlamalari
├── database.py               # aiosqlite: anonim yuboruvchilarni saqlash
├── requirements.txt          # Kerakli kutubxonalar
├── .env.example               # Muhit o'zgaruvchilari namunasi
├── handlers/
│   ├── __init__.py            # Barcha routerlarni birlashtiradi
│   ├── user.py                 # DM: /start va anonim xabar yuborish (FSM)
│   ├── group.py                # Guruh: /detektor buyrug'i
│   └── admin.py                 # Guruh: /who_sent (faqat adminlar uchun)
└── utils/
    ├── __init__.py
    └── fake_analysis.py         # 55 ta hazil sabab + natija generatorlari
```

## ⚙️ O'rnatish

1. **Kutubxonalarni o'rnating:**
   ```bash
   pip install -r requirements.txt
   ```

2. **`.env` faylini yarating** (`.env.example`dan nusxa oling):
   ```bash
   cp .env.example .env
   ```
   Va quyidagilarni to'ldiring:
   - `BOT_TOKEN` — @BotFather'dan olingan token (`@liedetectoruzbot` uchun)
   - `GROUP_ID` — Anonim xabarlar tushadigan sinf guruhi ID si (manfiy son,
     masalan `-1001234567890`). ID ni bilish uchun botni guruhga admin
     qilib qo'shing, guruhga biror xabar yozing va @userinfobot yoki
     `getUpdates` orqali `chat.id`ni ko'ring.
   - `ADMIN_IDS` — `/who_sent` buyrug'ini ishlata oladigan Telegram ID lar
     (vergul bilan ajratilgan).

3. **Botni guruhga qo'shing va admin qiling** — bot xabar yuborishi va
   xabarlarga reply berishi uchun bu shart.

4. **Botni ishga tushiring:**
   ```bash
   python main.py
   ```

## 🎮 Funksiyalar

### 1. Sinf Detektivi (anonim xabar) — DM da
- `/start` → "✉️ Anonim xabar yuborish" tugmasi
- Foydalanuvchi matn / rasm / stiker yuboradi
- Bot buni **anonim** holda `GROUP_ID`ga yuboradi va ostiga random foiz +
  random hazil sabab bilan "Soxta Detektiv Tahlili" qo'shadi
- Kim yuborgani faqat bazada saqlanadi, guruhda ko'rinmaydi

### 2. Kim yuborgan? — faqat adminlar uchun, guruhda
- Admin anonim xabarga **reply** qilib `/who_sent` yozadi
- Bot bazadan haqiqiy yuboruvchini topib, ism/username/ID/vaqtni ko'rsatadi

### 3. Soxta Yolg'on Detektori — guruhda
- Istalgan xabarga reply qilib `/detektor` yozing
- Bot "Skannerlanmoqda... 🔍" deb yozadi, 2 soniyadan so'ng random
  foiz (0–100%) va 55 ta tayyor hazil sababdan birini ko'rsatadi

### 4. Statistika — faqat adminlar uchun
- `/stats` — jami/24 soatlik anonim xabarlar, qoidabuzarliklar va hozir
  bloklangan foydalanuvchilar sonini ko'rsatadi (guruhda ham, DM'da ham ishlaydi)

### 5. Ko'p guruhni qo'llab-quvvatlash — `/url`
- Bot **bir nechta sinf guruhida** ishlashi mumkin — har biri alohida
- Har bir guruhda `/url` yozilsa, o'sha guruh uchun <b>unikal</b> deep link
  yaratiladi va bazaga ro'yxatga olinadi (`?start=g_<kod>`)
- Tugma bosilganda foydalanuvchi shaxsiy chatga o'tadi va bot avtomatik
  "bu foydalanuvchi <b>aynan shu guruhga</b> yozmoqchi" deb tushunadi
- Matn kiritilgach, xabar **faqat o'sha link orqali kirilgan guruhga**
  yuboriladi — boshqa guruhlarga ketmaydi
- Guruhda oddiy `/start` yozilsa ham xuddi shunday, shu guruh uchun
  havola beriladi
- Botning shaxsiy chatida oddiy `/start` bosilsa (hech qanday guruhdan
  kelmasdan), xabar standart `GROUP_ID`ga (config.py'dagi) yuboriladi

## 🛡️ Anonim xabar cheklovlari (moderatsiya)

Anonim xabar yuborishda quyidagi tekshiruvlardan o'tadi (`utils/moderation.py`,
sozlamalari `config.py`da):

| Cheklov | Tavsif |
|---|---|
| **Til** | Faqat lotin/inglizcha harflar; kirill (rus/o'zbek kirill) harflari bloklanadi |
| **Badwords** | So'kinish so'zlari bloklanadi (`BAD_WORDS` ro'yxati — **o'zingiz to'ldirishingiz kerak**) |
| **Havola/kontakt** | `http://`, `t.me/`, `@username`, telefon raqami — anonimlikni saqlash uchun bloklanadi |
| **Uzunlik** | `MAX_MESSAGE_LENGTH` (standart: 500 belgi) dan oshsa rad etiladi |
| **Cooldown** | `COOLDOWN_SECONDS` (standart: 45 soniya) — spamdan himoya |
| **Vaqtinchalik ban** | 1 soat ichida `MAX_VIOLATIONS` (standart: 3) marta qoida buzilsa, `BAN_DURATION_MINUTES` (standart: 60 daqiqa)ga bloklanadi |

> ⚠️ **Muhim:** `utils/moderation.py`dagi `BAD_WORDS` ro'yxati faqat namuna
> sifatida berilgan. Sinfingiz/jamoangiz ehtiyojiga mos to'liqroq ro'yxat
> bilan o'zingiz almashtiring.

## 🔒 Eslatmalar

- Bu **hazil-mutoyiba** boti — natijalar ilmiy asosga ega emas, faqat
  ko'ngilochar maqsadda.
- `liedetector.db` fayli avtomatik yaratiladi, uni git'ga qo'shmang
  (`.gitignore`ga qo'shishni tavsiya qilamiz).
- Botni serverga (VPS) joylashtirganda `main.py`ni `systemd` yoki
  `pm2`/`screen`/`tmux` orqali doimiy ishlab turishini ta'minlang.
