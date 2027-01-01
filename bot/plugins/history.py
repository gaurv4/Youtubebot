from datetime import timezone

from pyrogram import filters as Filters
from pyrogram.types import Message

from ..config import Config
from ..helpers.database import db
from ..utubebot import UtubeBot


@UtubeBot.on_message(
    Filters.private & Filters.incoming & Filters.command("history") & Filters.user(Config.AUTH_USERS)
)
async def upload_history(c: UtubeBot, m: Message):
    records = await db.recent_uploads(m.from_user.id, limit=10)
    if not records:
        await m.reply_text("📭 You don't have any recorded successful uploads yet.", quote=True)
        return

    lines = ["📚 <b>Your recent uploads</b>", ""]
    for index, item in enumerate(records, 1):
        created = item.get("created_at")
        if created:
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            stamp = created.strftime("%d %b %Y, %H:%M UTC")
        else:
            stamp = "Date unavailable"
        title = (item.get("title") or "Untitled")[:90]
        video_id = item.get("video_id")
        link = f'https://youtu.be/{video_id}' if video_id else "Link unavailable"
        lines.append(f"<b>{index}.</b> {title}\n{stamp}\n{link}")
    await m.reply_text("\n\n".join(lines), quote=True, disable_web_page_preview=True)
