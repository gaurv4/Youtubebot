import logging
import re

from pyrogram import filters as Filters
from pyrogram.enums import ChatAction
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

from ..config import Config
from ..utubebot import UtubeBot
from ..youtube import GoogleAuth
from ..helpers.database import db

log = logging.getLogger(__name__)


@UtubeBot.on_message(
    Filters.private
    & Filters.incoming
    & Filters.command("login")
    & Filters.user(Config.AUTH_USERS)
)
async def _login(c: UtubeBot, m: Message) -> None:
    await m.reply_chat_action(ChatAction.TYPING)

    try:
        auth = GoogleAuth(
            Config.CLIENT_ID,
            Config.CLIENT_SECRET,
            Config.OAUTH_REDIRECT_URI,
        )
        account_name = re.sub(r"[^a-z0-9_-]", "", m.command[1].strip().lower())[:32] if len(m.command) > 1 else "default"
        account_name = account_name or "default"
        url = auth.GetAuthUrl(m.from_user.id, account_name)

        await m.reply_text(
            f"🔐 <b>Connect YouTube account: {account_name}</b>\n\n"
            "Open the button below and sign in to the Google account that owns "
            "your YouTube channel.\n\n"
            "After Google finishes authorization, it will redirect back "
            "automatically and the bot will confirm the connection.",
            quote=True,
            reply_markup=InlineKeyboardMarkup(
                [[InlineKeyboardButton("🔗 Authorize YouTube", url=url)]]
            ),
        )
    except Exception as exc:
        log.error("Unable to start Google OAuth", exc_info=True)
        await m.reply_text(f"❌ Error starting YouTube authorization: {exc}", True)


@UtubeBot.on_callback_query(
    Filters.create(lambda _, __, query: query.data == "login_help")
)
async def login_help_callback(c: UtubeBot, q) -> None:
    await q.answer()
    await q.message.reply_text("🔐 Use /login to connect your YouTube account. Your encrypted Google credentials are stored in MongoDB and survive Render restarts.")


@UtubeBot.on_message(
    Filters.private
    & Filters.incoming
    & Filters.command("authorise")
    & Filters.user(Config.AUTH_USERS)
)
async def _auth(c: UtubeBot, m: Message) -> None:
    await m.reply_text(
        "ℹ️ Authorization codes are no longer copied through Telegram. "
        "Use /login and complete the Google authorization in your browser.",
        True,
    )


@UtubeBot.on_message(
    Filters.private
    & Filters.incoming
    & Filters.command("save_auth_data")
    & Filters.user(Config.AUTH_USERS)
)
async def _save_auth_data(c: UtubeBot, m: Message) -> None:
    await m.reply_text(
        "For security, OAuth refresh tokens are no longer sent through Telegram. "
        "Use /login to connect or reconnect your YouTube account.",
        True,
    )


@UtubeBot.on_message(
    Filters.private & Filters.incoming & Filters.command("logout") & Filters.user(Config.AUTH_USERS)
)
async def _logout(c: UtubeBot, m: Message) -> None:
    account_name = re.sub(r"[^a-z0-9_-]", "", m.command[1].strip().lower()) if len(m.command) > 1 else await db.get_active_account(m.from_user.id)
    await db.delete_credentials(m.from_user.id, account_name)
    await m.reply_text(f"🔌 Account <b>{account_name}</b> has been disconnected. Use /login {account_name} to connect it again.", quote=True)


@UtubeBot.on_message(
    Filters.private & Filters.incoming & Filters.command("accounts") & Filters.user(Config.AUTH_USERS)
)
async def _accounts(c: UtubeBot, m: Message) -> None:
    accounts = await db.list_accounts(m.from_user.id)
    if not accounts:
        await m.reply_text("No YouTube accounts connected. Use /login [optional_name].", quote=True)
        return
    active = await db.get_active_account(m.from_user.id)
    lines = ["<b>Your connected YouTube accounts</b>"]
    for item in accounts:
        name = item.get("account_name", "default")
        mark = "🟢" if name == active else "⚪"
        lines.append(f"{mark} <b>{name}</b>")
    lines.append("\nSwitch with /useaccount account_name")
    await m.reply_text("\n".join(lines), quote=True)


@UtubeBot.on_message(
    Filters.private & Filters.incoming & Filters.command("useaccount") & Filters.user(Config.AUTH_USERS)
)
async def _use_account(c: UtubeBot, m: Message) -> None:
    if len(m.command) < 2:
        await m.reply_text("Usage: /useaccount account_name", quote=True)
        return
    name = re.sub(r"[^a-z0-9_-]", "", m.command[1].strip().lower())[:32]
    if await db.set_active_account(m.from_user.id, name):
        await m.reply_text(f"✅ Active YouTube account set to <b>{name}</b>.", quote=True)
    else:
        await m.reply_text(f"❌ Account <b>{name}</b> was not found. Use /accounts to see connected accounts.", quote=True)


async def handle_oauth_callback(bot: UtubeBot, code: str, state: str) -> None:
    user_id, account_name, credentials = GoogleAuth.complete_callback(code, state)

    auth = GoogleAuth(
        Config.CLIENT_ID,
        Config.CLIENT_SECRET,
        Config.OAUTH_REDIRECT_URI,
    )
    auth.credentials = credentials

    encrypted = auth.encrypt_credentials(credentials)
    await db.save_credentials(user_id, encrypted, account_name)

    try:
        await bot.send_message(
            user_id,
            "✅ <b>YouTube authorization successful!</b>\n\n"
            f"Account <b>{account_name}</b> is connected. Encrypted credentials are saved in MongoDB and restored after Render restarts. Reply to a video and use /upload.",
        )
    except Exception:
        log.warning(
            "Could not notify Telegram user %s",
            user_id,
            exc_info=True,
        )

    log.info(
        "YouTube OAuth authorization completed for Telegram user %s",
        user_id,
    )
