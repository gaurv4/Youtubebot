"""Extract embedded, selectable subtitle tracks for YouTube captions API."""
import json
import os
import shutil
import subprocess
from typing import List, Dict


def _probe(video_path: str) -> list:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe is not installed. Install FFmpeg on the hosting service.")
    result = subprocess.run(
        [ffprobe, "-v", "error", "-select_streams", "s", "-show_entries",
         "stream=index:stream_tags=language,title", "-of", "json", video_path],
        capture_output=True, text=True, timeout=120, check=True,
    )
    return json.loads(result.stdout or "{}").get("streams", [])


def extract_embedded_subtitles(video_path: str, work_dir: str) -> List[Dict[str, str]]:
    """Extract supported text subtitle streams; image subtitles are skipped by FFmpeg."""
    streams = _probe(video_path)
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg is not installed. Install FFmpeg on the hosting service.")
    tracks = []
    for position, stream in enumerate(streams):
        stream_index = stream.get("index")
        tags = stream.get("tags", {}) or {}
        language = str(tags.get("language", "en")).lower().split("-")[0]
        language_map = {
            "eng": "en", "spa": "es", "fra": "fr", "fre": "fr", "deu": "de",
            "ger": "de", "ita": "it", "por": "pt", "rus": "ru", "jpn": "ja",
            "kor": "ko", "chi": "zh", "zho": "zh", "ara": "ar", "hin": "hi",
            "tam": "ta", "tel": "te", "urd": "ur", "ben": "bn", "mar": "mr",
            "guj": "gu", "pan": "pa", "mal": "ml", "ind": "id", "vie": "vi",
            "tha": "th", "tur": "tr", "pol": "pl", "nld": "nl", "dut": "nl",
            "swe": "sv", "dan": "da", "nor": "no", "fin": "fi", "ell": "el",
            "gre": "el", "heb": "he", "ukr": "uk", "ron": "ro", "rum": "ro",
        }
        language = language_map.get(language, language)
        if len(language) != 2 or not language.isalpha():
            language = "en"
        name = str(tags.get("title") or f"Embedded subtitles {position + 1}")[:150]
        output = os.path.join(work_dir, f"caption_{position + 1}.srt")
        try:
            subprocess.run(
                [ffmpeg, "-y", "-v", "error", "-i", video_path, "-map", f"0:{stream_index}",
                 "-c:s", "srt", output], capture_output=True, text=True, timeout=300, check=True,
            )
            if os.path.isfile(output) and os.path.getsize(output) > 0:
                tracks.append({"path": output, "language": language, "name": name})
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            # Bitmap subtitle formats (e.g. PGS/VobSub) cannot be converted to SRT this way.
            continue
    return tracks
