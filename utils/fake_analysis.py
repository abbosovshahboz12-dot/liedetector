"""
utils/fake_analysis.py — "Soxta detektiv" hazil-mutoyiba natijalarini generatsiya
qiladi. Bu yerdagi barcha foizlar va sabablar hech qanday ilmiy asosga ega
emas, faqat ko'ngil ochish uchun.
"""
import random
import database as db

# Maktab/sinf hayotiga oid 55 ta kulgili tayyor sabab
FAKE_REASONS = [
    "Uy vazifasini o'zi bajarmagani uchun ovozi titrar ekan",
    "O'qituvchidan qochish uchun shunday der ekan",
    "Ko'zlari g'ayrioddiy tez pirpirar ekan — bu yolg'on belgisi",
    "Imtihonga tayyorlanmagani sababli bahona qidirar ekan",
    "Doskaga chiqishdan qo'rqib, kasal bo'lib ko'rsatar ekan",
    "Telefonini darsda ishlatgani fosh bo'lishidan qo'rqar ekan",
    "Sinfdoshining daftaridan ko'chirganini yashirar ekan",
    "Ovqatxonada navbatni buzganini tan olmas ekan",
    "Jismoniy tarbiyadan qochish uchun 'oyog'im og'riyapti' der ekan",
    "Uy vazifasini itim yeb qo'ydi, deb aytar ekan",
    "Darsga kechikkani uchun transport bahonasini o'ylab topar ekan",
    "Test javoblarini kimdandir ko'chirganini bekitar ekan",
    "Sinf rahbaridan yashirincha sms yozganini pinhon tutar ekan",
    "Semestrlik bahoni ota-onasidan yashirar ekan",
    "Sinf devor gazetasini yirtganini tan olmas ekan",
    "Darslikni uyda unutganini aytishga uyalar ekan",
    "Do'stining sirini oshkor qilib qo'ygani uchun bahona izlar ekan",
    "Nazorat ishida 'telefon yo'q edi' deb aldar ekan",
    "Sinf terish (dezhurstvo)dan bo'yin tovlar ekan",
    "Katta tanaffusda pitseriyaga chiqib ketganini yashirar ekan",
    "O'qituvchining ismini eslay olmay, boshqa bahona qidirar ekan",
    "Matematika formulasini yodlamagani uchun 'daftarim yo'qoldi' der ekan",
    "Ingliz tili so'zlarini yodlamay, 'internet ishlamadi' deb aldar ekan",
    "Sinfxonada telefonda o'yin o'ynaganini pinhon tutar ekan",
    "Jismoniy tarbiyaga forma olib kelmagani uchun bahona to'qir ekan",
    "Maktab bufetidan pul o'g'irlaganini tan olmas ekan",
    "Yozma ishni bulg'aganini 'qalam sizib ketdi' deb izohlar ekan",
    "Sinfdoshi bilan mojaro sababini yashirar ekan",
    "Direktor oldida haqiqatni aytishdan qo'rqar ekan",
    "Uy vazifasini internetdan ko'chirib yozganini pinhon tutar ekan",
    "Darsda uxlab qolganini 'ko'zim charchagan edi' deb izohlar ekan",
    "Sinf sayohatiga pul yig'ishda adashtirib qo'ygan ekan",
    "O'qituvchi savolini eshitmagan bo'lib ko'rsatar ekan",
    "Sinfdosh daftarini ruxsatsiz olganini yashirar ekan",
    "Dars qoldirganini 'shifokorga bordim' deb aytar ekan",
    "Yakuniy nazoratga tayyor emasligini pinhon tutar ekan",
    "Klass jurnalidagi bahoni o'zgartirib qo'yganini yashirar ekan",
    "Sinf o'qituvchisidan yashirincha darsdan chiqib ketar ekan",
    "Guruh chatida yozgan xabarini o'chirib, 'yozmagandim' der ekan",
    "Sinfdoshini masxara qilganini 'hazil edi' deb bahona qilar ekan",
    "Diktantda xato qilganini 'ruchka yozmadi' deb izohlar ekan",
    "Maktab formasini kiymay kelganini 'unutdim' deb aytar ekan",
    "O'qituvchiga qarab kulganini 'boshqa narsaga kulganman' der ekan",
    "Sinfdoshidan pul qarz olganini 'eslamayman' der ekan",
    "Darsda shpargalka ishlatganini tan olmas ekan",
    "Fanlar bo'yicha reyting pastligini 'adolatsizlik' deb izohlar ekan",
    "O'qituvchining stol ustidagi qalamini olib qo'yganini yashirar ekan",
    "Sinf devoriga rasm chizganini 'bilmayman' der ekan",
    "Qo'ng'iroqdan oldin sinfdan chiqib ketganini pinhon tutar ekan",
    "Ota-onasining imzosini o'zi qo'yganini tan olmas ekan",
    "Maktab kompyuterida o'yin o'ynaganini yashirar ekan",
    "Sinfdoshiga yozgan yashirin xatini rad etar ekan",
    "Darslikka chizgan chizmalarini 'mendan emas' der ekan",
    "Qo'ng'iroq chalinishidan oldin ovqatlanib olganini yashirar ekan",
    "Referatni tunda shoshib yozganini pinhon tutar ekan",
    "Sinfdoshining telefon raqamini so'rab, 'shunchaki' deb bahona qilar ekan",

    # --- Crush / "gap otish" mavzusidagi hazillar ---
    "Sevib qolgan odamiga layk bosib, keyin qo'rqib layklarini olib tashlagan",
    "Crushi bilan yozishayotganda xato yozib, o'chirib qayta yozgan",
    "Kimningdir 'story'siga reaksiya bosib, keyin ko'rmagandek qilib yuribdi",
    "Yoqtirgan odamiga taassurot qoldirish uchun soch turmagini o'zgartirgan",
    "Guruh chatida bir kishini maqtab, o'zi sezmay qizarib ketgan",
    "Kimningdir profilini soatlab ko'rib chiqqanini hech kimga aytmayapti",
    "Sevgan odamining online bo'lishini kutib, telefonni qo'ymay o'tirgan",
    "'Salom' deb yozib, javob kutayotganini hazillashib yashirmoqda",
    "Kimgadir yoqish uchun sport zaliga yozilganini bo'rttirib gapirmoqda",
    "Crushi bilan bir joyda o'tirish uchun rejalashtirib yurganini pinhon tutmoqda",
    "Kimningdir sms'iga darhol javob bermaslik uchun o'zini band ko'rsatmoqda",
    "Sevgan odamiga sovg'a olib, kimga ekanini hech kimga aytmayapti",
    "Instagram'da kimningdir sahifasiga 'aytmagandim shunchaki' deb layk bosgan",
    "Do'stlariga 'yo'q hech kim yoqmaydi' deb aldab yuribdi",
    "Crushi bilan gaplashish uchun махсус bahona o'ylab topgan",
    "Kimningdir raqamini so'rashga yuragi betlamay yuribdi",
    "Kimgadir maxsus emoji yuborib, boshqalarga bunday yubormasligini yashirmoqda",
    "Crushi haqida do'stiga bilmasdan gapirib yuborgan",
    "Sevgan odamining eng so'nggi online bo'lgan vaqtini kuzatib yuribdi",
    "Kimningdir bilan suratga tushish uchun bahona qidirmoqda",
    "'Faqat do'stmiz' deb aytsa-da, telefonni doim qo'lidan qo'ymayapti",
    "Crushiga sovg'a berib, 'hammaga shunday beraman' deb aldayapti",
    "Sevgan odami ketganda ortidan uzoq qarab qolgani sezilib qoldi",
    "Kimningdir sahifasini ko'rib, 'shunchaki ko'rdim' deb bahona qilmoqda",
    "Guruh chatida kimningdir yozganiga eng birinchi bo'lib layk bosib yuborgan",
    "Kimgadir 'tasodifan' duch kelish uchun yo'lini poylab yurgan",
    "Crushi kulganda o'zi ham beixtiyor kulib yuborgan",
    "Sevgan odamiga yozgan xabarini yubormasdan o'chirib tashlagan",
    "Kimningdir ismini eshitganda ovozi o'zgarib ketayotganini sezmayapti",
    "Guruh o'yinida atayin yutqazib, e'tiborni tortmoqchi bo'lmoqda",
    "Crushiga yoqish uchun yangi kiyim kiyib kelgan",
    "Kimningdir bilan ko'proq gaplashish uchun bahona qidirib yordam so'ragan",
    "Kimningdir profil rasmiga uzoq tikilib qolganini pinhon tutmoqda",
    "Sevgan odami yozgan har bir xabarni skrinshot qilib saqlab qo'ygan",
]

# --- Botning o'ziga reply qilib /detektor yozilganda ishlatiladigan kulgili mem javoblar ---
BOT_MEMES = [
    "😏 E uka, men bilan o'ynashmoqchimisan? Men sun'iy intellektman, mening har bir baytim — faqat haqiqat!",
    "🤖 Meni tekshirmoqchimisan? Men kompyuter man, yolg'on gapirishni bilmayman 😄",
    "🗿 Brat, man botman! O'zingizni skaner qildiring yaxshisi!",
    "😎 Meni 100% koddan iborat ekanligimni detektor qilmoqchimiydingiz? Siz yutdingiz!",
    "🧠 Akang qarag'ay LieDetector bot-ku! Menga reply qilib nimaga erishmoqchisiz? 😄",
    "🛑 Diqqat! Botni skaner qilishga urindingiz va botning o'zi sizni fosh qildi!",
]

RARE_REASON = "Bo'yi uzunligidan qizlarga gap ota olmas eding-a?"
RARE_REASON_CHANCE = 100


async def _get_combined_reasons() -> list[str]:
    """Standart va bazadagi tasdiqlangan custom hazil sabablarni birlashtiradi."""
    custom = await db.get_custom_reasons()
    return FAKE_REASONS + custom


async def generate_detective_analysis() -> str:
    """Anonim xabar ostiga qo'shiladigan qisqa hazil tahlilini qaytaradi."""
    reasons = await _get_combined_reasons()
    percent = random.randint(1, 99)
    reason = random.choice(reasons)
    return (
        f"\n\n🕵️‍♂️ <b>Soxta Detektiv Tahlili</b>\n"
        f"📊 Ishonchlilik darajasi: <b>{percent}%</b>\n"
        f"🔎 Sabab: <i>{reason}</i>"
    )


async def generate_detektor_result() -> str:
    """/detektor buyrug'i uchun to'liq natija matnini generatsiya qiladi."""
    reasons = await _get_combined_reasons()
    percent = random.randint(0, 100)

    if random.randint(1, RARE_REASON_CHANCE) == 1:
        reason = RARE_REASON
    else:
        reason = random.choice(reasons)

    if percent >= 80:
        emoji, verdict = "🚨", "Kuchli yolg'on aniqlandi!"
    elif percent >= 50:
        emoji, verdict = "⚠️", "Shubhali holat!"
    elif percent >= 20:
        emoji, verdict = "🤔", "Ozgina shubha bor..."
    else:
        emoji, verdict = "✅", "Deyarli haqiqat!"

    return (
        f"{emoji} <b>YOLG'ON DETEKTORI NATIJASI</b> {emoji}\n\n"
        f"📈 Yolg'onlik darajasi: <b>{percent}%</b>\n"
        f"🧠 Xulosa: <b>{verdict}</b>\n"
        f"🔎 Sabab: <i>{reason}</i>\n\n"
        f"<i>* Bu natija shunchaki hazil bo'lib, ilmiy asosga ega emas 😄</i>"
    )


def get_bot_meme_reply() -> str:
    """Botning o'ziga /detektor yozilganda tasodifiy mem javobini qaytaradi."""
    return random.choice(BOT_MEMES)
