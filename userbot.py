import asyncio
import random
import logging

from telethon import TelegramClient, events
from telethon.tl.functions.channels import GetFullChannelRequest

from config import API_ID, API_HASH, PHONE, ADMIN_ID, BOT_TOKEN
from database import get_channels, get_setting, add_stat
from ai_generator import generate_comment

log = logging.getLogger("userbot")

client = TelegramClient("userbot_session", API_ID, API_HASH)

# Cache of enabled channel IDs for fast lookup
_enabled_channels: set[int] = set()

# Event used to pass auth code from admin bot
_auth_code_future: asyncio.Future | None = None
_password_future: asyncio.Future | None = None


def set_auth_code(code: str):
    """Called from admin_bot when user sends the auth code."""
    global _auth_code_future
    if _auth_code_future and not _auth_code_future.done():
        _auth_code_future.set_result(code)


def set_password(password: str):
    """Called from admin_bot when user sends the 2FA password."""
    global _password_future
    if _password_future and not _password_future.done():
        _password_future.set_result(password)


async def _code_callback():
    """Called by Telethon when it needs an auth code."""
    global _auth_code_future

    # Send request to admin via bot
    from aiogram import Bot
    notify_bot = Bot(token=BOT_TOKEN)
    try:
        await notify_bot.send_message(
            ADMIN_ID,
            "🔐 Telethon требует код авторизации!\n\n"
            "Telegram отправил код на твой аккаунт.\n"
            "Отправь его сюда в формате:\n"
            "`/code 12345`",
            parse_mode="Markdown",
        )
    finally:
        await notify_bot.session.close()

    # Wait for code from admin
    loop = asyncio.get_event_loop()
    _auth_code_future = loop.create_future()

    log.info("Waiting for auth code from admin...")
    code = await asyncio.wait_for(_auth_code_future, timeout=300)  # 5 min timeout
    return code


async def _password_callback():
    """Called by Telethon when it needs the 2FA password."""
    global _password_future

    from aiogram import Bot
    notify_bot = Bot(token=BOT_TOKEN)
    try:
        await notify_bot.send_message(
            ADMIN_ID,
            "🔑 Требуется облачный пароль (2FA)!\n\n"
            "Отправь его сюда в формате:\n"
            "`/password твой_пароль`",
            parse_mode="Markdown",
        )
    finally:
        await notify_bot.session.close()

    loop = asyncio.get_event_loop()
    _password_future = loop.create_future()

    log.info("Waiting for 2FA password from admin...")
    password = await asyncio.wait_for(_password_future, timeout=300)
    return password


async def refresh_channels():
    """Reload enabled channels from DB into memory cache."""
    global _enabled_channels
    channels = await get_channels(only_enabled=True)
    _enabled_channels = {ch["channel_id"] for ch in channels}
    log.info(f"Channels refreshed: {len(_enabled_channels)} active")


async def is_commenting_enabled() -> bool:
    val = await get_setting("enabled")
    return val == "1"


@client.on(events.NewMessage())
async def on_new_post(event):
    """Handle new messages in monitored channels."""
    if not await is_commenting_enabled():
        return

    # Only process channel posts
    if not event.is_channel:
        return

    chat = await event.get_chat()
    channel_id = chat.id

    # Check if this channel is in our enabled list
    if channel_id not in _enabled_channels:
        return

    # Skip messages without text (pure media, etc.)
    post_text = event.message.text or event.message.message or ""
    if not post_text.strip():
        return

    # Check if the channel has a linked discussion group (comments)
    try:
        full = await client(GetFullChannelRequest(chat))
        linked_chat_id = full.full_chat.linked_chat_id
        if not linked_chat_id:
            log.debug(f"Channel {chat.title} has no linked discussion group, skipping")
            return
    except Exception as e:
        log.warning(f"Could not get linked chat for {chat.title}: {e}")
        return

    # Random delay to look natural
    delay_min = int(await get_setting("delay_min") or "30")
    delay_max = int(await get_setting("delay_max") or "120")
    delay = random.randint(delay_min, delay_max)
    log.info(f"New post in {chat.title}, commenting in {delay}s...")
    await asyncio.sleep(delay)

    # Double-check bot is still enabled after delay
    if not await is_commenting_enabled():
        return

    # Generate comment
    comment = await generate_comment(post_text)
    if not comment:
        log.warning("AI returned empty comment, skipping")
        return

    # Send comment as reply to the post in the discussion group
    try:
        await client.send_message(
            entity=linked_chat_id,
            message=comment,
            comment_to=event.message.id,
        )
        log.info(f"Commented on post {event.message.id} in {chat.title}: {comment[:50]}...")
        await add_stat(channel_id, event.message.id, comment)
    except Exception as e:
        log.error(f"Failed to send comment in {chat.title}: {e}")


async def start_userbot():
    """Start the userbot client."""
    await client.start(phone=PHONE, code_callback=_code_callback, password=_password_callback)
    log.info("Userbot started successfully")
    await refresh_channels()

    # Notify admin
    from aiogram import Bot
    notify_bot = Bot(token=BOT_TOKEN)
    try:
        await notify_bot.send_message(ADMIN_ID, "✅ Юзербот подключён и работает!")
    finally:
        await notify_bot.session.close()


async def stop_userbot():
    """Disconnect the userbot."""
    await client.disconnect()
    log.info("Userbot stopped")
