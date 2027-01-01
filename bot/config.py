import datetime
import os
import re
import time


id_pattern = re.compile(r"^.\d+$")


class Config:
    BOT_TOKEN = os.environ.get("BOT_TOKEN")
    SESSION_NAME = os.environ.get("SESSION_NAME", "utubeitbot")
    API_ID = int(os.environ.get("API_ID", "0") or 0)
    API_HASH = os.environ.get("API_HASH")

    # Google OAuth client credentials.
    CLIENT_ID = os.environ.get("CLIENT_ID")
    CLIENT_SECRET = os.environ.get("CLIENT_SECRET")
    OAUTH_REDIRECT_URI = os.environ.get(
        "OAUTH_REDIRECT_URI",
        "http://127.0.0.1:8080/oauth2callback",
    )

    BOT_OWNER = int(os.environ.get("BOT_OWNER", "0") or 0)
    BOT_OWNER_NAME = os.environ.get("BOT_OWNER_NAME", "Bot Owner").strip() or "Bot Owner"
    PROJECT_CHANNEL_LINK = os.environ.get("PROJECT_CHANNEL_LINK", "").strip()
    SUPPORT_CHAT_LINK = os.environ.get("SUPPORT_CHAT_LINK", "").strip()

    BOT_START_TIME = time.time()
    BOT_START_DATETIME = datetime.datetime.now().strftime(
        "%B %d, %Y %I:%M:%S %p"
    )

    DB_NAME = os.environ.get("DB_NAME", "Utubeitbot")
    DB_URL = os.environ.get("DB_URL")
    SUPPORT_CHAT_LINK = os.environ.get("SUPPORT_CHAT_LINK")

    AUTH_USERS_TEXT = os.environ.get("AUTH_USERS", "")
    AUTH_USERS = ([BOT_OWNER] if BOT_OWNER else []) + (
        [
            int(user.strip())
            for user in AUTH_USERS_TEXT.split(",")
            if user.strip()
        ]
        if AUTH_USERS_TEXT
        else []
    )

    VIDEO_DESCRIPTION = (
        os.environ.get("VIDEO_DESCRIPTION", "")
        .replace("<", "")
        .replace(">", "")
    )
    VIDEO_CATEGORY = int(os.environ.get("VIDEO_CATEGORY", "0") or 0)
    VIDEO_TITLE_PREFIX = os.environ.get("VIDEO_TITLE_PREFIX", "")
    VIDEO_TITLE_SUFFIX = os.environ.get("VIDEO_TITLE_SUFFIX", "")
    DEBUG = os.environ.get("DEBUG", "").lower() in (
        "1",
        "true",
        "yes",
        "on",
    )

    UPLOAD_MODE = os.environ.get("UPLOAD_MODE", "").lower()
    if UPLOAD_MODE not in ("", "private", "public", "unlisted"):
        UPLOAD_MODE = ""

    # Fernet key used to encrypt Google OAuth tokens before storing them in MongoDB.
    OAUTH_ENCRYPTION_KEY = os.environ.get("OAUTH_ENCRYPTION_KEY", "").strip()
    DAILY_UPLOAD_LIMIT = max(1, int(os.environ.get("DAILY_UPLOAD_LIMIT", "6") or 6))
    HLS_MAX_MB = max(50, int(os.environ.get("HLS_MAX_MB", "500") or 500))
    HLS_TIMEOUT_SECONDS = max(60, int(os.environ.get("HLS_TIMEOUT_SECONDS", "7200") or 7200))
