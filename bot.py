import os
import re
import time
import asyncio
import logging
from datetime import datetime, timezone, timedelta
from pyrogram import Client, filters
from pyrogram.enums import ChatType, ChatMemberStatus
from pyrogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ChatMemberUpdated,
)
from pyrogram.errors import RPCError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

API_ID = int(os.environ["API_ID"])
API_HASH = os.environ["API_HASH"]
BOT_TOKEN = os.environ["BOT_TOKEN"]
OWNER_ID = int(os.environ.get("OWNER_ID", "0"))

# Logos
MENU_LOGO = "https://tmpfiles.org/dl/wPAA3onw5ari/zara_file.jpg"
PING_LOGO = "https://litter.catbox.moe/x5aypw.jpg"
ALIVE_LOGO = "https://file.dnuz.top/s8kixg.jpg"

# Sri Lanka Time (+05:30)
SL_TZ = timezone(timedelta(hours=5, minutes=30))
START_TIME = time.time()

# Owner & Tracking Memory
BOT_OWNER_ID = OWNER_ID
KNOWN_OWNERS = {OWNER_ID} if OWNER_ID else set()
RECENT_JOINERS = {}
USER_COUNTRY_OVERRIDE = {}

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
        "⚡ **CORE COMMANDS:**\n"
        "• `/menu` — Hacking terminal menu\n"
        "• `/ping` — Latency & node diagnostic\n"
        "• `/alive` — System core status\n"
        "• `/ghelp` — Group defense & welcome guide\n"
        "• `/whois` — Target / user telemetry\n"
        "• `/owner` — Verify & lock Bot Owner memory\n"
        "• `/setcountry [Country]` — Set your country label"
    )


def menu_buttons() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⚡ Ping", callback_data="dtz_ping"),
            InlineKeyboardButton("🟢 Alive", callback_data="dtz_alive"),
        ],
        [
            InlineKeyboardButton("🛡 Group Help", callback_data="dtz_ghelp"),
            InlineKeyboardButton("👑 Owner Info", callback_data="dtz_owner"),
        ],
    ])


@app.on_message(filters.command("start"))
async def start_handler(client: Client, message: Message):
    user = message.from_user
    if not user:
        return
    if BOT_OWNER_ID == 0 and message.chat.type == ChatType.PRIVATE:
        KNOWN_OWNERS.add(user.id)

    time_str, period = get_time_info()
    owner_status = "👑 OWNER VERIFIED" if is_owner(user.id) else "🟢 ACTIVE USER"

    await message.reply_text(
        "```text\n"
        "INITIALIZING 𝗗𝗧𝗭 𝗧𝗲𝗹𝗲𝗴𝗿𝗮𝗺 𝗔𝘀𝘀𝗶𝘀𝘁𝗮𝗻𝘁...\n"
        "TEAM: 𝗯𝗼𝘁 𝗗𝗲𝘃𝗲𝗹𝗼𝗽𝗲𝗿 𝗧𝗲𝗮𝗺 𝗗𝗥𝗔𝗞 𝗧𝗘𝗖𝗛 𝗭𝗢𝗡𝗘 ( 𝗗𝗧𝗭 )\n"
        "```\n"
        f"👋 ආයුබෝවන් **{user.first_name}**! (`{owner_status}`)\n"
        f"🕒 **Time:** `{time_str}` ({period})\n\n"
        "මෙනූ එක බලන්න `/menu` ටයිප් කරන්න.",
        reply_markup=menu_buttons(),
    )


@app.on_message(filters.command("owner"))
async def owner_handler(client: Client, message: Message):
    user = message.from_user
    if not user:
        return

    if BOT_OWNER_ID != 0:
        if user.id == BOT_OWNER_ID:
            KNOWN_OWNERS.add(user.id)
            await message.reply_text(
                "```text\n"
                "[AUTH//ROOT] OWNER IDENTITY CONFIRMED\n"
                "```\n"
                f"👑 **Bot Owner:** **{user.first_name}** (`{user.id}`)\n"
                "System memory locked: ඔබ තමයි මේ බොට්ගේ Owner!"
            )
        else:
            await message.reply_text(
                f"👑 **Bot Owner ID:** `{BOT_OWNER_ID}`\n"
                f"ඔබේ ID (`{user.id}`) Owner ලෙස register වී නැත."
            )
    else:
        KNOWN_OWNERS.add(user.id)
        await message.reply_text(
            "```text\n"
            "[MEMORY//STORED] OWNER REGISTERED IN RUNTIME\n"
            "```\n"
            f"👑 **Owner Saved:** **{user.first_name}** (`{user.id}`)\n"
            "*(Tip: Container restart වූ පසුත් permanent වෙන්න Railway Variables වල `OWNER_ID` දාන්න.)*"
        )


@app.on_message(filters.command("setcountry"))
async def setcountry_handler(client: Client, message: Message):
    user = message.from_user
    if not user:
        return
    if len(message.command) < 2:
        current = detect_country(user)
        return await message.reply_text(
            f"🌍 දැනට සටහන්ව ඇති රට: **{current}**\n"
            "වෙනස් කරන්න: `/setcountry 🇱🇰 Sri Lanka`"
        )
    country_name = message.text.split(None, 1)[1].strip()
    USER_COUNTRY_OVERRIDE[user.id] = country_name
    await message.reply_text(f"✅ රට **{country_name}** ලෙස යාවත්කාලීන කළා!")


@app.on_message(filters.command("menu"))
async def menu_handler(client: Client, message: Message):
    user = message.from_user
    if not user:
        return

    loader = await message.reply_text(
        "```text\n"
        "[▓░░░░░░░░░] 10% Decrypting DTZ Kernel...\n"
        "```"
    )
    await asyncio.sleep(0.35)
    await loader.edit_text(
        "```text\n"
        "[▓▓▓▓▓▓░░░░] 60% Loading 𝗗𝗧𝗭 𝗧𝗲𝗹𝗲𝗴𝗿𝗮𝗺 𝗔𝘀𝘀𝗶𝘀𝘁𝗮𝗻𝘁...\n"
        "```"
    )
    await asyncio.sleep(0.35)
    await loader.edit_text(
        "```text\n"
        "[▓▓▓▓▓▓▓▓▓▓] 100% Access Granted // 𝗗𝗧𝗭\n"
        "```"
    )
    await asyncio.sleep(0.2)
    try:
        await loader.delete()
    except RPCError:
        pass

    caption = build_menu_caption(user, message.chat)
    await send_photo_or_text(
        client=client,
        chat_id=message.chat.id,
        photo_url=MENU_LOGO,
        caption=caption,
        reply_to_message_id=message.id,
        reply_markup=menu_buttons(),
    )


@app.on_message(filters.command("ping"))
async def ping_handler(client: Client, message: Message):
    user = message.from_user
    time_str, period = get_time_info()
    t0 = time.perf_counter()

    loader = await message.reply_text(
        "```text\n"
        "[PING//SCAN] Sending ICMP / MTProto packets...\n"
        "[███░░░░░░░] 30%\n"
        "```"
    )
    await asyncio.sleep(0.25)
    await loader.edit_text(
        "```text\n"
        "[PING//SYNC] Measuring round-trip latency...\n"
        "[███████░░░] 75%\n"
        "```"
    )
    await asyncio.sleep(0.25)
    latency_ms = round((time.perf_counter() - t0) * 1000, 2)

    try:
        await loader.delete()
    except RPCError:
        pass

    caption = (
        "```text\n"
        "[PONG//ONLINE] LATENCY DIAGNOSTIC COMPLETE\n"
        "========================================\n"
        f"PING   : {latency_ms} ms\n"
        f"UPTIME : {get_uptime()}\n"
        "ENGINE : Pyrogram MTProto // DTZ-CORE\n"
        "```\n"
        "🤖 **Bot:** 𝗗𝗧𝗭 𝗧𝗲𝗹𝗲𝗴𝗿𝗮𝗺 𝗔𝘀𝘀𝗶𝘀𝘁𝗮𝗻𝘁\n"
        "🛠 **Dev Team:** 𝗯𝗼𝘁 𝗗𝗲𝘃𝗲𝗹𝗼𝗽𝗲𝗿 𝗧𝗲𝗮𝗺 𝗗𝗥𝗔𝗞 𝗧𝗘𝗖𝗛 𝗭𝗢𝗡𝗘 ( 𝗗𝗧𝗭 )\n"
        f"🕒 **Time:** `{time_str}` — **{period}**\n"
        f"👤 **Requested by:** `{user.first_name if user else 'User'}`"
    )
    await send_photo_or_text(
        client=client,
        chat_id=message.chat.id,
        photo_url=PING_LOGO,
        caption=caption,
        reply_to_message_id=message.id,
    )


@app.on_message(filters.command("alive"))
async def alive_handler(client: Client, message: Message):
    user = message.from_user
    time_str, period = get_time_info()
    owner_label = (
        f"`{BOT_OWNER_ID}`"
        if BOT_OWNER_ID
        else ("`" + ", ".join(map(str, KNOWN_OWNERS)) + "`" if KNOWN_OWNERS else "Unset")
    )

    caption = (
        "```text\n"
        "[SYSTEM//ALIVE] ALL SUBSYSTEMS OPERATIONAL\n"
        "===========================================\n"
        "STATUS   : 100% ONLINE & ARMED\n"
        f"UPTIME   : {get_uptime()}\n"
        "MODES    : PRIVATE INBOX + GROUP DEFENSE\n"
        "DEV TEAM : 𝗯𝗼𝘁 𝗗𝗲𝘃𝗲𝗹𝗼𝗽𝗲𝗿 𝗧𝗲𝗮𝗺 𝗗𝗥𝗔𝗞 𝗧𝗘𝗖𝗛 𝗭𝗢𝗡𝗘 ( 𝗗𝗧𝗭 )\n"
        "```\n"
        "⚡ **Bot:** 𝗗𝗧𝗭 𝗧𝗲𝗹𝗲𝗴𝗿𝗮𝗺 𝗔𝘀𝘀𝗶𝘀𝘁𝗮𝗻𝘁\n"
        f"👑 **Owner ID:** {owner_label}\n"
        f"🕒 **Time:** `{time_str}` — **{period}**\n"
        f"👤 **Operator:** `{user.first_name if user else 'User'}`"
    )
    await send_photo_or_text(
        client=client,
        chat_id=message.chat.id,
        photo_url=ALIVE_LOGO,
        caption=caption,
        reply_to_message_id=message.id,
    )


@app.on_message(filters.command("ghelp"))
async def ghelp_handler(client: Client, message: Message):
    text = (
        "```text\n"
        "[GROUP//HELP] DTZ TACTICAL GUIDE\n"
        "================================\n"
        "1. Add bot to Group & promote to Admin\n"
        "   (for full member & welcome telemetry).\n"
        "2. New member joins -> Hacking Welcome with\n"
        "   Profile Photo, Name, Country, Join Time,\n"
        "   Group Name & First Message capture.\n"
        "3. Use /whois (or reply) to inspect user.\n"
        "4. Use /setcountry [Name] to set country.\n"
        "```\n"
        "🛠 **Dev Team:** 𝗯𝗼𝘁 𝗗𝗲𝘃𝗲𝗹𝗼𝗽𝗲𝗿 𝗧𝗲𝗮𝗺 𝗗𝗥𝗔𝗞 𝗧𝗘𝗖𝗛 𝗭𝗢𝗡𝗘 ( 𝗗𝗧𝗭 )"
    )
    await message.reply_text(text)


@app.on_message(filters.command("whois"))
async def whois_handler(client: Client, message: Message):
    target = (
        message.reply_to_message.from_user
        if (message.reply_to_message and message.reply_to_message.from_user)
        else message.from_user
    )
    if not target:
        return await message.reply_text("❌ User විස්තර ගන්න බැහැ.")

    full_name = target.first_name + (f" {target.last_name}" if target.last_name else "")
    country = detect_country(target)
    badge = "👑 BOT OWNER" if is_owner(target.id) else "STANDARD USER"

    await message.reply_text(
        "```text\n"
        "[SCAN//TARGET] TELEMETRY REPORT\n"
        "===============================\n"
        f"NAME    : {full_name}\n"
        f"ID      : {target.id}\n"
        f"USERNAME: @{target.username if target.username else 'None'}\n"
        f"COUNTRY : {country}\n"
        f"ROLE    : {badge}\n"
        "```"
    )


@app.on_chat_member_updated()
async def welcome_new_member(client: Client, update: ChatMemberUpdated):
    if not update.new_chat_member:
        return
    old_status = update.old_chat_member.status if update.old_chat_member else None
    new_status = update.new_chat_member.status

    joined_statuses = {ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR}
    left_statuses = {
        None,
        ChatMemberStatus.LEFT,
        ChatMemberStatus.BANNED,
        ChatMemberStatus.RESTRICTED,
    }

    if new_status in joined_statuses and old_status in left_statuses:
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
            async for photo in client.get_chat_photos(user.id, limit=1):
                photo_path = await client.download_media(photo.file_id)
                break
        except Exception:
            photo_path = None

        try:
            if photo_path:
                await client.send_photo(chat_id=chat.id, photo=photo_path, caption=caption)
            else:
                await send_photo_or_text(client, chat.id, MENU_LOGO, caption)
        finally:
            if photo_path and os.path.exists(photo_path):
                try:
                    os.remove(photo_path)
                except OSError:
                    pass


@app.on_message(filters.group & ~filters.service)
async def capture_first_message(client: Client, message: Message):
    if not message.from_user or message.from_user.is_bot:
        return
    key = (message.chat.id, message.from_user.id)
    entry = RECENT_JOINERS.get(key)
    if entry and not entry["first_msg_seen"]:
        entry["first_msg_seen"] = True
        first_msg = (
            message.text
            or message.caption
            or f"[{message.media.value if message.media else 'Media/Sticker'}]"
        )
        first_msg = first_msg[:200]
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
            f"1ST MSG  : {first_msg}\n"
            "```"
        )


@app.on_callback_query()
async def callback_router(client: Client, query: CallbackQuery):
    data = query.data
    user = query.from_user
    time_str, period = get_time_info()

    await query.answer()

    if data == "dtz_ping":
        await query.message.reply_text(
            f"⚡ **DTZ Quick Ping:** Online | **Uptime:** `{get_uptime()}` | **Time:** `{time_str}` ({period})"
        )
    elif data == "dtz_alive":
        await query.message.reply_text(
            f"🟢 **𝗗𝗧𝗭 𝗧𝗲𝗹𝗲𝗴𝗿𝗮𝗺 𝗔𝘀𝘀𝗶𝘀𝘁𝗮𝗻𝘁** is 100% Alive!\n"
            f"🛠 **Dev Team:** 𝗯𝗼𝘁 𝗗𝗲𝘃𝗲𝗹𝗼𝗽𝗲𝗿 𝗧𝗲𝗮𝗺 𝗗𝗥𝗔𝗞 𝗧𝗘𝗖𝗛 𝗭𝗢𝗡𝗘 ( 𝗗𝗧𝗭 )"
        )
    elif data == "dtz_ghelp":
        await ghelp_handler(client, query.message)
    elif data == "dtz_owner":
        oid = (
            BOT_OWNER_ID
            if BOT_OWNER_ID
            else (next(iter(KNOWN_OWNERS), "Not set yet"))
        )
        await query.message.reply_text(
            f"👑 **Bot Owner ID:** `{oid}`\n"
            f"Your ID: `{user.id if user else 'N/A'}`"
        )


print("𝗗𝗧𝗭 𝗧𝗲𝗹𝗲𝗴𝗿𝗮𝗺 𝗔𝘀𝘀𝗶𝘀𝘁𝗮𝗻𝘁 is running on Railway...")
app.run()
