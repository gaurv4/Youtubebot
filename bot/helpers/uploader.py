import asyncio
import logging
import os
import random
import time
import tempfile
import subprocess
import shutil

from .subtitles import extract_embedded_subtitles
from typing import Optional, Tuple

from ..config import Config
from ..youtube import GoogleAuth, YouTube
from .database import db

log = logging.getLogger(__name__)


class Uploader:
    def __init__(
        self,
        file: str,
        title: Optional[str] = None,
        user_id: Optional[int] = None,
        thumbnail_path: Optional[str] = None,
    ):
        self.file = file
        self.title = title
        self.user_id = user_id
        self.thumbnail_path = thumbnail_path
        self.video_category = {
            1: "Film & Animation",
            2: "Autos & Vehicles",
            10: "Music",
            15: "Pets & Animal",
            17: "Sports",
            19: "Travel & Events",
            20: "Gaming",
            22: "People & Blogs",
            23: "Comedy",
            24: "Entertainment",
            25: "News & Politics",
            26: "Howto & Style",
            27: "Education",
            28: "Science & Technology",
            29: "Nonprofits & Activism",
        }

    async def start(self, progress: callable = None, *args) -> Tuple[bool, str]:
        self.progress = progress
        self.args = args
        await self._upload()
        return self.status, self.message

    async def _upload(self) -> None:
        try:
            if not self.user_id:
                raise ValueError(
                    "Telegram user ID is required for YouTube upload."
                )

            loop = asyncio.get_running_loop()
            auth = GoogleAuth(
                Config.CLIENT_ID,
                Config.CLIENT_SECRET,
                Config.OAUTH_REDIRECT_URI,
            )

            credential_record = await db.get_credentials(self.user_id)
            if not credential_record or not credential_record.get("encrypted_credentials"):
                self.status = False
                self.message = (
                    "Upload failed because you have not authenticated YouTube. "
                    "Use /login first."
                )
                return

            auth.load_credentials(credential_record["encrypted_credentials"])
            google = await loop.run_in_executor(None, auth.authorize)
            # Persist refreshed access token/expiry; refresh token remains encrypted at rest.
            await db.save_credentials(
                self.user_id, auth.encrypt_credentials(auth.credentials),
                credential_record.get("account_name", "default"),
                credential_record.get("channel_id"), credential_record.get("channel_title")
            )

            if (
                Config.VIDEO_CATEGORY
                and Config.VIDEO_CATEGORY in self.video_category
            ):
                category_id = Config.VIDEO_CATEGORY
            else:
                category_id = random.choice(list(self.video_category))

            category_name = self.video_category[category_id]
            title = self.title if self.title else os.path.basename(self.file)
            title = (
                (
                    Config.VIDEO_TITLE_PREFIX
                    + title
                    + Config.VIDEO_TITLE_SUFFIX
                )
                .replace("<", "")
                .replace(">", "")[:100]
            )

            description = (
                Config.VIDEO_DESCRIPTION
                + "\nUploaded to YouTube with Telegram"
            )[:5000]

            privacy_status = Config.UPLOAD_MODE or "private"

            properties = {
                "title": title,
                "description": description,
                "category": category_id,
                "privacyStatus": privacy_status,
            }

            log.debug("YouTube upload payload for %s: %s", self.file, properties)

            youtube = YouTube(google)
            upload_started = time.time()

            def upload_progress(current, total):
                if self.progress and self.args:
                    future = asyncio.run_coroutine_threadsafe(
                        self.progress(current, total, upload_started, "Uploading to YouTube...", *self.args),
                        loop,
                    )
                    future.result(timeout=45)

            result = await loop.run_in_executor(
                None, youtube.upload_video, self.file, properties, upload_progress
            )

            video_id = result["id"]
            extras = []
            # YouTube Data API has no public endpoint for adding alternate audio tracks.
            # The original file is uploaded without transcoding, preserving its container streams.
            if self.thumbnail_path and os.path.isfile(self.thumbnail_path):
                try:
                    normalized_thumbnail = os.path.join(tempfile.gettempdir(), f"yt_thumb_{self.user_id}_{video_id}.jpg")
                    ffmpeg = shutil.which("ffmpeg")
                    if not ffmpeg:
                        raise RuntimeError("FFmpeg is not installed; cannot prepare the thumbnail.")
                    await loop.run_in_executor(
                        None, lambda: subprocess.run(
                            [ffmpeg, "-y", "-v", "error", "-i", self.thumbnail_path,
                             "-vf", "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2",
                             "-frames:v", "1", "-q:v", "3", normalized_thumbnail],
                            capture_output=True, text=True, timeout=120, check=True
                        )
                    )
                    if os.path.getsize(normalized_thumbnail) > 2 * 1024 * 1024:
                        raise RuntimeError("Prepared thumbnail exceeds YouTube's 2 MB limit.")
                    await loop.run_in_executor(None, youtube.upload_thumbnail, video_id, normalized_thumbnail)
                    extras.append("Custom thumbnail uploaded")
                    try:
                        os.remove(normalized_thumbnail)
                    except OSError:
                        pass
                except Exception as exc:
                    log.warning("Video %s uploaded but thumbnail failed: %s", video_id, exc, exc_info=True)
                    extras.append("Thumbnail upload failed (video is already uploaded)")

            try:
                with tempfile.TemporaryDirectory(prefix="utube-captions-") as work_dir:
                    tracks = await loop.run_in_executor(None, extract_embedded_subtitles, self.file, work_dir)
                    for track in tracks:
                        try:
                            await loop.run_in_executor(
                                None, youtube.upload_caption, video_id, track["path"],
                                track["language"], track["name"]
                            )
                            extras.append(f"Caption uploaded: {track['name']} ({track['language']})")
                        except Exception as exc:
                            log.warning("Caption upload failed for %s: %s", track.get("name"), exc, exc_info=True)
                            extras.append(f"Caption failed: {track['name']}")
                    if not tracks:
                        extras.append("No extractable soft subtitle tracks found in the video")
            except Exception as exc:
                log.warning("Subtitle extraction failed for %s: %s", video_id, exc, exc_info=True)
                extras.append("Could not extract embedded subtitles (video is already uploaded)")

            self.status = True
            try:
                await db.add_upload(self.user_id, title, video_id, "success")
            except Exception:
                # The YouTube upload already succeeded; do not misreport it as failed if history storage is temporarily unavailable.
                log.exception("Video %s uploaded but upload history could not be saved", video_id)
            self.message = (
                f"✅ <b>Upload completed!</b>\n\n"
                f"<b>Title:</b> {title}\n"
                f"<b>Link:</b> https://youtu.be/{video_id}\n"
                f"<b>Category:</b> {category_name}\n"
                + ("\n" + "\n".join(extras) if extras else "")
            )
        except Exception as exc:
            log.error(exc, exc_info=True)
            self.status = False
            self.message = (
                "❌ <b>Upload failed.</b>\n"
                "Please check your connection and YouTube authorization, then try again.\n"
                f"<code>{str(exc)[:700]}</code>"
            )
