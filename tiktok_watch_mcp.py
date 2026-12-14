"""TikTok Watch MCP: let Claude (or any MCP client) watch public TikTok videos.

Runs on your own machine. No TikTok account, no API key, no paid service.
Captions are used when TikTok has them; otherwise the clip goes to a temp
folder, is transcribed locally with Whisper, sampled for frames, and deleted.
"""

import io
import os
import re
import shutil
import sys
import tempfile
import threading
import time

import yt_dlp
from mcp.server.mcpserver import Image, MCPServer
from mcp.server.mcpserver.exceptions import ToolError

mcp = MCPServer("tiktok-watch")

MIN_GAP = float(os.environ.get("TIKTOK_MIN_GAP_SECONDS", "8"))
WHISPER_MODEL = os.environ.get("TIKTOK_WHISPER_MODEL", "large-v3")
WHISPER_LANGUAGE = os.environ.get("TIKTOK_WHISPER_LANGUAGE") or None  # None = auto-detect
WHISPER_THREADS = int(os.environ.get("TIKTOK_WHISPER_THREADS", "4"))

URL_RE = re.compile(r"^https://((www|m|vm|vt)\.)?tiktok\.com/\S+$")
YDL_BASE = {"quiet": True, "no_warnings": True, "socket_timeout": 60, "retries": 3,
            "noplaylist": True, "skip_download": True}

_lock = threading.Lock()
_last_request = 0.0
_whisper = None


def check_url(url: str) -> str:
    url = url.strip()
    if not URL_RE.match(url):
        raise ToolError("Only public tiktok.com video links are accepted.")
    return url


def throttle() -> None:
    """Space out requests so TikTok does not rate-limit your IP address."""
    global _last_request
    with _lock:
        wait = _last_request + MIN_GAP - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last_request = time.monotonic()


SLOW_SIGNS = ("timed out", "too slow", "429", "403", "connection closed", "rate")


def ydl_call(opts: dict, fn):
    """Run yt-dlp and turn its failures into messages a person can act on."""
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            return fn(ydl)
    except (yt_dlp.utils.DownloadError, yt_dlp.networking.exceptions.RequestError) as e:
        msg = str(e)
        if any(sign in msg.lower() for sign in SLOW_SIGNS):
            raise ToolError("TikTok is not answering right now. This usually means it is slowing down your "
                            "internet address after many requests. Wait 15 to 30 minutes and try again.") from e
        raise ToolError("TikTok could not open this video. It may be private, deleted or blocked in your "
                        f"country. Details: {msg[:200]}") from e


def vtt_to_text(vtt: str) -> str:
    """Turn a WebVTT caption file into '[m:ss] line' text, dropping repeats."""
    out, stamp, last = [], "", None
    for line in vtt.splitlines():
        line = line.strip()
        m = re.match(r"(?:(\d+):)?(\d+):(\d+)[.,]\d+\s*-->", line)
        if m:
            h, mnt, s = int(m.group(1) or 0), int(m.group(2)), int(m.group(3))
            stamp = f"[{h * 60 + mnt}:{s:02d}]"
            continue
        if not line or line == "WEBVTT" or line.isdigit() or line.startswith(("NOTE", "Kind:", "Language:")):
            continue
        text = re.sub(r"<[^>]+>", "", line)
        if text != last:
            out.append(f"{stamp} {text}".strip())
            last = text
    return "\n".join(out)


def fetch_info(url: str) -> dict:
    throttle()
    return ydl_call(YDL_BASE, lambda ydl: ydl.extract_info(url, download=False))


def describe(info: dict) -> str:
    def n(key):
        v = info.get(key)
        return f"{v:,}" if isinstance(v, int) else "unknown"

    date = info.get("upload_date") or ""
    lines = [
        f"Link: {info.get('webpage_url')}",
        f"Creator: @{info.get('uploader')} ({info.get('creator') or info.get('channel') or ''})",
        f"Posted: {date[:4]}-{date[4:6]}-{date[6:]}" if date else "Posted: unknown",
        f"Length: {info.get('duration')} seconds",
        f"Views: {n('view_count')} | Likes: {n('like_count')} | Comments: {n('comment_count')} | Shares: {n('repost_count')}",
        f"Sound: {info.get('track') or 'unknown'} by {info.get('artist') or 'unknown'}",
        f"Caption: {info.get('description') or info.get('title') or ''}",
        f"Cover image: {info.get('thumbnail')}",
    ]
    return "\n".join(lines)


def captions(info: dict) -> str | None:
    subs = info.get("subtitles") or {}
    if not subs:
        return None
    lang = WHISPER_LANGUAGE if WHISPER_LANGUAGE in subs else next(
        (k for k in subs if k.lower().startswith("en")), next(iter(subs)))
    track = next((f for f in subs[lang] if f.get("ext") == "vtt"), subs[lang][0])
    throttle()
    raw = ydl_call(YDL_BASE, lambda ydl: ydl.urlopen(track["url"]).read().decode("utf-8", "replace"))
    return vtt_to_text(raw) or None


def download_clip(info: dict, folder: str) -> str:
    """Smallest file that still has picture and sound; deleted by the caller.

    Reuses the page already read by fetch_info, so TikTok sees one page load per video.
    """
    throttle()
    opts = {**YDL_BASE, "skip_download": False, "format": "worst[vcodec!=none][acodec!=none]/worst",
            "outtmpl": os.path.join(folder, "clip.%(ext)s")}
    return ydl_call(opts, lambda ydl: ydl.prepare_filename(ydl.process_ie_result(dict(info), download=True)))


def transcribe(path: str) -> str:
    global _whisper
    from faster_whisper import WhisperModel  # slow import, only when needed
    if _whisper is None:
        _whisper = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8", cpu_threads=WHISPER_THREADS)
    segments, _ = _whisper.transcribe(path, language=WHISPER_LANGUAGE, beam_size=5, vad_filter=True)
    return "\n".join(f"[{int(s.start) // 60}:{int(s.start) % 60:02d}] {s.text.strip()}" for s in segments)


def sample_frames(path: str, count: int) -> list[bytes]:
    import av
    with av.open(path) as box:
        stream = box.streams.video[0]
        duration = float(box.duration or 0) / 1_000_000 or 10.0
        frames = []
        for i in range(count):
            target = duration * (i + 0.5) / count
            box.seek(int(target * 1_000_000), any_frame=False, backward=True)
            frame = next(box.decode(stream), None)
            if frame is None:
                continue
            img = frame.to_image()
            img.thumbnail((540, 960))
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=80)
            frames.append(buf.getvalue())
        return frames


@mcp.tool()
def tiktok_info(url: str) -> str:
    """Facts about a public TikTok video (creator, caption, views, likes, sound, date) without downloading it."""
    return describe(fetch_info(check_url(url)))


@mcp.tool()
def tiktok_watch(url: str, frames: int = 4) -> list:
    """Watch a public TikTok video: facts, a timed transcript of what is said, and still frames of what is shown.

    Uses TikTok's own captions when they exist. Otherwise the clip is fetched to a temp folder,
    transcribed locally with Whisper, and deleted. Set frames=0 to skip pictures.
    """
    url = check_url(url)
    frames = max(0, min(int(frames), 12))
    info = fetch_info(url)
    transcript = captions(info)
    source = "TikTok captions"
    shots: list[bytes] = []
    if transcript is None or frames:
        folder = tempfile.mkdtemp(prefix="tiktok-watch-")
        try:
            clip = download_clip(info, folder)
            if transcript is None:
                transcript = transcribe(clip) or "(no speech found)"
                source = f"local Whisper ({WHISPER_MODEL})"
            if frames:
                shots = sample_frames(clip, frames)
        finally:
            shutil.rmtree(folder, ignore_errors=True)  # nothing is kept on disk
    text = f"{describe(info)}\n\nTranscript (from {source}):\n{transcript}"
    return [text] + [Image(data=b, format="jpeg") for b in shots]


def main() -> None:
    # `tiktok-watch-mcp <link>` prints the facts and transcript; with no link it runs as an MCP server.
    if len(sys.argv) > 1:
        print(tiktok_watch(sys.argv[1], frames=0)[0])
    else:
        mcp.run()


if __name__ == "__main__":
    main()
