import pytest
from mcp.server.mcpserver.exceptions import ToolError

from tiktok_watch_mcp import check_url, describe, vtt_to_text

VTT = """WEBVTT

1
00:00:00.000 --> 00:00:02.500
Hello <b>everyone</b>

2
00:00:02.500 --> 00:00:04.000
Hello everyone

3
00:01:05.100 --> 00:01:07.000
Last line
"""


def test_vtt_to_text_keeps_times_and_drops_repeats():
    assert vtt_to_text(VTT) == "[0:00] Hello everyone\n[1:05] Last line"


@pytest.mark.parametrize("url", [
    "https://www.tiktok.com/@nasa/video/7300000000000000000",
    "https://vm.tiktok.com/ZMabc123/",
    "https://vt.tiktok.com/ZSabc/",
])
def test_accepts_tiktok_links(url):
    assert check_url(f"  {url} ") == url


@pytest.mark.parametrize("url", [
    "http://www.tiktok.com/@a/video/1",
    "https://evil.com/?u=https://www.tiktok.com/@a/video/1",
    "https://tiktok.com.evil.com/x",
    "file:///etc/passwd",
    "https://www.tiktok.com/@a/video/1 --exec calc",
])
def test_rejects_other_links(url):
    with pytest.raises(ToolError):
        check_url(url)


def test_describe_handles_missing_fields():
    text = describe({"webpage_url": "https://www.tiktok.com/@a/video/1", "uploader": "a", "view_count": 1234})
    assert "Views: 1,234" in text and "Likes: unknown" in text and "Posted: unknown" in text


def test_slow_tiktok_gives_plain_message():
    import yt_dlp
    from tiktok_watch_mcp import ydl_call

    def boom(ydl):
        raise yt_dlp.utils.DownloadError("ERROR: Connection timed out after 60002 milliseconds")

    with pytest.raises(ToolError, match="Wait 15 to 30 minutes"):
        ydl_call({"quiet": True}, boom)
