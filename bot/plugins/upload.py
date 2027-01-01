import asyncio
import datetime
import logging
import os
import random
import string
import time
from typing import Tuple, Union

from pyrogram import StopTransmission
from pyrogram import filters as Filters
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

from ..config import Config
from ..helpers.downloader import Downloader
from ..helpers.uploader import Uploader
from ..helpers.database import db
from ..translations import Messages as tr
from ..utubebot import UtubeBot

log = logging.getLogger(__name__)


@UtubeBot.on_message(
    Filters.private
    & Filters.incoming
    & Filters.command("upload")
    & Filters.user(Config.AUTH_USERS)
)
async def _upload(c: UtubeBot, m: Message):
    user_id = m.from_user.id
    credential_record = await db.get_credentials(user_id)

    if not credential_record:
        await m.reply_text(
            "❌ YouTube is not connected for this Telegram account. Use /login first. "
            "Your connection will be saved securely in MongoDB.",
            True,
        )
        return

    if not m.reply_to_message:
        await m.reply_text(tr.NOT_A_REPLY_MSG, True)
        return

    message = m.reply_to_message

    if not message.media:
        await m.reply_text(tr.NOT_A_MEDIA_MSG, True)
        return

    if not valid_media(message):
        await m.reply_text(tr.NOT_A_VALID_MEDIA_MSG, True)
        return

    if await db.daily_upload_count() >= Config.DAILY_UPLOAD_LIMIT:
        await m.reply_text(f"{tr.DAILY_QOUTA_REACHED}\nDaily bot limit: {Config.DAILY_UPLOAD_LIMIT} successful uploads across all users (UTC day).", True)
        return

    snt = await m.reply_text(tr.PROCESSING, True)

    download_id = get_download_id(c.download_controller)
    c.download_controller[download_id] = True

    download = Downloader(m)

    try:
        status, file = await download.start(
            progress,
            snt,
            c,
            download_id,
        )
        log.debug("%s %s", status, file)

        if not status:
            await snt.edit_text(text=file)
            return

        try:
            await snt.edit_text(
                "Downloaded to local, Now starting to upload to youtube..."
            )
        except Exception as exc:
            log.warning(exc, exc_info=True)

        title = " ".join(m.command[1:]) if len(m.command) > 1 else ""
        thumbnail_path = c.pending_thumbnails.pop(user_id, None)
        upload = Uploader(file, title, user_id, thumbnail_path=thumbnail_path)
        status, link = await upload.start(progress, snt, c, download_id)
        log.debug("%s %s", status, link)

        await snt.edit_text(text=link)
    finally:
        c.download_controller.pop(download_id, None)
        for temporary_path in (locals().get("file"), locals().get("thumbnail_path")):
            if temporary_path and os.path.isfile(temporary_path):
                try:
                    os.remove(temporary_path)
                except OSError:
                    log.warning("Could not remove temporary file %s", temporary_path)


def get_download_id(storage: dict) -> str:
    while True:
        download_id = "".join(
            random.choice(string.ascii_letters) for _ in range(3)
        )
        if download_id not in storage:
            return download_id


def valid_media(media: Message) -> bool:
    if media.video:
        return True
    if media.video_note:
        return True
    if media.animation:
        return True
    if media.document and media.document.mime_type:
        return media.document.mime_type.startswith("video/")
    return False


def human_bytes(
    num: Union[int, float],
    split: bool = False,
) -> Union[str, Tuple[float, str]]:
    base = 1024.0
    suffixes = ["B", "KB", "MB", "GB", "TB", "PB", "EB", "ZB", "YB"]

    for unit in suffixes:
        if abs(num) < base:
            if split:
                return round(num, 2), unit
            return f"{round(num, 2)} {unit}"
        num /= base

    if split:
        return round(num, 2), suffixes[-1]
    return f"{round(num, 2)} {suffixes[-1]}"


async def progress(
    cur: Union[int, float],
    tot: Union[int, float],
    start_time: float,
    status: str,
    snt: Message,
    c: UtubeBot,
    download_id: str,
):
    if not c.download_controller.get(download_id):
        raise StopTransmission

    try:
        elapsed_seconds = max(1, int(time.time() - start_time))

        if int(time.time()) % 5 == 0 or cur >= tot:
            await asyncio.sleep(1)

            speed_bps = cur / elapsed_seconds
            speed, unit = human_bytes(speed_bps, True)
            curr = human_bytes(cur)
            total = human_bytes(tot)

            remaining = max(0, tot - cur)
            eta_seconds = int(remaining / max(speed_bps, 1))
            eta = datetime.timedelta(seconds=eta_seconds)
            elapsed = datetime.timedelta(seconds=elapsed_seconds)

            percent = round((cur * 100) / tot, 2) if tot else 0

            text = (
                f"{status}\n\n"
                f"{percent}% done.\n"
                f"{curr} of {total}\n"
                f"Speed: {speed} {unit}/s\n"
                f"ETA: {eta}\n"
                f"Elapsed: {elapsed}"
            )

            await snt.edit_text(
                text=text,
                reply_markup=InlineKeyboardMarkup(
                    [[
                        InlineKeyboardButton(
                            "Cancel!🚫",
                            callback_data=f"cncl+{download_id}",
                        )
                    ]]
                ),
            )
    except StopTransmission:
        raise
    except Exception as exc:
        log.info(exc)


@UtubeBot.on_message(
    Filters.private & Filters.incoming & Filters.command("thumbnail") & Filters.user(Config.AUTH_USERS)
)
async def _thumbnail(c: UtubeBot, m: Message):
    """Reply to a photo/document image with /thumbnail, then run /upload on a video."""
    if not m.reply_to_message:
        await m.reply_text("Reply to a Telegram photo or image document with /thumbnail. Then reply to your video with /upload.", quote=True)
        return
    media = m.reply_to_message
    if not (media.photo or (media.document and (media.document.mime_type or "").startswith("image/"))):
        await m.reply_text("The replied message is not an image. Send a JPG/PNG thumbnail and reply to it with /thumbnail.", quote=True)
        return
    old = c.pending_thumbnails.pop(m.from_user.id, None)
    if old and os.path.isfile(old):
        os.remove(old)
    path = await media.download()
    if not path:
        await m.reply_text("Could not download the thumbnail image.", quote=True)
        return
    c.pending_thumbnails[m.from_user.id] = path
    await m.reply_text("✅ Thumbnail saved for your next /upload. It will be applied after the YouTube video finishes uploading. Send /cancelthumbnail to discard it.", quote=True)


@UtubeBot.on_message(
    Filters.private & Filters.incoming & Filters.command("cancelthumbnail") & Filters.user(Config.AUTH_USERS)
)
async def _cancel_thumbnail(c: UtubeBot, m: Message):
    path = c.pending_thumbnails.pop(m.from_user.id, None)
    if path and os.path.isfile(path):
        os.remove(path)
    await m.reply_text("Pending thumbnail cleared." if path else "No pending thumbnail.", quote=True)
