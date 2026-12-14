import asyncio, json, os, re
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, ChatMemberUpdated
from aiogram.filters import ChatMemberUpdatedFilter, JOIN_TRANSITION

TOKEN = os.getenv("BOT_TOKEN") # token dari BotFather
bot = Bot(token=TOKEN)
dp = Dispatcher()

DB_FILE = "data.json"
def load():
    if os.path.exists(DB_FILE):
        return json.load(open(DB_FILE))
    return {}
def save(data):
    json.dump(data, open(DB_FILE, "w"))

db = load() # { "chat_id:user_id": {"deadline": "...", "count": 0, "name": "..."} }

LINK_REGEX = re.compile(r"(https?://|www\.|t\.me/|bit\.ly|\.com|\.net|\.org)", re.IGNORECASE)

async def is_admin(chat_id, user_id):
    member = await bot.get_chat_member(chat_id, user_id)
    return member.status in ["administrator", "creator"]

# 1. Member baru masuk
@dp.chat_member(ChatMemberUpdatedFilter(JOIN_TRANSITION))
async def member_baru(event: ChatMemberUpdated):
    user = event.new_chat_member.user
    if user.is_bot: return
    key = f"{event.chat.id}:{user.id}"
    deadline = datetime.now() + timedelta(days=2)
    db[key] = {"deadline": deadline.isoformat(), "count": 0, "name": user.full_name}
    save(db)
    await bot.send_message(event.chat.id,
        f"Halo {user.mention_html()} selamat datang!\n\n"
        f"⚠️ WAJIB kirim <b>5 video</b> dalam <b>2 hari</b>.\n"
        f"Video kamu sekarang: <b>0/5</b>\n"
        f"Deadline: {deadline.strftime('%d %b %H:%M')}\n\n"
        f"Kalau lewat deadline belum 5, kamu akan di-kick otomatis.\n"
        f"Dilarang kirim link apapun!",
        parse_mode="HTML")

# 2 & 3. Cek pesan: filter link + hitung video
@dp.message()
async def cek_pesan(message: Message):
    if message.chat.type not in ["group", "supergroup"]: return
    user = message.from_user
    if await is_admin(message.chat.id, user.id): return

    text = message.text or message.caption or ""
    # Filter link
    if LINK_REGEX.search(text):
        await message.delete()
        warn = await message.answer(f"{user.mention_html()} dilarang kirim link! Pesan dihapus.", parse_mode="HTML")
        await asyncio.sleep(5)
        await warn.delete()
        return

    # Hitung video
    if message.video or message.video_note or (message.document and message.document.mime_type and message.document.mime_type.startswith("video")):
        key = f"{message.chat.id}:{user.id}"
        if key in db:
            db[key]["count"] += 1
            count = db[key]["count"]
            save(db)
            if count >= 5:
                del db[key]; save(db)
                await message.reply(f"✅ Mantap {user.full_name}! Kamu sudah kirim 5/5 video. Kamu LULUS dan jadi member tetap.")
            else:
                await message.reply(f"Video diterima ✅\n{user.full_name}: {count}/5 video. Kurang {5-count} lagi.")

# 4. Cek auto-kick tiap 1 jam
async def cek_kick():
    while True:
        await asyncio.sleep(3600) # 1 jam
        now = datetime.now()
        for key in list(db.keys()):
            if now > datetime.fromisoformat(db[key]["deadline"]) and db[key]["count"] < 5:
                chat_id, user_id = map(int, key.split(":"))
                try:
                    await bot.ban_chat_member(chat_id, user_id)
                    await bot.unban_chat_member(chat_id, user_id) # biar bisa join lagi nanti
                    await bot.send_message(chat_id, f"🚫 {db[key]['name']} di-kick otomatis karena dalam 2 hari cuma kirim {db[key]['count']}/5 video.")
                except: pass
                del db[key]; save(db)

async def main():
    asyncio.create_task(cek_kick())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
