# Telegram YouTube Uploader Bot — Render Free + MongoDB Atlas

A lightweight Telegram bot for uploading Telegram videos to YouTube, extracting supported embedded subtitle tracks as YouTube captions, applying a custom thumbnail, and downloading public non-DRM HLS (`.m3u8`) streams to Telegram.

## Features

- Google OAuth credentials encrypted with Fernet and stored in MongoDB Atlas.
- Multiple YouTube accounts per Telegram user (`/login name`, `/accounts`, `/useaccount name`).
- Resumable YouTube video uploads and upload history.
- Extracts text-based embedded subtitle tracks with FFmpeg and uploads them as YouTube captions after the video upload. Bitmap subtitle formats (PGS/VobSub) may not be extract.
- Optional custom thumbnail: reply to a Telegram photo/JPG/PNG with `/thumbnail`, then reply to the video with `/upload`.
- `/m3u8 URL` downloads a supported public HLS stream on the server and sends the MP4 to Telegram. DRM-protected streams and login-protected sources are not supported.
- No Redis, worker queue, or paid database required. Temporary media is stored only during processing; MongoDB stores OAuth credentials and upload history.

## Important YouTube limitations

- The original video file is uploaded without transcoding by this bot, so its embedded audio streams are passed to YouTube in the source container. However, YouTube's public Data API does **not** provide an endpoint to create or attach alternate-language audio tracks. Uploading a file with multiple audio tracks therefore does not guarantee that YouTube will expose all tracks. Use YouTube Studio's multi-language audio feature manually if it is available for your channel.
- Soft embedded subtitle tracks that FFmpeg can extract are uploaded as caption tracks. Hardcoded/burned-in subtitles are already part of the picture and cannot become selectable caption tracks. Some image-based subtitle formats cannot be converted automatically.
- A video upload can succeed even if a thumbnail or caption operation fails; the bot reports these separately.

## Render Free deployment

1. Push this folder to a GitHub repository you control.
2. Create a Render **Web Service** from that repository. The included `render.yaml` installs FFmpeg and Python requirements.
3. Create a MongoDB Atlas database/user and allow your Render service to connect.
4. Configure the environment variables below in Render.
5. Set the Google OAuth callback to `https://YOUR-SERVICE.onrender.com/oauth2callback` in Google Cloud Console and enable YouTube Data API v3.
6. Deploy, open the bot in Telegram, and run `/start`, then `/login`.

### Required environment variables

| Variable | Purpose |
|---|---|
| `BOT_TOKEN` | Telegram bot token from BotFather |
| `API_ID`, `API_HASH` | Telegram API credentials from my.telegram.org |
| `BOT_OWNER` | **Your Telegram numeric user ID**; this is the owner/admin allowlist entry |
| `CLIENT_ID`, `CLIENT_SECRET` | Google OAuth web-app credentials |
| `OAUTH_REDIRECT_URI` | Exact HTTPS Render callback URL ending in `/oauth2callback` |
| `DB_URL` | MongoDB Atlas connection string |
| `OAUTH_ENCRYPTION_KEY` | Stable Fernet key used to encrypt OAuth tokens |

Generate the encryption key once:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Keep the key secret and stable. If it changes, saved OAuth tokens cannot be decrypted. Never commit it to Git.

### Optional environment variables

- `BOT_OWNER_NAME`: owner display label shown in bot information (set this to your preferred name).
- `AUTH_USERS`: additional Telegram numeric IDs, comma-separated.
- `PROJECT_CHANNEL_LINK`, `SUPPORT_CHAT_LINK`: your own optional Telegram links.
- `DB_NAME`: MongoDB database name (default `Utubeitbot`).
- `UPLOAD_MODE`: `private` (default), `unlisted`, or `public`.
- `VIDEO_DESCRIPTION`, `VIDEO_CATEGORY`, `VIDEO_TITLE_PREFIX`, `VIDEO_TITLE_SUFFIX`: YouTube upload defaults.
- `DAILY_UPLOAD_LIMIT`: app-level upload guard (default `6`).
- `HLS_MAX_MB`: maximum HLS download size in MB (default `500`).
- `HLS_TIMEOUT_SECONDS`: HLS download timeout (default `7200`).
- `DEBUG`: set `true` for debug logs.

## Bot commands

- `/start` — show bot status.
- `/help` — usage guide.
- `/login [account_name]` — connect a YouTube account.
- `/accounts` — list connected accounts.
- `/useaccount account_name` — select an account.
- `/logout [account_name]` — disconnect an account.
- `/upload [title]` — reply to a Telegram video with this command to upload it to YouTube.
- `/thumbnail` — reply to a photo/image with this command to use it as the thumbnail for the next upload.
- `/cancelthumbnail` — discard the pending thumbnail.
- `/m3u8 https://host/path/master.m3u8` — download a public, non-DRM HLS stream and send it to Telegram. Use only content you own or are authorized to download.
- `/history` — recent successful YouTube uploads.

## OAuth scope change

This build requests `youtube.force-ssl` so it can upload videos, captions and thumbnails. Existing Google connections created with the earlier upload-only scope must be re-authorized once: run `/logout` then `/login` (or use the account name explicitly). Credentials continue to be encrypted and stored in MongoDB.

## Render Free notes

Render Free can sleep when idle and its filesystem is ephemeral. Long downloads/uploads may be interrupted by a restart or sleep; the bot cannot make Render Free always-on. HLS files and Telegram video files are temporary and are removed after processing. MongoDB holds durable OAuth credentials and history.

## Ownership, branding and license

Set `BOT_OWNER` to your Telegram ID and `BOT_OWNER_NAME` to your chosen display name. Remove or replace the optional project/support links with links you control. The old hard-coded Telegram admin ID and upstream promotional links have been removed from the bot runtime.

This repository is a modified version of an upstream project and retains its `LICENSE` file and applicable copyright notices. Under GPL-3.0, modifications may be redistributed, but existing authorship/copyright notices must not be falsely reassigned. Add your own copyright notice for your modifications only if appropriate.
