import os
import re
import io
import time
import asyncio
import hashlib
import base64
import logging
from datetime import datetime, timezone, timedelta
from urllib.parse import quote, urlparse

import aiohttp
import psutil
from pyrogram import Client, filters
from pyrogram.enums import ChatType, ChatMemberStatus, ChatAction
from pyrogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ChatMemberUpdated,
    ChatPermissions,
)
from pyrogram.errors import RPCError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

# ================= CONFIG & SECRETS =================
API_ID = int(os.environ.get("API_ID", "0"))
API_HASH = os.environ.get("API_HASH", "")
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
OWNER_ID = int(os.environ.get("OWNER_ID", "0"))

SUPUN_API_KEY = os.environ.get(
    "SUPUN_API_KEY", "Supun_023663711c1fc945865531d62139d6c3"
)
API_BASE = "https://supunofc.site"

# Logos
MENU_LOGO = "https://tmpfiles.org/dl/wPAA3onw5ari/zara_file.jpg"
PING_LOGO = "https://litter.catbox.moe/x5aypw.jpg"
ALIVE_LOGO = "https://file.dnuz.top/s8kixg.jpg"

# Sri Lanka Time (+05:30)
SL_TZ = timezone(timedelta(hours=5, minutes=30))
START_TIME = time.time()

# Memory States
BOT_OWNER_ID = OWNER_ID
KNOWN_OWNERS = {OWNER_ID} if OWNER_ID else set()
RECENT_JOINERS = {}
USER_COUNTRY_OVERRIDE = {}
GROUP_LOCKS = {}  # { chat_id: bool }
GROUP_ANTILINK = {}  # { chat_id: bool }
USER_WARNS = {}  # { (chat_id, user_id): int }
AI_CHAT_HISTORY = {}  # { user_id: list[str] }

DC_REGIONS = {
    1: "🇺🇸 USA / Miami (DC1)",
    2: "🇳🇱 Netherlands / Amsterdam (DC2)",
    3: "🇺🇸 USA / Miami (DC3)",
    4: "🇳🇱 Netherlands / Amsterdam (DC4)",
    5: "🇸🇬 Singapore (DC5)",
}

PHONE_PREFIX_COUNTRIES = {
    "94": "🇱🇰 Sri Lanka",
    "91": "🇮🇳 India",
    "1": "🇺🇸 United States / Canada",
    "44": "🇬🇧 United Kingdom",
    "65": "🇸🇬 Singapore",
    "971": "🇦🇪 United Arab Emirates",
    "966": "🇸🇦 Saudi Arabia",
    "81": "🇯🇵 Japan",
    "49": "🇩🇪 Germany",
    "61": "🇦🇺 Australia",
}

app = Client(
    "dtz_telegram_assistant",
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN,
    in_memory=True,
)


# ================= HELPER FUNCTIONS =================
def is_owner(user_id: int | None) -> bool:
    if not user_id:
        return False
    return user_id == BOT_OWNER_ID or user_id in KNOWN_OWNERS


def get_time_info() -> tuple[str, str]:
    now = datetime.now(SL_TZ)
    time_str = now.strftime("%I:%M:%S %p (%Y-%m-%d)")
    hour = now.hour
    if 5 <= hour < 12:
        period = "🌅 උදෑසන (Morning)"
    elif 12 <= hour < 17:
        period = "☀️ දහවල් (Afternoon)"
    elif 17 <= hour < 20:
        period = "🌇 සවස (Evening)"
    else:
        period = "🌙 රෑ (Night)"
    return time_str, period


def detect_country(user) -> str:
    if not user:
        return "🌐 Unknown"
    if user.id in USER_COUNTRY_OVERRIDE:
        return USER_COUNTRY_OVERRIDE[user.id]
    phone = getattr(user, "phone_number", None)
    if phone:
        digits = re.sub(r"\D", "", str(phone))
        for prefix in sorted(PHONE_PREFIX_COUNTRIES.keys(), key=len, reverse=True):
            if digits.startswith(prefix):
                return PHONE_PREFIX_COUNTRIES[prefix]
    dc = getattr(user, "dc_id", None)
    if dc in DC_REGIONS:
        return f"{DC_REGIONS[dc]} [Est.]"
    lang = (getattr(user, "language_code", None) or "").lower()
    if lang.startswith("si"):
        return "🇱🇰 Sri Lanka [Lang Est.]"
    if lang.startswith("ta"):
        return "🇱🇰/🇮🇳 Tamil Region [Est.]"
    return "🌐 Unknown / Hidden"


def get_uptime() -> str:
    elapsed = int(time.time() - START_TIME)
    days, rem = divmod(elapsed, 86400)
    hours, rem = divmod(rem, 3600)
    mins, secs = divmod(rem, 60)
    if days > 0:
        return f"{days}d {hours}h {mins}m {secs}s"
    return f"{hours}h {mins}m {secs}s"


async def send_photo_or_text(
    client: Client,
    chat_id: int,
    photo_url: str,
    caption: str,
    reply_to_message_id: int | None = None,
    reply_markup: InlineKeyboardMarkup | None = None,
):
    try:
        return await client.send_photo(
            chat_id=chat_id,
            photo=photo_url,
            caption=caption,
            reply_to_message_id=reply_to_message_id,
            reply_markup=reply_markup,
        )
    except Exception:
        return await client.send_message(
            chat_id=chat_id,
            text=caption,
            reply_to_message_id=reply_to_message_id,
            reply_markup=reply_markup,
        )


async def hacker_loader(message: Message, label: str = "DTZ KERNEL"):
    loader = await message.reply_text(
        f"```text\n[▓░░░░░░░░░] 15% {label}...\n```"
    )
    await asyncio.sleep(0.25)
    await loader.edit_text(
        f"```text\n[▓▓▓▓▓░░░░░] 55% Executing Payload...\n```"
    )
    await asyncio.sleep(0.25)
    await loader.edit_text(
        f"```text\n[▓▓▓▓▓▓▓▓▓▓] 100% Stream Established // DTZ\n```"
    )
    return loader


async def api_get(path: str, params: dict):
    q = dict(params)
    q["apikey"] = SUPUN_API_KEY
    url = f"{API_BASE}{path}"
    timeout = aiohttp.ClientTimeout(total=90)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(url, params=q) as resp:
            content_type = (resp.headers.get("Content-Type") or "").lower()
            raw = await resp.read()
            if "application/json" in content_type:
                try:
                    import json
                    return {"kind": "json", "status": resp.status, "data": json.loads(raw.decode("utf-8", errors="replace"))}
                except Exception:
                    return {"kind": "text", "status": resp.status, "data": raw.decode("utf-8", errors="replace")}
            if any(t in content_type for t in ("image/", "video/", "audio/", "application/octet-stream", "application/zip", "application/pdf")):
                ext = ".bin"
                if "jpeg" in content_type or "jpg" in content_type:
                    ext = ".jpg"
                elif "png" in content_type:
                    ext = ".png"
                elif "webp" in content_type:
                    ext = ".webp"
                elif "mp4" in content_type:
                    ext = ".mp4"
                elif "mpeg" in content_type or "mp3" in content_type:
                    ext = ".mp3"
                elif "ogg" in content_type:
                    ext = ".ogg"
                elif "html" in content_type:
                    ext = ".html"
                return {"kind": "bytes", "status": resp.status, "data": raw, "ext": ext}
            text = raw.decode("utf-8", errors="replace")
            if text.strip().startswith("{") or text.strip().startswith("["):
                try:
                    import json
                    return {"kind": "json", "status": resp.status, "data": json.loads(text)}
                except Exception:
                    pass
            return {"kind": "text", "status": resp.status, "data": text}


def extract_urls(obj, found=None):
    if found is None:
        found = []
    if isinstance(obj, str):
        for m in re.findall(r"https?://[^\s\"'<>)}\]]+", obj):
            if m not in found:
                found.append(m)
    elif isinstance(obj, dict):
        priority_keys = ("url", "download_url", "dl_url", "video", "audio", "mp3", "mp4", "image", "thumbnail", "thumb", "link", "file")
        for k in priority_keys:
            if k in obj and obj[k]:
                extract_urls(obj[k], found)
        for v in obj.values():
            extract_urls(v, found)
    elif isinstance(obj, list):
        for item in obj:
            extract_urls(item, found)
    return found


def extract_ai_reply(data) -> str:
    if isinstance(data, str):
        return data.strip()
    if isinstance(data, dict):
        for k in ("response", "reply", "answer", "result", "message", "text", "output", "content", "data"):
            val = data.get(k)
            if isinstance(val, str) and val.strip():
                return val.strip()
            if isinstance(val, dict):
                nested = extract_ai_reply(val)
                if nested and not nested.startswith("{"):
                    return nested
    import json
    return json.dumps(data, indent=2, ensure_ascii=False)[:3500]


async def send_smart_media_or_json(client: Client, chat_id: int, reply_to_id: int, title: str, api_res: dict):
    if api_res["kind"] == "bytes":
        raw = api_res["data"]
        ext = api_res.get("ext", ".bin")
        bio = io.BytesIO(raw)
        bio.name = f"dtz_output{ext}"
        caption = f"⚡ **{title}**\n🛠 **Dev Team:** 𝗯𝗼𝘁 𝗗𝗲𝘃𝗲𝗹𝗼𝗽𝗲𝗿 𝗧𝗲𝗮𝗺 𝗗𝗥𝗔𝗞 𝗧𝗘𝗖𝗛 𝗭𝗢𝗡𝗘 ( 𝗗𝗧𝗭 )"
        if ext in (".jpg", ".png", ".webp"):
            await client.send_photo(chat_id, photo=bio, caption=caption, reply_to_message_id=reply_to_id)
        elif ext == ".mp4":
            await client.send_video(chat_id, video=bio, caption=caption, reply_to_message_id=reply_to_id)
        elif ext in (".mp3", ".ogg"):
            await client.send_audio(chat_id, audio=bio, caption=caption, reply_to_message_id=reply_to_id)
        else:
            await client.send_document(chat_id, document=bio, caption=caption, reply_to_message_id=reply_to_id)
        return

    payload = api_res["data"]
    urls = extract_urls(payload)
    media_sent = False

    # Try direct media download if a media URL is present
    for u in urls[:6]:
        clean_u = u.rstrip("\\")
        lower_u = clean_u.lower()
        try:
            if any(lower_u.endswith(e) for e in (".mp4", ".mov", ".mkv", ".webm")):
                await client.send_video(
                    chat_id,
                    video=clean_u,
                    caption=f"🎬 **{title}**\n🛠 **Dev Team:** 𝗯𝗼𝘁 𝗗𝗲𝘃𝗲𝗹𝗼𝗽𝗲𝗿 𝗧𝗲𝗮𝗺 𝗗𝗥𝗔𝗞 𝗧𝗘𝗖𝗛 𝗭𝗢𝗡𝗘 ( 𝗗𝗧𝗭 )",
                    reply_to_message_id=reply_to_id,
                )
                media_sent = True
                break
            if any(lower_u.endswith(e) for e in (".mp3", ".m4a", ".wav", ".ogg")):
                await client.send_audio(
                    chat_id,
                    audio=clean_u,
                    caption=f"🎵 **{title}**\n🛠 **Dev Team:** 𝗯𝗼𝘁 𝗗𝗲𝘃𝗲𝗹𝗼𝗽𝗲𝗿 𝗧𝗲𝗮𝗺 𝗗𝗥𝗔𝗞 𝗧𝗘𝗖𝗛 𝗭𝗢𝗡𝗘 ( 𝗗𝗧𝗭 )",
                    reply_to_message_id=reply_to_id,
                )
                media_sent = True
                break
            if any(lower_u.endswith(e) for e in (".jpg", ".jpeg", ".png", ".webp")):
                await client.send_photo(
                    chat_id,
                    photo=clean_u,
                    caption=f"🖼 **{title}**\n🛠 **Dev Team:** 𝗯𝗼𝘁 𝗗𝗲𝘃𝗲𝗹𝗼𝗽𝗲𝗿 𝗧𝗲𝗮𝗺 𝗗𝗥𝗔𝗞 𝗧𝗘𝗖𝗛 𝗭𝗢𝗡𝗘 ( 𝗗𝗧𝗭 )",
                    reply_to_message_id=reply_to_id,
                )
                media_sent = True
                break
        except Exception:
            continue

    import json
    pretty = json.dumps(payload, indent=2, ensure_ascii=False) if isinstance(payload, (dict, list)) else str(payload)
    links_block = ""
    if urls:
        links_block = "\n🔗 **Extracted Links:**\n" + "\n".join(f"• {x}" for x in urls[:8])

    if not media_sent:
        snippet = pretty[:2400]
        await client.send_message(
            chat_id,
            f"```text\n[{title.upper()}] RESPONSE\n```\n{links_block}\n\n```json\n{snippet}\n```",
            reply_to_message_id=reply_to_id,
        )
    elif links_block:
        await client.send_message(
            chat_id,
            f"📌 **{title} — Links:**{links_block}",
            reply_to_message_id=reply_to_id,
        )


# ================= MENU & CORE COMMANDS =================
def menu_buttons() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("📥 Downloaders", callback_data="cat_dl"),
            InlineKeyboardButton("🤖 AI & Coding", callback_data="cat_ai"),
        ],
        [
            InlineKeyboardButton("🔄 Convert & Media", callback_data="cat_conv"),
            InlineKeyboardButton("🎌 Anime & Movie", callback_data="cat_娱乐"),
        ],
        [
            InlineKeyboardButton("🛡 Hack & Group", callback_data="cat_hack"),
            InlineKeyboardButton("⚡ Ping / Alive", callback_data="cat_sys"),
        ],
    ])


def build_menu_caption(user, chat) -> str:
    time_str, period = get_time_info()
    country = detect_country(user)
    full_name = user.first_name + (f" {user.last_name}" if user.last_name else "")
    username = f"@{user.username}" if user.username else "None"
    role_badge = "👑 BOT OWNER" if is_owner(user.id) else "OPERATOR"
    chat_title = chat.title if chat.type != ChatType.PRIVATE else "Private Inbox"

    return (
        "```text\n"
        "[DTZ//SYS] ACCESS GRANTED // TERMINAL READY\n"
        "==========================================\n"
        "BOT     : 𝗗𝗧𝗭 𝗧𝗲𝗹𝗲𝗴𝗿𝗮𝗺 𝗔𝘀𝘀𝗶𝘀𝘁𝗮𝗻𝘁\n"
        "DEV TEAM: 𝗯𝗼𝘁 𝗗𝗲𝘃𝗲𝗹𝗼𝗽𝗲𝗿 𝗧𝗲𝗮𝗺 𝗗𝗥𝗔𝗞 𝗧𝗘𝗖𝗛 𝗭𝗢𝗡𝗘 ( 𝗗𝗧𝗭 )\n"
        "```\n"
        f"👤 **User:** `{full_name}` ({role_badge})\n"
        f"🆔 **ID:** `{user.id}` | **Username:** {username}\n"
        f"🌍 **Country/Region:** {country}\n"
        f"🕒 **Time:** `{time_str}` — **{period}**\n"
        f"📍 **Location:** `{chat_title}`\n\n"
        "⚡ **QUICK COMMANDS:**\n"
        "• `/menu` • `/ping` • `/alive` • `/ghelp` • `/owner`\n"
        "• `/ai` • `/gpt` • `/nova` • `/darkgpt` • `/webprompt`\n"
        "• `/ig` • `/yt` • `/ytmp3` • `/ytmp4` • `/tt` • `/fb` • `/gdrive` • `/mediafire`\n"
        "• `/voice` • `/logo` • `/ss` • `/clone` • `/short` • `/anime` • `/movie`"
    )


@app.on_message(filters.command("start"))
async def start_cmd(client: Client, message: Message):
    user = message.from_user
    if not user:
        return
    if BOT_OWNER_ID == 0 and message.chat.type == ChatType.PRIVATE:
        KNOWN_OWNERS.add(user.id)
    time_str, period = get_time_info()
    role = "👑 OWNER VERIFIED" if is_owner(user.id) else "🟢 ACTIVE USER"
    await message.reply_text(
        "```text\n"
        "BOOTING 𝗗𝗧𝗭 𝗧𝗲𝗹𝗲𝗴𝗿𝗮𝗺 𝗔𝘀𝘀𝗶𝘀𝘁𝗮𝗻𝘁...\n"
        "TEAM: 𝗯𝗼𝘁 𝗗𝗲𝘃𝗲𝗹𝗼𝗽𝗲𝗿 𝗧𝗲𝗮𝗺 𝗗𝗥𝗔𝗞 𝗧𝗘𝗖𝗛 𝗭𝗢𝗡𝗘 ( 𝗗𝗧𝗭 )\n"
        "```\n"
        f"👋 ආයුබෝවන් **{user.first_name}**! (`{role}`)\n"
        f"🕒 **Time:** `{time_str}` ({period})\n"
        "මෙනූ එක බලන්න `/menu` ටයිප් කරන්න.",
        reply_markup=menu_buttons(),
    )


@app.on_message(filters.command("owner"))
async def owner_cmd(client: Client, message: Message):
    user = message.from_user
    if not user:
        return
    if BOT_OWNER_ID != 0:
        if user.id == BOT_OWNER_ID:
            KNOWN_OWNERS.add(user.id)
            await message.reply_text(
                f"👑 **Bot Owner Confirmed:** **{user.first_name}** (`{user.id}`)\nOwner memory active!"
            )
        else:
            await message.reply_text(f"👑 **Bot Owner ID:** `{BOT_OWNER_ID}`")
    else:
        KNOWN_OWNERS.add(user.id)
        await message.reply_text(
            f"👑 **Owner Saved in Memory:** **{user.first_name}** (`{user.id}`)"
        )


@app.on_message(filters.command("setcountry"))
async def setcountry_cmd(client: Client, message: Message):
    user = message.from_user
    if not user:
        return
    if len(message.command) < 2:
        return await message.reply_text(f"🌍 දැනට රට: **{detect_country(user)}**\nභාවිතය: `/setcountry 🇱🇰 Sri Lanka`")
    val = message.text.split(None, 1)[1].strip()
    USER_COUNTRY_OVERRIDE[user.id] = val
    await message.reply_text(f"✅ ඔබේ රට **{val}** ලෙස සටහන් කළා!")


@app.on_message(filters.command("menu"))
async def menu_cmd(client: Client, message: Message):
    user = message.from_user
    if not user:
        return
    loader = await message.reply_text("```text\n[▓░░░░░░░░░] 10% Decrypting DTZ Menu...\n```")
    await asyncio.sleep(0.3)
    await loader.edit_text("```text\n[▓▓▓▓▓▓░░░░] 65% Loading 𝗗𝗧𝗭 𝗧𝗲𝗹𝗲𝗴𝗿𝗮𝗺 𝗔𝘀𝘀𝗶𝘀𝘁𝗮𝗻𝘁...\n```")
    await asyncio.sleep(0.3)
    await loader.edit_text("```text\n[▓▓▓▓▓▓▓▓▓▓] 100% Access Granted // 𝗗𝗧𝗭\n```")
    await asyncio.sleep(0.15)
    try:
        await loader.delete()
    except RPCError:
        pass

    await send_photo_or_text(
        client=client,
        chat_id=message.chat.id,
        photo_url=MENU_LOGO,
        caption=build_menu_caption(user, message.chat),
        reply_to_message_id=message.id,
        reply_markup=menu_buttons(),
    )


@app.on_message(filters.command("ping"))
async def ping_cmd(client: Client, message: Message):
    user = message.from_user
    time_str, period = get_time_info()
    t0 = time.perf_counter()
    loader = await message.reply_text("```text\n[PING//SCAN] Pinging DTZ Node...\n[████░░░░░░] 40%\n```")
    await asyncio.sleep(0.2)
    await loader.edit_text("```text\n[PING//SYNC] Verifying RTT...\n[████████░░] 80%\n```")
    await asyncio.sleep(0.2)
    ms = round((time.perf_counter() - t0) * 1000, 2)
    try:
        await loader.delete()
    except RPCError:
        pass

    caption = (
        "```text\n"
        "[PONG//ONLINE] LATENCY DIAGNOSTIC COMPLETE\n"
        "========================================\n"
        f"PING   : {ms} ms\n"
        f"UPTIME : {get_uptime()}\n"
        "ENGINE : Pyrogram MTProto // DTZ-CORE\n"
        "```\n"
        "🤖 **Bot:** 𝗗𝗧𝗭 𝗧𝗲𝗹𝗲𝗴𝗿𝗮𝗺 𝗔𝘀𝘀𝗶𝘀𝘁𝗮𝗻𝘁\n"
        "🛠 **Dev Team:** 𝗯𝗼𝘁 𝗗𝗲𝘃𝗲𝗹𝗼𝗽𝗲𝗿 𝗧𝗲𝗮𝗺 𝗗𝗥𝗔𝗞 𝗧𝗘𝗖𝗛 𝗭𝗢𝗡𝗘 ( 𝗗𝗧𝗭 )\n"
        f"🕒 **Time:** `{time_str}` — **{period}**\n"
        f"👤 **User:** `{user.first_name if user else 'User'}`"
    )
    await send_photo_or_text(client, message.chat.id, PING_LOGO, caption, reply_to_message_id=message.id)


@app.on_message(filters.command("alive"))
async def alive_cmd(client: Client, message: Message):
    user = message.from_user
    time_str, period = get_time_info()
    owner_txt = f"`{BOT_OWNER_ID}`" if BOT_OWNER_ID else ("`" + ", ".join(map(str, KNOWN_OWNERS)) + "`" if KNOWN_OWNERS else "Unset")
    caption = (
        "```text\n"
        "[SYSTEM//ALIVE] ALL SUBSYSTEMS OPERATIONAL\n"
        "===========================================\n"
        "STATUS   : 100% ONLINE & ARMED\n"
        f"UPTIME   : {get_uptime()}\n"
        "DEV TEAM : 𝗯𝗼𝘁 𝗗𝗲𝘃𝗲𝗹𝗼𝗽𝗲𝗿 𝗧𝗲𝗮𝗺 𝗗𝗥𝗔𝗞 𝗧𝗘𝗖𝗛 𝗭𝗢𝗡𝗘 ( 𝗗𝗧𝗭 )\n"
        "```\n"
        "⚡ **Bot:** 𝗗𝗧𝗭 𝗧𝗲𝗹𝗲𝗴𝗿𝗮𝗺 𝗔𝘀𝘀𝗶𝘀𝘁𝗮𝗻𝘁\n"
        f"👑 **Owner ID:** {owner_txt}\n"
        f"🕒 **Time:** `{time_str}` — **{period}**\n"
        f"👤 **Operator:** `{user.first_name if user else 'User'}`"
    )
    await send_photo_or_text(client, message.chat.id, ALIVE_LOGO, caption, reply_to_message_id=message.id)


# ================= DOWNLOADER COMMANDS =================
@app.on_message(filters.command("ig"))
async def ig_dl_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/ig https://www.instagram.com/reel/...`")
    loader = await hacker_loader(message, "IG DOWNLOADER")
    res = await api_get("/api/download/instagram/dl", {"url": message.command[1]})
    try:
        await loader.delete()
    except RPCError:
        pass
    await send_smart_media_or_json(client, message.chat.id, message.id, "Instagram DL", res)


@app.on_message(filters.command("tt"))
async def tt_dl_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/tt [TikTok URL]`")
    url = message.command[1]
    loader = await hacker_loader(message, "TIKTOK DOWNLOADER")
    endpoint = "/api/download/tt-img/dl" if "/photo/" in url else "/api/download/ttdl/dl"
    res = await api_get(endpoint, {"url": url})
    try:
        await loader.delete()
    except RPCError:
        pass
    await send_smart_media_or_json(client, message.chat.id, message.id, "TikTok DL", res)


@app.on_message(filters.command("gdrive"))
async def gdrive_dl_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/gdrive [Google Drive URL]`")
    loader = await hacker_loader(message, "GDRIVE DOWNLOADER")
    res = await api_get("/api/download/gdrive/dl", {"url": message.command[1]})
    try:
        await loader.delete()
    except RPCError:
        pass
    await send_smart_media_or_json(client, message.chat.id, message.id, "GDrive DL", res)


@app.on_message(filters.command("ytthumb"))
async def ytthumb_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/ytthumb [YouTube URL]`")
    loader = await hacker_loader(message, "YT THUMBNAIL")
    res = await api_get("/api/download/yt-thumbanil/dl", {"url": message.command[1]})
    try:
        await loader.delete()
    except RPCError:
        pass
    await send_smart_media_or_json(client, message.chat.id, message.id, "YT Thumbnail", res)


@app.on_message(filters.command("ytshort"))
async def ytshort_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/ytshort [YouTube URL] [quality]` (උදා: 480)")
    url = message.command[1]
    quality = message.command[2] if len(message.command) > 2 else "480"
    loader = await hacker_loader(message, "YT SHORT DL")
    res = await api_get("/api/download/ytshort/dl", {"url": url, "type": "video", "quality": quality})
    try:
        await loader.delete()
    except RPCError:
        pass
    await send_smart_media_or_json(client, message.chat.id, message.id, "YT Short DL", res)


@app.on_message(filters.command("ytchan"))
async def ytchan_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/ytchan https://www.youtube.com/@channel`")
    loader = await hacker_loader(message, "YT CHANNEL PROFILE")
    res = await api_get("/api/download/yt-channel-profile/dl", {"url": message.command[1]})
    try:
        await loader.delete()
    except RPCError:
        pass
    await send_smart_media_or_json(client, message.chat.id, message.id, "YT Channel Profile", res)


@app.on_message(filters.command("yt"))
async def yt_down_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/yt [YouTube URL]`")
    loader = await hacker_loader(message, "YT DOWNLOADER")
    res = await api_get("/api/download/yt-down", {"url": message.command[1]})
    try:
        await loader.delete()
    except RPCError:
        pass
    await send_smart_media_or_json(client, message.chat.id, message.id, "YouTube DL", res)


@app.on_message(filters.command("stickerinfo"))
async def sticker_info_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/stickerinfo [Sticker Image URL]`")
    loader = await hacker_loader(message, "STICKER BAKER")
    res = await api_get("/api/download/stickerbaker/sticker/details", {"url": message.command[1]})
    try:
        await loader.delete()
    except RPCError:
        pass
    await send_smart_media_or_json(client, message.chat.id, message.id, "Sticker Details", res)


@app.on_message(filters.command("tgdl"))
async def tg_dl_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/tgdl https://t.me/channel/12`")
    loader = await hacker_loader(message, "TELEGRAM POST DL")
    res = await api_get("/api/download/telegram/dl", {"url": message.command[1]})
    try:
        await loader.delete()
    except RPCError:
        pass
    await send_smart_media_or_json(client, message.chat.id, message.id, "Telegram DL", res)


@app.on_message(filters.command("fb"))
async def fb_dl_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/fb [Facebook Video URL]`")
    loader = await hacker_loader(message, "FACEBOOK DOWNLOADER")
    res = await api_get("/api/download/facebook/dl", {"url": message.command[1]})
    try:
        await loader.delete()
    except RPCError:
        pass
    await send_smart_media_or_json(client, message.chat.id, message.id, "Facebook DL", res)


@app.on_message(filters.command("mediafire"))
async def mediafire_dl_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/mediafire [MediaFire URL]`")
    loader = await hacker_loader(message, "MEDIAFIRE DOWNLOADER")
    res = await api_get("/api/download/mediafire/dl", {"url": message.command[1]})
    try:
        await loader.delete()
    except RPCError:
        pass
    await send_smart_media_or_json(client, message.chat.id, message.id, "MediaFire DL", res)


@app.on_message(filters.command("ytmp3"))
async def ytmp3_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/ytmp3 [YouTube URL] [128/320]`")
    url = message.command[1]
    quality = message.command[2] if len(message.command) > 2 else "128"
    loader = await hacker_loader(message, "YT MP3 CONVERTER")
    res = await api_get("/api/download/ytmp3/dl", {"url": url, "quality": quality})
    try:
        await loader.delete()
    except RPCError:
        pass
    await send_smart_media_or_json(client, message.chat.id, message.id, "YT MP3", res)


@app.on_message(filters.command("ytmp4"))
async def ytmp4_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/ytmp4 [YouTube URL] [720p/1080p/360p]`")
    url = message.command[1]
    quality = message.command[2] if len(message.command) > 2 else "720p"
    loader = await hacker_loader(message, "YT MP4 CONVERTER")
    res = await api_get("/api/download/ytmp4/dl", {"url": url, "quality": quality})
    try:
        await loader.delete()
    except RPCError:
        pass
    await send_smart_media_or_json(client, message.chat.id, message.id, "YT MP4", res)


# ================= AI, CODE, VOICE & LOGO COMMANDS =================
@app.on_message(filters.command("ai"))
async def chatday_ai_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/ai Write a python script to...`")
    prompt = message.text.split(None, 1)[1]
    uid = message.from_user.id if message.from_user else 0
    history = AI_CHAT_HISTORY.setdefault(uid, [])
    history.append(f"User: {prompt}")
    context_prompt = "\n".join(history[-6:])

    loader = await hacker_loader(message, "GPT-5.4 NEURAL CORE")
    await client.send_chat_action(message.chat.id, ChatAction.TYPING)
    res = await api_get("/api/ai/chatday/chat", {"prompt": context_prompt, "model": "openai/gpt-5.4"})
    try:
        await loader.delete()
    except RPCError:
        pass

    reply_txt = extract_ai_reply(res["data"])
    history.append(f"AI: {reply_txt[:500]}")
    await message.reply_text(
        f"```text\n[AI//GPT-5.4] RESPONSE READY\n```\n{reply_txt[:3800]}",
        reply_to_message_id=message.id,
    )


@app.on_message(filters.command("webprompt"))
async def webprompt_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/webprompt https://linear.app`")
    loader = await hacker_loader(message, "WEB PROMPT REVERSE")
    res = await api_get("/api/ai/gitreverse", {"url": message.command[1]})
    try:
        await loader.delete()
    except RPCError:
        pass
    await send_smart_media_or_json(client, message.chat.id, message.id, "Web Prompt", res)


@app.on_message(filters.command("nova"))
async def nova_ai_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/nova [Your question or code task]`")
    loader = await hacker_loader(message, "NOVA AI")
    res = await api_get("/api/ai/ai/nova", {"q": message.text.split(None, 1)[1]})
    try:
        await loader.delete()
    except RPCError:
        pass
    reply_txt = extract_ai_reply(res["data"])
    await message.reply_text(f"```text\n[NOVA//AI] OUTPUT\n```\n{reply_txt[:3800]}", reply_to_message_id=message.id)


@app.on_message(filters.command("gpt"))
async def chatgpt_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/gpt [Your prompt]`")
    loader = await hacker_loader(message, "CHATGPT ENGINE")
    res = await api_get("/api/ai/chatgpt-ai", {"q": message.text.split(None, 1)[1]})
    try:
        await loader.delete()
    except RPCError:
        pass
    reply_txt = extract_ai_reply(res["data"])
    await message.reply_text(f"```text\n[CHATGPT//AI] OUTPUT\n```\n{reply_txt[:3800]}", reply_to_message_id=message.id)


@app.on_message(filters.command("darkgpt"))
async def darkgpt_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/darkgpt [Query]`")
    loader = await hacker_loader(message, "DARK-GPT TERMINAL")
    res = await api_get("/api/ai/dark-gpt/chat", {"query": message.text.split(None, 1)[1]})
    try:
        await loader.delete()
    except RPCError:
        pass
    reply_txt = extract_ai_reply(res["data"])
    await message.reply_text(f"```text\n[DARK-GPT//SYS] OUTPUT\n```\n{reply_txt[:3800]}", reply_to_message_id=message.id)


@app.on_message(filters.command("voice"))
async def voice_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/voice ආයුබෝවන් DTZ` (හෝ `/voice si F1 Hello`)")
    args = message.text.split(None, 1)[1]
    lang, voice_id, text = "si", "F1", args
    parts = args.split(None, 2)
    if len(parts) == 3 and len(parts[0]) <= 3 and len(parts[1]) <= 5:
        lang, voice_id, text = parts[0], parts[1], parts[2]

    loader = await hacker_loader(message, "AI VOICE SYNTHESIS")
    res = await api_get("/api/ai/ai-voice", {"text": text, "lang": lang, "voiceId": voice_id})
    try:
        await loader.delete()
    except RPCError:
        pass
    await send_smart_media_or_json(client, message.chat.id, message.id, "AI Voice", res)


@app.on_message(filters.command("logo"))
async def logo_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/logo DTZ Cyber | Anime | neon cyber logo`")
    raw = message.text.split(None, 1)[1]
    segments = [s.strip() for s in raw.split("|")]
    text = segments[0] if len(segments) >= 1 else "DTZ"
    keywords = segments[1] if len(segments) >= 2 else "Cyber"
    prompt = segments[2] if len(segments) >= 3 else f"Create a sharp {keywords} logo featuring text {text}"

    loader = await hacker_loader(message, "LOGO GENERATOR")
    res = await api_get("/api/ai/logo-gen", {"text": text, "keywords": keywords, "prompt": prompt})
    try:
        await loader.delete()
    except RPCError:
        pass
    await send_smart_media_or_json(client, message.chat.id, message.id, "Logo Gen", res)


# ================= CONVERT, ANIME & MOVIE COMMANDS =================
@app.on_message(filters.command("ss"))
async def ss_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/ss https://google.com`")
    loader = await hacker_loader(message, "WEB SCREENSHOT")
    res = await api_get("/api/convert/sswe", {"url": message.command[1]})
    try:
        await loader.delete()
    except RPCError:
        pass
    await send_smart_media_or_json(client, message.chat.id, message.id, "Web Screenshot", res)


@app.on_message(filters.command("clone"))
async def clone_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/clone https://example.com`")
    loader = await hacker_loader(message, "WEB CLONE ENGINE")
    res = await api_get("/api/convert/web/clone", {"url": message.command[1]})
    try:
        await loader.delete()
    except RPCError:
        pass
    await send_smart_media_or_json(client, message.chat.id, message.id, "Web Clone", res)


@app.on_message(filters.command("short"))
async def short_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/short https://example.com`")
    loader = await hacker_loader(message, "URL SHORTENER")
    res = await api_get("/api/convert/shorturl/dl", {"url": message.command[1]})
    try:
        await loader.delete()
    except RPCError:
        pass
    await send_smart_media_or_json(client, message.chat.id, message.id, "Short URL", res)


@app.on_message(filters.command("anime"))
async def anime_cmd(client: Client, message: Message):
    loader = await hacker_loader(message, "ANIMESL DATABASE")
    if len(message.command) < 2:
        res = await api_get("/api/anime/animesl/home", {})
        title = "AnimeSL Home"
    else:
        res = await api_get("/api/anime/animesl/search", {"q": message.text.split(None, 1)[1]})
        title = "AnimeSL Search"
    try:
        await loader.delete()
    except RPCError:
        pass
    await send_smart_media_or_json(client, message.chat.id, message.id, title, res)


@app.on_message(filters.command("movie"))
async def movie_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/movie https://chithrapata.com/links/...`")
    loader = await hacker_loader(message, "CHITHRAPATA EXTRACTOR")
    res = await api_get("/api/movie/chithrapata/dl", {"url": message.command[1]})
    try:
        await loader.delete()
    except RPCError:
        pass
    await send_smart_media_or_json(client, message.chat.id, message.id, "Movie DL", res)


# ================= HACKING / RECON / GROUP DEFENSE =================
@app.on_message(filters.command("sysinfo"))
async def sysinfo_cmd(client: Client, message: Message):
    vm = psutil.virtual_memory()
    cpu = psutil.cpu_percent(interval=0.3)
    await message.reply_text(
        "```text\n"
        "[SYS//TELEMETRY] DTZ NODE DIAGNOSTICS\n"
        "=====================================\n"
        f"CPU LOAD : {cpu}%\n"
        f"RAM USED : {round(vm.used / (1024**2), 1)}MB / {round(vm.total / (1024**2), 1)}MB ({vm.percent}%)\n"
        f"UPTIME   : {get_uptime()}\n"
        "```\n"
        "🛠 **Dev Team:** 𝗯𝗼𝘁 𝗗𝗲𝘃𝗲𝗹𝗼𝗽𝗲𝗿 𝗧𝗲𝗮𝗺 𝗗𝗥𝗔𝗞 𝗧𝗘𝗖𝗛 𝗭𝗢𝗡𝗘 ( 𝗗𝗧𝗭 )"
    )


@app.on_message(filters.command("scan"))
async def scan_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/scan https://example.com`")
    target = message.command[1]
    if not target.startswith(("http://", "https://")):
        target = "https://" + target
    loader = await hacker_loader(message, "TARGET HEADER RECON")
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as s:
            async with s.get(target, allow_redirects=True) as r:
                headers = dict(r.headers)
                report = (
                    "```text\n"
                    "[RECON//REPORT] TARGET SCAN COMPLETE\n"
                    "====================================\n"
                    f"URL      : {str(r.url)[:90]}\n"
                    f"STATUS   : {r.status} {r.reason}\n"
                    f"SERVER   : {headers.get('Server', 'Hidden/Unknown')}\n"
                    f"X-FRAME  : {headers.get('X-Frame-Options', 'Not Set')}\n"
                    f"CSP      : {'Present' if 'Content-Security-Policy' in headers else 'Not Set'}\n"
                    "```"
                )
    except Exception as e:
        report = f"❌ Scan failed: `{e}`"
    try:
        await loader.delete()
    except RPCError:
        pass
    await message.reply_text(report, reply_to_message_id=message.id)


@app.on_message(filters.command("hash"))
async def hash_cmd(client: Client, message: Message):
    if len(message.command) < 2:
        return await message.reply_text("භාවිතය: `/hash mypassword`")
    txt = message.text.split(None, 1)[1].encode("utf-8")
    await message.reply_text(
        "```text\n"
        "[CRYPTO//HASH] DIGEST GENERATED\n"
        "================================\n"
        f"MD5    : {hashlib.md5(txt).hexdigest()}\n"
        f"SHA1   : {hashlib.sha1(txt).hexdigest()}\n"
        f"SHA256 : {hashlib.sha256(txt).hexdigest()}\n"
        f"BASE64 : {base64.b64encode(txt).decode()}\n"
        "```"
    )


@app.on_message(filters.command("ghelp"))
async def ghelp_cmd(client: Client, message: Message):
    await message.reply_text(
        "```text\n"
        "[GROUP//HELP] DTZ DEFENSE & WELCOME\n"
        "====================================\n"
        "• Auto-Welcome : Photo, Name, Country,\n"
        "                 Join Time, Group & 1st Msg\n"
        "• /lock & /unlock : Lock/unlock group chat\n"
        "• /antilink on|off : Block links in group\n"
        "• /warn, /ban, /mute (reply to user)\n"
        "• /scan [url], /hash [text], /sysinfo\n"
        "```\n"
        "🛠 **Dev Team:** 𝗯𝗼𝘁 𝗗𝗲𝘃𝗲𝗹𝗼𝗽𝗲𝗿 𝗧𝗲𝗮𝗺 𝗗𝗥𝗔𝗞 𝗧𝗘𝗖𝗛 𝗭𝗢𝗡𝗘 ( 𝗗𝗧𝗭 )"
    )


@app.on_message(filters.command("lock") & filters.group)
async def lock_group_cmd(client: Client, message: Message):
    GROUP_LOCKS[message.chat.id] = True
    try:
        await client.set_chat_permissions(message.chat.id, ChatPermissions())
        await message.reply_text("🔒 **[LOCKDOWN//ACTIVE]** Group chat locked by DTZ!")
    except Exception as e:
        await message.reply_text(f"❌ Lock error (Bot needs Admin rights): `{e}`")


@app.on_message(filters.command("unlock") & filters.group)
async def unlock_group_cmd(client: Client, message: Message):
    GROUP_LOCKS[message.chat.id] = False
    try:
        await client.set_chat_permissions(
            message.chat.id,
            ChatPermissions(
                can_send_messages=True,
                can_send_media_messages=True,
                can_send_other_messages=True,
                can_add_web_page_previews=True,
            ),
        )
        await message.reply_text("🔓 **[LOCKDOWN//LIFTED]** Group chat unlocked by DTZ!")
    except Exception as e:
        await message.reply_text(f"❌ Unlock error: `{e}`")


@app.on_message(filters.command("antilink") & filters.group)
async def antilink_cmd(client: Client, message: Message):
    mode = message.command[1].lower() if len(message.command) > 1 else "toggle"
    current = GROUP_ANTILINK.get(message.chat.id, False)
    new_val = True if mode == "on" else (False if mode == "off" else not current)
    GROUP_ANTILINK[message.chat.id] = new_val
    await message.reply_text(f"🛡 **Anti-Link:** `{'ENABLED' if new_val else 'DISABLED'}`")


@app.on_message(filters.command("warn") & filters.group)
async def warn_cmd(client: Client, message: Message):
    if not message.reply_to_message or not message.reply_to_message.from_user:
        return await message.reply_text("භාවිතය: User ගේ message එකකට reply කරලා `/warn` ගහන්න.")
    target = message.reply_to_message.from_user
    key = (message.chat.id, target.id)
    USER_WARNS[key] = USER_WARNS.get(key, 0) + 1
    await message.reply_text(f"⚠️ **[WARN//LOGGED]** `{target.first_name}` warnings: `{USER_WARNS[key]}/3`")


@app.on_message(filters.command("ban") & filters.group)
async def ban_cmd(client: Client, message: Message):
    if not message.reply_to_message or not message.reply_to_message.from_user:
        return await message.reply_text("භාවිතය: User ගේ message එකකට reply කරලා `/ban` ගහන්න.")
    target = message.reply_to_message.from_user
    try:
        await client.ban_chat_member(message.chat.id, target.id)
        await message.reply_text(f"⛔ **[TARGET//BANNED]** `{target.first_name}` (`{target.id}`) removed.")
    except Exception as e:
        await message.reply_text(f"❌ Ban failed: `{e}`")


@app.on_message(filters.command("mute") & filters.group)
async def mute_cmd(client: Client, message: Message):
    if not message.reply_to_message or not message.reply_to_message.from_user:
        return await message.reply_text("භාවිතය: User ගේ message එකකට reply කරලා `/mute` ගහන්න.")
    target = message.reply_to_message.from_user
    try:
        await client.restrict_chat_member(message.chat.id, target.id, ChatPermissions())
        await message.reply_text(f"🔇 **[TARGET//MUTED]** `{target.first_name}` muted in group.")
    except Exception as e:
        await message.reply_text(f"❌ Mute failed: `{e}`")


# ================= WELCOME & FIRST MESSAGE =================
@app.on_chat_member_updated()
async def welcome_member(client: Client, update: ChatMemberUpdated):
    if not update.new_chat_member:
        return
    old_status = update.old_chat_member.status if update.old_chat_member else None
    new_status = update.new_chat_member.status
    joined = {ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR}
    left = {None, ChatMemberStatus.LEFT, ChatMemberStatus.BANNED, ChatMemberStatus.RESTRICTED}

    if new_status in joined and old_status in left:
        user = update.new_chat_member.user
        if not user or user.is_bot:
            return
        chat = update.chat
        time_str, period = get_time_info()
        country = detect_country(user)
        full_name = user.first_name + (f" {user.last_name}" if user.last_name else "")
        group_name = chat.title or "Group"

        RECENT_JOINERS[(chat.id, user.id)] = {
            "joined_at": f"{time_str} ({period})",
            "first_msg_seen": False,
        }

        caption = (
            "```text\n"
            "[INTRUSION//WELCOME] NEW TARGET DETECTED\n"
            "=========================================\n"
            f"GROUP   : {group_name}\n"
            f"TARGET  : {full_name}\n"
            f"USER ID : {user.id}\n"
            f"COUNTRY : {country}\n"
            f"JOINED  : {time_str} ({period})\n"
            "1ST MSG : Waiting for first transmission...\n"
            "```\n"
            f"⚡ **Welcome to {group_name}**, **{full_name}**!\n"
            "🛠 **Dev Team:** 𝗯𝗼𝘁 𝗗𝗲𝘃𝗲𝗹𝗼𝗽𝗲𝗿 𝗧𝗲𝗮𝗺 𝗗𝗥𝗔𝗞 𝗧𝗘𝗖𝗛 𝗭𝗢𝗡𝗘 ( 𝗗𝗧𝗭 )"
        )

        photo_path = None
        try:
            async for p in client.get_chat_photos(user.id, limit=1):
                photo_path = await client.download_media(p.file_id)
                break
        except Exception:
            photo_path = None

        try:
            if photo_path:
                await client.send_photo(chat.id, photo=photo_path, caption=caption)
            else:
                await send_photo_or_text(client, chat.id, MENU_LOGO, caption)
        finally:
            if photo_path and os.path.exists(photo_path):
                try:
                    os.remove(photo_path)
                except OSError:
                    pass


@app.on_message(filters.group & ~filters.service)
async def group_monitor(client: Client, message: Message):
    if not message.from_user or message.from_user.is_bot:
        return

    # Anti-Link check (ignore admins/owner)
    if GROUP_ANTILINK.get(message.chat.id, False) and not is_owner(message.from_user.id):
        txt = message.text or message.caption or ""
        if re.search(r"(https?://|t\.me/|www\.)", txt, re.IGNORECASE):
            try:
                member = await client.get_chat_member(message.chat.id, message.from_user.id)
                if member.status not in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER):
                    await message.delete()
                    await message.reply_text(f"🛡 **[THREAT//BLOCKED]** Links not allowed, `{message.from_user.first_name}`!")
                    return
            except Exception:
                pass

    # First message after join capture
    key = (message.chat.id, message.from_user.id)
    entry = RECENT_JOINERS.get(key)
    if entry and not entry["first_msg_seen"]:
        entry["first_msg_seen"] = True
        first_msg = message.text or message.caption or f"[{message.media.value if message.media else 'Media'}]"
        time_str, period = get_time_info()
        country = detect_country(message.from_user)
        await message.reply_text(
            "```text\n"
            "[PACKET//CAPTURED] FIRST MESSAGE LOGGED\n"
            "=====================================\n"
            f"GROUP    : {message.chat.title}\n"
            f"USER     : {message.from_user.first_name}\n"
            f"COUNTRY  : {country}\n"
            f"JOINED AT: {entry['joined_at']}\n"
            f"MSG TIME : {time_str} ({period})\n"
            f"1ST MSG  : {first_msg[:200]}\n"
            "```"
        )


# ================= CALLBACK MENUS =================
@app.on_callback_query()
async def cb_router(client: Client, query: CallbackQuery):
    data = query.data
    await query.answer()

    menus = {
        "cat_dl": (
            "📥 **DOWNLOADER COMMANDS:**\n"
            "• `/ig [url]` • `/tt [url]` • `/fb [url]`\n"
            "• `/yt [url]` • `/ytmp3 [url] [128/320]` • `/ytmp4 [url] [720p]`\n"
            "• `/ytshort [url] [480]` • `/ytthumb [url]` • `/ytchan [url]`\n"
            "• `/gdrive [url]` • `/mediafire [url]` • `/tgdl [url]` • `/stickerinfo [img_url]`"
        ),
        "cat_ai": (
            "🤖 **AI, CODE & CREATIVE COMMANDS:**\n"
            "• `/ai [prompt]` (GPT-5.4 + Code + Memory)\n"
            "• `/gpt [q]` • `/nova [q]` • `/darkgpt [query]`\n"
            "• `/webprompt [url]` • `/voice [lang] [voiceId] [text]` • `/logo [text|kw|prompt]`"
        ),
        "cat_conv": (
            "🔄 **CONVERT & WEB TOOLS:**\n"
            "• `/ss [url]` (Web Screenshot)\n"
            "• `/clone [url]` (Web Clone)\n"
            "• `/short [url]` (Short URL)"
        ),
        "cat_娱乐": (
            "🎌 **ANIME & MOVIE COMMANDS:**\n"
            "• `/anime [search_query]` (or `/anime` for home)\n"
            "• `/movie [chithrapata_url]`"
        ),
        "cat_hack": (
            "🛡 **HACKING, RECON & GROUP DEFENSE:**\n"
            "• `/sysinfo` • `/scan [url]` • `/hash [text]`\n"
            "• `/lock` • `/unlock` • `/antilink on|off`\n"
            "• `/warn` • `/ban` • `/mute` • `/ghelp`"
        ),
        "cat_sys": (
            f"⚡ **DTZ SYSTEM STATUS**\n"
            f"• Uptime: `{get_uptime()}`\n"
            f"• Commands: `/menu` `/ping` `/alive` `/owner` `/setcountry`"
        ),
    }

    if data in menus:
        await query.message.reply_text(
            f"```text\n[DTZ//MODULE] COMMAND INDEX\n```\n{menus[data]}\n\n🛠 **Dev Team:** 𝗯𝗼𝘁 𝗗𝗲𝘃𝗲𝗹𝗼𝗽𝗲𝗿 𝗧𝗲𝗮𝗺 𝗗𝗥𝗔𝗞 𝗧𝗘𝗖𝗛 𝗭𝗢𝗡𝗘 ( 𝗗𝗧𝗭 )",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("📜 Main Menu", callback_data="reopen_menu")]]),
        )
    elif data == "reopen_menu":
        if query.from_user:
            await query.message.reply_text(
                build_menu_caption(query.from_user, query.message.chat),
                reply_markup=menu_buttons(),
            )


print("𝗗𝗧𝗭 𝗧𝗲𝗹𝗲𝗴𝗿𝗮𝗺 𝗔𝘀𝘀𝗶𝘀𝘁𝗮𝗻𝘁 (Full Suite) Started...")
app.run()
