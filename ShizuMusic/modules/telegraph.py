"""Public ShizuBox file hosting commands."""
import asyncio
import html
import logging
import mimetypes
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

import aiohttp
from pyrogram import filters
from pyrogram.enums import ParseMode
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

from ShizuMusic import bot
from ShizuMusic.modules.block import user_allowed

BASE_URL = "https://api.shizu.live"
MAX_BYTES = 50 * 1024 * 1024
_slots = asyncio.Semaphore(2)
_users = set()
log = logging.getLogger(__name__)


@bot.on_message(filters.command(["tgm", "tm"]) & user_allowed)
async def telegraph_cmd(client, message: Message):
    reply = message.reply_to_message
    media = next((getattr(reply, name, None) for name in
                  ("photo", "video", "animation", "document", "audio", "voice", "sticker", "video_note")
                  if getattr(reply, name, None)), None) if reply else None
    if not media:
        await message.reply_text("Reply to a photo, video, GIF, audio or document with /tgm or /tm.")
        return
    if (getattr(media, "file_size", 0) or 0) > MAX_BYTES:
        await message.reply_text("Maximum file size: 50 MB.")
        return
    user = message.from_user.id if message.from_user else message.chat.id
    if user in _users or _slots.locked():
        await message.reply_text("Upload service busy. Please try again shortly.")
        return
    _users.add(user)
    try:
        async with _slots:
            status = await message.reply_text("Downloading file…")
            try:
                with tempfile.TemporaryDirectory(prefix="shizubox-") as folder:
                    mime = getattr(media, "mime_type", None) or ("image/jpeg" if reply.photo else "application/octet-stream")
                    name = Path(getattr(media, "file_name", None) or ("file" + (mimetypes.guess_extension(mime) or ""))).name
                    path = await asyncio.wait_for(client.download_media(reply, file_name=str(Path(folder) / name)), timeout=120)
                    if not path:
                        raise ValueError("Telegram download failed")
                    size = Path(path).stat().st_size
                    if size > MAX_BYTES:
                        await status.edit_text("Maximum file size: 50 MB.")
                        return
                    await status.edit_text("Uploading to ShizuBox…")
                    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=180)) as session:
                        with open(path, "rb") as stream:
                            form = aiohttp.FormData()
                            form.add_field("file", stream, filename=name, content_type=mime)
                            async with session.post(BASE_URL + "/files", data=form, allow_redirects=False) as response:
                                if response.status == 429:
                                    await status.edit_text("ShizuBox rate limit reached. Try again in a minute.")
                                    return
                                if response.status == 413:
                                    await status.edit_text("File exceeds the server upload limit.")
                                    return
                                if response.status != 200:
                                    await status.edit_text(f"ShizuBox upload failed (HTTP {response.status}).")
                                    return
                                data = await response.json(content_type=None)
                    url = data.get("url", "")
                    parsed = urlsplit(url)
                    if not data.get("success") or parsed.scheme != "https" or parsed.netloc != "api.shizu.live" or not parsed.path.startswith("/f/"):
                        raise ValueError("Invalid ShizuBox response")
                    buttons = [[InlineKeyboardButton("Open file", url=url)]]
                    try:
                        from pyrogram.types import CopyTextButton
                        buttons.append([InlineKeyboardButton("Copy link", copy_text=CopyTextButton(text=url))])
                    except (ImportError, TypeError):
                        pass
                    await status.edit_text(
                        f"<b>ShizuBox • Upload successful</b>\n\n<b>File:</b> {html.escape(name)}\n"
                        f"<b>Size:</b> {size / 1048576:.2f} MB\n\n<code>{html.escape(url)}</code>\n\n"
                        "Anyone with this link can access the file.",
                        parse_mode=ParseMode.HTML, reply_markup=InlineKeyboardMarkup(buttons),
                        disable_web_page_preview=True,
                    )
            except Exception:
                log.exception("ShizuBox command failed")
                await status.edit_text("Upload failed. Please try again later.")
    finally:
        _users.discard(user)
