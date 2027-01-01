from pyrogram import filters as Filters
from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton, Message
from pyrogram.enums import ChatAction

from ..translations import Messages as tr
from ..config import Config
from ..utubebot import UtubeBot
from ..helpers.database import db


@UtubeBot.on_message(
    Filters.private
    & Filters.incoming
    & Filters.command("start")
    & Filters.user(Config.AUTH_USERS)
)
async def _start(c: UtubeBot, m: Message):
    await m.reply_chat_action(ChatAction.TYPING)
    await db.add_user(m.from_user.id)
    connected = await db.get_credentials(m.from_user.id)
    connection_text = "🟢 YouTube connected" if connected else "🔴 YouTube not connected — use /login"
    await m.reply_text(
        text=tr.START_MSG.format(m.from_user.first_name) + "\n\n" + connection_text + f"\n\nOwner: {Config.BOT_OWNER_NAME}",
        quote=True,
        disable_web_page_preview=True,
        reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton("How To Use Me", callback_data="help+1")]]
            + ([[InlineKeyboardButton("Project Channel", url=Config.PROJECT_CHANNEL_LINK)]] if Config.PROJECT_CHANNEL_LINK else [])
            + ([[InlineKeyboardButton("Support Group", url=Config.SUPPORT_CHAT_LINK)]] if Config.SUPPORT_CHAT_LINK else [])
            + [[InlineKeyboardButton("Login", callback_data="login_help")]]
        ),
    )
