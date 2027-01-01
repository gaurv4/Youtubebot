import logging
import os
import sys

from pyrogram import filters
from pyrogram.types import Message

from ..config import Config
from ..utubebot import UtubeBot

log = logging.getLogger(__name__)


@UtubeBot.on_message(
    filters.private & filters.incoming & filters.command("restart") & filters.user(Config.BOT_OWNER),
    group=2,
)
async def _restart(c: UtubeBot, m: Message):
    await m.reply_text("♻️ Restarting the bot. Saved MongoDB data and YouTube connections will remain available.", quote=True)
    log.info("Restart requested by Telegram user %s", m.from_user.id)
    os.execl(sys.executable, sys.executable, "-m", "bot")
