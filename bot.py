import os
import sqlite3
import re
from collections import Counter
from datetime import datetime, timezone, timedelta

MSK = timezone(timedelta(hours=3))

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

load_dotenv()
TOKEN = os.environ.get("BOT_TOKEN", "")
DB_PATH = "chat.db"

STOP_WORDS = {
    "и", "в", "не", "на", "я", "что", "он", "с", "это", "как", "а", "то",
    "все", "она", "так", "его", "но", "да", "ты", "к", "у", "же", "вы",
    "за", "бы", "по", "только", "ее", "мне", "было", "вот", "от", "меня",
    "еще", "нет", "о", "из", "ему", "теперь", "когда", "даже", "ну", "вдруг",
    "ли", "если", "уже", "или", "ни", "быть", "был", "него", "до", "вас",
    "нибудь", "опять", "уж", "вам", "ведь", "там", "потом", "себя", "ничего",
    "ей", "может", "они", "тут", "где", "есть", "надо", "ней", "для", "мы",
    "тебя", "их", "чем", "была", "сам", "чтоб", "без", "будто", "человек",
    "чего", "раз", "тоже", "себе", "под", "будет", "ж", "тогда", "кто",
    "этот", "того", "потому", "этого", "какой", "совсем", "ним", "здесь",
    "этом", "один", "почти", "мой", "тем", "чтобы", "нее", "сейчас", "были",
    "куда", "зачем", "всех", "никогда", "можно", "при", "наконец", "два",
    "об", "другой", "хоть", "после", "над", "больше", "тот", "через",
    "эти", "нас", "про", "всего", "них", "какая", "много", "разве", "три",
    "эту", "моя", "впрочем", "хорошо", "свою", "этой", "перед", "иногда",
    "лучше", "чуть", "том", "нельзя", "такой", "им", "более", "всегда",
    "конечно", "всю", "между", "the", "a", "an", "is", "it", "in", "of",
    "to", "and", "that", "was", "for", "on", "are", "with", "he", "she",
    "i", "you", "me", "my", "we", "they", "be", "at", "this", "have",
    "from", "or", "but", "not", "what", "all", "were", "when", "your",
    "can", "said", "there", "use", "an", "each", "which", "do", "how",
    "their", "if", "will", "up", "about", "out", "who", "get", "go",
}


def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            username TEXT,
            first_name TEXT,
            text TEXT,
            msg_type TEXT DEFAULT 'text',
            timestamp INTEGER NOT NULL
        )
    """)
    conn.commit()
    conn.close()


def save_message(chat_id, user_id, username, first_name, text, msg_type, timestamp):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        "INSERT INTO messages (chat_id, user_id, username, first_name, text, msg_type, timestamp) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (chat_id, user_id, username, first_name, text, msg_type, timestamp),
    )
    conn.commit()
    conn.close()


def get_display_name(username, first_name):
    if first_name:
        return first_name
    if username:
        return f"@{username}"
    return "Unknown"


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg or not msg.from_user:
        return

    user = msg.from_user
    timestamp = int(msg.date.timestamp())

    if msg.text:
        msg_type = "text"
        text = msg.text
    elif msg.sticker:
        msg_type = "sticker"
        text = msg.sticker.emoji or ""
    elif msg.photo:
        msg_type = "photo"
        text = msg.caption or ""
    elif msg.video:
        msg_type = "video"
        text = msg.caption or ""
    elif msg.voice:
        msg_type = "voice"
        text = ""
    elif msg.audio:
        msg_type = "audio"
        text = msg.caption or ""
    elif msg.document:
        msg_type = "document"
        text = msg.caption or ""
    elif msg.animation:
        msg_type = "gif"
        text = ""
    elif msg.video_note:
        msg_type = "video_note"
        text = ""
    else:
        msg_type = "other"
        text = ""

    save_message(
        chat_id=msg.chat_id,
        user_id=user.id,
        username=user.username,
        first_name=user.first_name,
        text=text,
        msg_type=msg_type,
        timestamp=timestamp,
    )


async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("SELECT COUNT(*) FROM messages WHERE chat_id = ?", (chat_id,))
    total = c.fetchone()[0]

    if total == 0:
        await update.message.reply_text("Пока нет данных. Пообщайтесь немного!")
        conn.close()
        return

    c.execute(
        "SELECT user_id, username, first_name, COUNT(*) as cnt FROM messages WHERE chat_id = ? GROUP BY user_id ORDER BY cnt DESC",
        (chat_id,),
    )
    by_user = c.fetchall()

    c.execute(
        "SELECT MIN(timestamp), MAX(timestamp) FROM messages WHERE chat_id = ?",
        (chat_id,),
    )
    min_ts, max_ts = c.fetchone()
    first_date = datetime.fromtimestamp(min_ts).strftime("%d.%m.%Y")
    last_date = datetime.fromtimestamp(max_ts).strftime("%d.%m.%Y")

    c.execute(
        "SELECT COUNT(*) FROM messages WHERE chat_id = ? AND msg_type = 'text'",
        (chat_id,),
    )
    text_count = c.fetchone()[0]

    c.execute(
        "SELECT COUNT(*) FROM messages WHERE chat_id = ? AND msg_type = 'sticker'",
        (chat_id,),
    )
    sticker_count = c.fetchone()[0]

    c.execute(
        "SELECT COUNT(*) FROM messages WHERE chat_id = ? AND msg_type = 'photo'",
        (chat_id,),
    )
    photo_count = c.fetchone()[0]

    c.execute(
        "SELECT COUNT(*) FROM messages WHERE chat_id = ? AND msg_type = 'video'",
        (chat_id,),
    )
    video_count = c.fetchone()[0]

    c.execute(
        "SELECT COUNT(*) FROM messages WHERE chat_id = ? AND msg_type IN ('voice', 'video_note')",
        (chat_id,),
    )
    voice_count = c.fetchone()[0]

    c.execute(
        "SELECT COUNT(*) FROM messages WHERE chat_id = ? AND msg_type = 'gif'",
        (chat_id,),
    )
    gif_count = c.fetchone()[0]

    c.execute(
        "SELECT text FROM messages WHERE chat_id = ? AND msg_type = 'text' AND text != ''",
        (chat_id,),
    )
    all_texts = [row[0] for row in c.fetchall()]

    total_chars = sum(len(t) for t in all_texts)
    avg_len = round(total_chars / text_count) if text_count > 0 else 0

    conn.close()

    lines = [
        f"Статистика чата",
        f"Период: {first_date} — {last_date}",
        f"",
        f"Всего сообщений: {total}",
        f"  Текст: {text_count}",
        f"  Фото: {photo_count}",
        f"  Видео: {video_count}",
        f"  Стикеры: {sticker_count}",
        f"  Войсы/кружки: {voice_count}",
        f"  GIF: {gif_count}",
        f"",
        f"Средняя длина сообщения: {avg_len} симв.",
        f"",
        f"Сообщений по участникам:",
    ]

    for uid, uname, fname, cnt in by_user:
        name = get_display_name(uname, fname)
        pct = round(cnt / total * 100)
        bar = "█" * (pct // 5) + "░" * (20 - pct // 5)
        lines.append(f"  {name}: {cnt} ({pct}%)")
        lines.append(f"  {bar}")

    await update.message.reply_text("\n".join(lines))


async def top_words(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute(
        "SELECT user_id, username, first_name, text FROM messages WHERE chat_id = ? AND msg_type = 'text' AND text != ''",
        (chat_id,),
    )
    rows = c.fetchall()
    conn.close()

    if not rows:
        await update.message.reply_text("Пока нет текстовых сообщений.")
        return

    word_pattern = re.compile(r"[а-яёa-z]{3,}", re.IGNORECASE)

    user_words = {}
    all_words = Counter()

    for uid, uname, fname, text in rows:
        words = [w.lower() for w in word_pattern.findall(text) if w.lower() not in STOP_WORDS]
        all_words.update(words)
        if uid not in user_words:
            user_words[uid] = {"name": get_display_name(uname, fname), "counter": Counter()}
        user_words[uid]["counter"].update(words)

    lines = ["Топ-10 слов в чате:"]
    for word, cnt in all_words.most_common(10):
        lines.append(f"  {word} — {cnt} раз")

    lines.append("")
    for uid, data in user_words.items():
        top3 = data["counter"].most_common(3)
        if top3:
            words_str = ", ".join(f"{w}({cnt})" for w, cnt in top3)
            lines.append(f"{data['name']}: {words_str}")

    await update.message.reply_text("\n".join(lines))


async def activity(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute(
        "SELECT timestamp FROM messages WHERE chat_id = ?",
        (chat_id,),
    )
    rows = c.fetchall()
    conn.close()

    if not rows:
        await update.message.reply_text("Пока нет данных.")
        return

    hours = Counter()
    weekdays = Counter()
    weekday_names = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]

    for (ts,) in rows:
        dt = datetime.fromtimestamp(ts, tz=MSK)
        hours[dt.hour] += 1
        weekdays[dt.weekday()] += 1

    lines = ["Активность по часам (МСК):"]
    max_h = max(hours.values()) if hours else 1
    for h in range(24):
        cnt = hours.get(h, 0)
        bar_len = round(cnt / max_h * 15)
        bar = "█" * bar_len
        lines.append(f"  {h:02d}:00 {bar} {cnt}")

    lines.append("")
    lines.append("Активность по дням недели:")
    max_d = max(weekdays.values()) if weekdays else 1
    for i, name in enumerate(weekday_names):
        cnt = weekdays.get(i, 0)
        bar_len = round(cnt / max_d * 15)
        bar = "█" * bar_len
        lines.append(f"  {name} {bar} {cnt}")

    await update.message.reply_text("\n".join(lines))


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Я слежу за статистикой чата.\n\n"
        "Команды:\n"
        "/stats — общая статистика\n"
        "/top — топ слов\n"
        "/activity — активность по времени"
    )


def main():
    if not TOKEN:
        print("Укажи токен в переменной окружения BOT_TOKEN")
        return

    init_db()
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("top", top_words))
    app.add_handler(CommandHandler("activity", activity))
    app.add_handler(
        MessageHandler(filters.ALL & ~filters.COMMAND, handle_message)
    )

    print("Бот запущен...")
    app.run_polling()


if __name__ == "__main__":
    main()
