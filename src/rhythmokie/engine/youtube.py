"""Download an individual video's audio with the standard yt-dlp library."""

import time
from pathlib import Path
from typing import Callable

from rhythmokie.engine.audio import MAX_SECONDS
from rhythmokie.engine.progress import clamp_percent, progress_update
from rhythmokie.library import youtube_url


def download_audio(
    url: str,
    directory: Path,
    report: Callable[[str], None],
) -> tuple[Path, str]:
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadError

    song_id, url = youtube_url(url)
    directory.mkdir(parents=True, exist_ok=True)
    last_update = 0.0
    rejected = []

    def progress(event):
        nonlocal last_update
        now = time.monotonic()
        if event.get("status") == "downloading" and now - last_update >= 0.5:
            total = event.get("total_bytes") or event.get("total_bytes_estimate")
            downloaded = event.get("downloaded_bytes")
            if total and downloaded is not None:
                percent = clamp_percent(float(downloaded) * 100 / float(total))
                progress_update(report, percent, "Downloading audio…")
            else:
                progress_update(report, 0, "Downloading audio…")
            last_update = now

    def match(info, *, incomplete=False):
        message = None
        if info.get("is_live") or info.get("live_status") in ("is_live", "is_upcoming"):
            message = "Please use a finished song, rather than a live/upcoming stream."
        elif (info.get("duration") or 0) > MAX_SECONDS:
            message = "Please use a song shorter than 30 minutes."
        if message:
            rejected.append(message)
        return message

    options = {
        "format": "bestaudio",
        "outtmpl": str(directory / "source.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "noprogress": True,
        "socket_timeout": 30,
        "retries": 2,
        "fragment_retries": 2,
        "progress_hooks": [progress],
        "match_filter": match,
        "max_filesize": 300 * 1024 * 1024,
    }
    progress_update(report, 0, "Getting YouTube audio…")
    try:
        with YoutubeDL(options) as downloader:
            info = downloader.extract_info(url, download=True)
            if rejected:
                raise ValueError(rejected[-1])
            if not info or info.get("_type", "video") != "video" or info.get("id") != song_id:
                raise ValueError("This link did not return an individual YouTube video.")
            downloads = info.get("requested_downloads") or []
            filename = downloads[0].get("filepath") if downloads else None
            path = Path(filename or downloader.prepare_filename(info)).resolve()
            if not path.is_relative_to(directory.resolve()) or not path.is_file():
                raise ValueError("YouTube audio was not downloaded. Check the link and try again.")
            if path.stat().st_size == 0:
                raise ValueError("Downloaded audio is empty.")
            progress_update(report, 100, "Downloaded audio.")
            return path, str(info.get("title") or song_id)
    except DownloadError as error:
        raise RuntimeError(f"YouTube download failed: {error}") from error
