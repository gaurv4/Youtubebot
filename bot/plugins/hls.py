"""Download a non-DRM HLS stream and send the resulting video to Telegram."""
import asyncio
import ipaddress
import logging
import os
import socket
import tempfile
from urllib.parse import urlparse

import imageio_ffmpeg
from pyrogram import filters
from pyrogram.types import Message

from ..config import Config
from ..utubebot import UtubeBot

log = logging.getLogger(__name__)

def _validate_url(value: str) -> str:
    parsed = urlparse(value.strip())
    if parsed.scheme not in ("https", "http") or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Send a valid public HTTP(S) .m3u8 URL (no login credentials).")
    if parsed.port and parsed.port not in (80, 443):
        raise ValueError("Only standard HTTP/HTTPS ports are allowed.")
    host = parsed.hostname.lower()
    if host in ("localhost",) or host.endswith((".local", ".internal")):
        raise ValueError("Private/local stream hosts are not allowed.")
    try:
        addresses = {item[4][0] for item in socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))}
        if not addresses or any(not ipaddress.ip_address(addr).is_global for addr in addresses):
            raise ValueError("The stream host must resolve only to public IP addresses.")
    except socket.gaierror as exc:
        raise ValueError("Could not resolve the stream host.") from exc
    return value.strip()

@UtubeBot.on_message(filters.private & filters.incoming & filters.command("m3u8") & filters.user(Config.AUTH_USERS))
async def download_hls(c: UtubeBot, m: Message):
    if len(m.command) < 2:
        await m.reply_text("Usage: /m3u8 https://example.com/master.m3u8\nOnly streams you own or are authorized to download. DRM-protected streams are not supported.", quote=True)
        return
    try:
        url = _validate_url(m.command[1])
    except Exception as exc:
        await m.reply_text(f"❌ {exc}", quote=True)
        return

    status = await m.reply_text("⏬ Downloading HLS stream on the server…", quote=True)
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.TemporaryDirectory(prefix="utube-hls-") as folder:
        output = os.path.join(folder, "hls_download.mp4")
        command = [ffmpeg, "-y", "-nostdin", "-v", "error", "-protocol_whitelist",
                   "file,http,https,tcp,tls,crypto,data", "-i", url, "-c", "copy",
                   "-movflags", "+faststart", output]
        try:
            process = await asyncio.create_subprocess_exec(
                *command, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE
            )
            try:
                _, stderr = await asyncio.wait_for(process.communicate(), timeout=Config.HLS_TIMEOUT_SECONDS)
            except asyncio.TimeoutError:
                process.kill()
                await process.communicate()
                raise RuntimeError("HLS download timed out. Try a shorter stream.")
            if process.returncode != 0 or not os.path.isfile(output):
                detail = stderr.decode("utf-8", "ignore")[-1200:]
                raise RuntimeError("FFmpeg could not download this stream: " + detail)
            size_mb = os.path.getsize(output) / (1024 * 1024)
            if size_mb > Config.HLS_MAX_MB:
                raise RuntimeError(f"Downloaded file is {size_mb:.0f} MB; configured limit is {Config.HLS_MAX_MB} MB.")
            await status.edit_text(f"📤 Downloaded {size_mb:.1f} MB. Uploading to Telegram…")
            await m.reply_video(output, caption="✅ HLS stream downloaded and uploaded to Telegram.", supports_streaming=True)
            await status.delete()
        except Exception as exc:
            log.warning("HLS download failed", exc_info=True)
            await status.edit_text(f"❌ HLS operation failed: {str(exc)[:1500]}")
