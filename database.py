"""
database.py — aiosqlite yordamida:
1) Anonim xabar yuborgan foydalanuvchilarni saqlash
2) Har bir guruhni ro'yxatga olish va deep link kodi yaratish
3) Qoidabuzarliklar (violations) va vaqtinchalik bloklarni (banned_users) boshqarish
4) Foydalanuvchilar tomonidan taklif qilingan yangi hazil sabablari (pending_reasons / custom_reasons)
5) Anonim xabar muallifini aniqlash bo'yicha guruhdagi ovoz berishlar (anonymous_polls / poll_votes)
6) Tungi rejim uchun navbatga olingan xabarlar (queued_messages)
7) Anonim Iqrornomalar (confessions / confession_votes)
8) Guruh Sozlamalari (group_settings — detektiv tahlilini yoqish/o'chirish)
"""
import secrets
import aiosqlite
from datetime import datetime, timedelta

DB_NAME = "liedetector.db"
_TIME_FMT = "%Y-%m-%d %H:%M:%S"


def _now_str() -> str:
    return datetime.now().strftime(_TIME_FMT)


async def init_db():
    """Bot ishga tushganda barcha jadvallar mavjudligini ta'minlaydi."""
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS anonymous_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                username TEXT,
                full_name TEXT,
                chat_id INTEGER NOT NULL,
                group_message_id INTEGER NOT NULL,
                content_type TEXT,
                sent_at TEXT,
                UNIQUE(chat_id, group_message_id)
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS groups (
                code TEXT PRIMARY KEY,
                chat_id INTEGER NOT NULL UNIQUE,
                title TEXT,
                added_at TEXT
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS violations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                reason TEXT,
                created_at TEXT
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS banned_users (
                user_id INTEGER PRIMARY KEY,
                banned_until TEXT NOT NULL
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS custom_reasons (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reason TEXT NOT NULL,
                added_by INTEGER NOT NULL,
                added_at TEXT NOT NULL
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS pending_reasons (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                reason TEXT NOT NULL,
                submitted_at TEXT NOT NULL,
                status TEXT DEFAULT 'pending'
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS anonymous_polls (
                chat_id INTEGER NOT NULL,
                group_message_id INTEGER NOT NULL,
                started_at TEXT NOT NULL,
                ends_at TEXT NOT NULL,
                is_finished INTEGER DEFAULT 0,
                PRIMARY KEY (chat_id, group_message_id)
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS poll_votes (
                chat_id INTEGER NOT NULL,
                group_message_id INTEGER NOT NULL,
                voter_id INTEGER NOT NULL,
                guessed_name TEXT NOT NULL,
                voted_at TEXT NOT NULL,
                PRIMARY KEY (chat_id, group_message_id, voter_id)
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS queued_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                username TEXT,
                full_name TEXT,
                chat_id INTEGER NOT NULL,
                content_type TEXT NOT NULL,
                text_content TEXT,
                file_id TEXT,
                caption TEXT,
                created_at TEXT NOT NULL,
                status TEXT DEFAULT 'pending'
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS confessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                chat_id INTEGER NOT NULL,
                group_message_id INTEGER NOT NULL,
                confession_number INTEGER NOT NULL,
                text_content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                likes INTEGER DEFAULT 0,
                dislikes INTEGER DEFAULT 0
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS confession_votes (
                confession_id INTEGER NOT NULL,
                voter_id INTEGER NOT NULL,
                vote_type TEXT NOT NULL,
                PRIMARY KEY (confession_id, voter_id)
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS group_settings (
                chat_id INTEGER PRIMARY KEY,
                show_fake_analysis INTEGER DEFAULT 1
            )
            """
        )
        await db.commit()


# ------------------------------------------------------------------
# Guruh Sozlamalari (group_settings)
# ------------------------------------------------------------------

async def get_group_settings(chat_id: int) -> dict:
    """Guruh sozlamalarini qaytaradi (standart: show_fake_analysis=True)."""
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT show_fake_analysis FROM group_settings WHERE chat_id = ?", (chat_id,)
        )
        row = await cursor.fetchone()
        if row:
            return {"show_fake_analysis": bool(row[0])}
        return {"show_fake_analysis": True}


async def toggle_fake_analysis_setting(chat_id: int) -> bool:
    """Guruh uchun Soxta Detektiv Tahlilini yoqadi yoki o'chiradi."""
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT show_fake_analysis FROM group_settings WHERE chat_id = ?", (chat_id,)
        )
        row = await cursor.fetchone()
        if row:
            new_val = 0 if row[0] == 1 else 1
            await db.execute(
                "UPDATE group_settings SET show_fake_analysis = ? WHERE chat_id = ?", (new_val, chat_id)
            )
        else:
            new_val = 0
            await db.execute(
                "INSERT INTO group_settings (chat_id, show_fake_analysis) VALUES (?, ?)", (chat_id, new_val)
            )
        await db.commit()
        return bool(new_val)


# ------------------------------------------------------------------
# Guruhlarni ro'yxatga olish
# ------------------------------------------------------------------

async def register_group(chat_id: int, title: str) -> str:
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT code FROM groups WHERE chat_id = ?", (chat_id,)
        )
        row = await cursor.fetchone()
        if row:
            await db.execute(
                "UPDATE groups SET title = ? WHERE chat_id = ?", (title, chat_id)
            )
            await db.commit()
            return row[0]

        for _ in range(10):
            code = secrets.token_urlsafe(6)
            try:
                await db.execute(
                    "INSERT INTO groups (code, chat_id, title, added_at) VALUES (?, ?, ?, ?)",
                    (code, chat_id, title, _now_str()),
                )
                await db.commit()
                return code
            except aiosqlite.IntegrityError:
                continue

        raise RuntimeError("Guruh uchun unikal kod generatsiya qilib bo'lmadi")


async def get_group_by_code(code: str) -> dict | None:
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT chat_id, title FROM groups WHERE code = ?", (code,)
        )
        row = await cursor.fetchone()
        if row:
            return {"chat_id": row[0], "title": row[1]}
        return None


# ------------------------------------------------------------------
# Anonim xabarlar
# ------------------------------------------------------------------

async def save_message(user_id: int, username: str, full_name: str,
                        chat_id: int, group_message_id: int, content_type: str) -> None:
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            """
            INSERT INTO anonymous_messages
                (user_id, username, full_name, chat_id, group_message_id, content_type, sent_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, username, full_name, chat_id, group_message_id, content_type, _now_str()),
        )
        await db.commit()


async def get_sender(chat_id: int, group_message_id: int) -> dict | None:
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            """
            SELECT user_id, username, full_name, sent_at
            FROM anonymous_messages
            WHERE chat_id = ? AND group_message_id = ?
            """,
            (chat_id, group_message_id),
        )
        row = await cursor.fetchone()
        if row:
            return {
                "user_id": row[0],
                "username": row[1],
                "full_name": row[2],
                "sent_at": row[3],
            }
        return None


# ------------------------------------------------------------------
# Anonim Iqrornomalar (confessions)
# ------------------------------------------------------------------

async def get_next_confession_number(chat_id: int) -> int:
    """Guruh uchun navbatdagi iqrornoma raqamini qaytaradi."""
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT COUNT(*) FROM confessions WHERE chat_id = ?", (chat_id,)
        )
        row = await cursor.fetchone()
        return (row[0] if row else 0) + 1


async def save_confession(user_id: int, chat_id: int, group_message_id: int, confession_number: int, text_content: str) -> int:
    """Yangi iqrornomani saqlaydi va uning ID sini qaytaradi."""
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            """
            INSERT INTO confessions (user_id, chat_id, group_message_id, confession_number, text_content, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, chat_id, group_message_id, confession_number, text_content, _now_str()),
        )
        await db.commit()
        return cursor.lastrowid


async def vote_confession(confession_id: int, voter_id: int, vote_type: str) -> dict:
    """Iqrornomaga reaksiya bildiradi (like yoki dislike)."""
    async with aiosqlite.connect(DB_NAME) as db:
        try:
            await db.execute(
                "INSERT INTO confession_votes (confession_id, voter_id, vote_type) VALUES (?, ?, ?)",
                (confession_id, voter_id, vote_type),
            )
            column = "likes" if vote_type == "like" else "dislikes"
            await db.execute(
                f"UPDATE confessions SET {column} = {column} + 1 WHERE id = ?", (confession_id,)
            )
            await db.commit()
            status = "ok"
        except aiosqlite.IntegrityError:
            status = "already_voted"

        cursor = await db.execute(
            "SELECT likes, dislikes FROM confessions WHERE id = ?", (confession_id,)
        )
        row = await cursor.fetchone()
        likes = row[0] if row else 0
        dislikes = row[1] if row else 0

        return {"status": status, "likes": likes, "dislikes": dislikes}


# ------------------------------------------------------------------
# Tungi rejim (queued_messages)
# ------------------------------------------------------------------

async def queue_anonymous_message(user_id: int, username: str, full_name: str,
                                  chat_id: int, content_type: str,
                                  text_content: str | None = None,
                                  file_id: str | None = None,
                                  caption: str | None = None) -> None:
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            """
            INSERT INTO queued_messages
                (user_id, username, full_name, chat_id, content_type, text_content, file_id, caption, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, username, full_name, chat_id, content_type, text_content, file_id, caption, _now_str()),
        )
        await db.commit()


async def get_pending_queued_messages() -> list[dict]:
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            """
            SELECT id, user_id, username, full_name, chat_id, content_type, text_content, file_id, caption, created_at
            FROM queued_messages
            WHERE status = 'pending'
            ORDER BY id ASC
            """
        )
        rows = await cursor.fetchall()
        return [
            {
                "id": r[0],
                "user_id": r[1],
                "username": r[2],
                "full_name": r[3],
                "chat_id": r[4],
                "content_type": r[5],
                "text_content": r[6],
                "file_id": r[7],
                "caption": r[8],
                "created_at": r[9],
            }
            for r in rows
        ]


async def mark_queued_message_sent(queue_id: int) -> None:
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "UPDATE queued_messages SET status = 'sent' WHERE id = ?", (queue_id,)
        )
        await db.commit()


# ------------------------------------------------------------------
# Qoidabuzarliklar va vaqtinchalik bloklash
# ------------------------------------------------------------------

async def add_violation(user_id: int, reason: str) -> None:
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT INTO violations (user_id, reason, created_at) VALUES (?, ?, ?)",
            (user_id, reason, _now_str()),
        )
        await db.commit()


async def count_recent_violations(user_id: int, since_minutes: int = 60) -> int:
    since = (datetime.now() - timedelta(minutes=since_minutes)).strftime(_TIME_FMT)
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT COUNT(*) FROM violations WHERE user_id = ? AND created_at >= ?",
            (user_id, since),
        )
        row = await cursor.fetchone()
        return row[0] if row else 0


async def ban_user(user_id: int, minutes: int) -> None:
    banned_until = (datetime.now() + timedelta(minutes=minutes)).strftime(_TIME_FMT)
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            """
            INSERT INTO banned_users (user_id, banned_until) VALUES (?, ?)
            ON CONFLICT(user_id) DO UPDATE SET banned_until = excluded.banned_until
            """,
            (user_id, banned_until),
        )
        await db.commit()


async def get_ban_remaining(user_id: int) -> int | None:
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT banned_until FROM banned_users WHERE user_id = ?", (user_id,)
        )
        row = await cursor.fetchone()
        if not row:
            return None

        banned_until = datetime.strptime(row[0], _TIME_FMT)
        now = datetime.now()

        if now >= banned_until:
            await db.execute("DELETE FROM banned_users WHERE user_id = ?", (user_id,))
            await db.commit()
            return None

        remaining_minutes = int((banned_until - now).total_seconds() // 60) + 1
        return remaining_minutes


# ------------------------------------------------------------------
# Custom va Pending Hazil Sabablar
# ------------------------------------------------------------------

async def add_pending_reason(user_id: int, reason: str) -> int:
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "INSERT INTO pending_reasons (user_id, reason, submitted_at) VALUES (?, ?, ?)",
            (user_id, reason, _now_str()),
        )
        await db.commit()
        return cursor.lastrowid


async def approve_pending_reason(reason_id: int) -> tuple[int, str] | None:
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT user_id, reason FROM pending_reasons WHERE id = ? AND status = 'pending'",
            (reason_id,),
        )
        row = await cursor.fetchone()
        if not row:
            return None

        user_id, reason = row[0], row[1]
        await db.execute(
            "UPDATE pending_reasons SET status = 'approved' WHERE id = ?", (reason_id,)
        )
        await db.execute(
            "INSERT INTO custom_reasons (reason, added_by, added_at) VALUES (?, ?, ?)",
            (reason, user_id, _now_str()),
        )
        await db.commit()
        return user_id, reason


async def reject_pending_reason(reason_id: int) -> tuple[int, str] | None:
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT user_id, reason FROM pending_reasons WHERE id = ? AND status = 'pending'",
            (reason_id,),
        )
        row = await cursor.fetchone()
        if not row:
            return None

        user_id, reason = row[0], row[1]
        await db.execute(
            "UPDATE pending_reasons SET status = 'rejected' WHERE id = ?", (reason_id,)
        )
        await db.commit()
        return user_id, reason


async def get_custom_reasons() -> list[str]:
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute("SELECT reason FROM custom_reasons")
        rows = await cursor.fetchall()
        return [r[0] for r in rows]


# ------------------------------------------------------------------
# Ovoz berish (Poll / Unmask)
# ------------------------------------------------------------------

async def start_anonymous_poll(chat_id: int, group_message_id: int, duration_hours: int = 1) -> bool:
    started_at = datetime.now()
    ends_at = (started_at + timedelta(hours=duration_hours)).strftime(_TIME_FMT)
    async with aiosqlite.connect(DB_NAME) as db:
        try:
            await db.execute(
                """
                INSERT INTO anonymous_polls (chat_id, group_message_id, started_at, ends_at)
                VALUES (?, ?, ?, ?)
                """,
                (chat_id, group_message_id, started_at.strftime(_TIME_FMT), ends_at),
            )
            await db.commit()
            return True
        except aiosqlite.IntegrityError:
            return False


async def record_poll_vote(chat_id: int, group_message_id: int, voter_id: int, guessed_name: str) -> str:
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "SELECT is_finished, ends_at FROM anonymous_polls WHERE chat_id = ? AND group_message_id = ?",
            (chat_id, group_message_id),
        )
        poll = await cursor.fetchone()
        if not poll:
            await start_anonymous_poll(chat_id, group_message_id, 1)
        elif poll[0] == 1 or datetime.now() >= datetime.strptime(poll[1], _TIME_FMT):
            return "finished"

        try:
            await db.execute(
                """
                INSERT INTO poll_votes (chat_id, group_message_id, voter_id, guessed_name, voted_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (chat_id, group_message_id, voter_id, guessed_name, _now_str()),
            )
            await db.commit()
            return "ok"
        except aiosqlite.IntegrityError:
            return "already_voted"


async def get_poll_votes(chat_id: int, group_message_id: int) -> dict:
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            """
            SELECT guessed_name, COUNT(*) as cnt
            FROM poll_votes
            WHERE chat_id = ? AND group_message_id = ?
            GROUP BY guessed_name
            ORDER BY cnt DESC
            """,
            (chat_id, group_message_id),
        )
        rows = await cursor.fetchall()

        cursor_tot = await db.execute(
            "SELECT COUNT(*) FROM poll_votes WHERE chat_id = ? AND group_message_id = ?",
            (chat_id, group_message_id),
        )
        total_votes = (await cursor_tot.fetchone())[0]

        return {
            "total_votes": total_votes,
            "results": [{"name": r[0], "count": r[1]} for r in rows],
        }


async def mark_poll_finished(chat_id: int, group_message_id: int) -> None:
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "UPDATE anonymous_polls SET is_finished = 1 WHERE chat_id = ? AND group_message_id = ?",
            (chat_id, group_message_id),
        )
        await db.commit()


# ------------------------------------------------------------------
# Admin statistikasi
# ------------------------------------------------------------------

async def get_stats() -> dict:
    since_24h = (datetime.now() - timedelta(hours=24)).strftime(_TIME_FMT)

    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute("SELECT COUNT(*) FROM anonymous_messages")
        total_messages = (await cursor.fetchone())[0]

        cursor = await db.execute(
            "SELECT COUNT(*) FROM anonymous_messages WHERE sent_at >= ?", (since_24h,)
        )
        messages_24h = (await cursor.fetchone())[0]

        cursor = await db.execute("SELECT COUNT(*) FROM violations")
        total_violations = (await cursor.fetchone())[0]

        cursor = await db.execute(
            "SELECT COUNT(*) FROM violations WHERE created_at >= ?", (since_24h,)
        )
        violations_24h = (await cursor.fetchone())[0]

        cursor = await db.execute("SELECT COUNT(*) FROM banned_users")
        currently_banned = (await cursor.fetchone())[0]

        cursor = await db.execute("SELECT COUNT(*) FROM groups")
        total_groups = (await cursor.fetchone())[0]

        cursor = await db.execute("SELECT COUNT(*) FROM custom_reasons")
        total_custom_reasons = (await cursor.fetchone())[0]

        cursor = await db.execute("SELECT COUNT(*) FROM queued_messages WHERE status = 'pending'")
        queued_pending = (await cursor.fetchone())[0]

        cursor = await db.execute("SELECT COUNT(*) FROM confessions")
        total_confessions = (await cursor.fetchone())[0]

    return {
        "total_messages": total_messages,
        "messages_24h": messages_24h,
        "total_violations": total_violations,
        "violations_24h": violations_24h,
        "currently_banned": currently_banned,
        "total_groups": total_groups,
        "total_custom_reasons": total_custom_reasons,
        "queued_pending": queued_pending,
        "total_confessions": total_confessions,
    }
