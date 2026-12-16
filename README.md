# tiktok-watch-mcp

**Let Claude watch TikTok videos, on your own machine.** No TikTok account, no API key, no paid transcript service, and no video kept on disk.

Paste a TikTok link into Claude (or Cursor, or any MCP client) and ask "what's this video about?", "pull the hook and the call to action", or "is this claim right?". The server gives the model three things:

1. **Facts:** creator, caption, post date, length, views, likes, comments, shares, the sound used.
2. **A timed transcript** of what is said, like `[0:04] so here's the trick`.
3. **Still frames** spread across the video, so the model can see what is shown, not only what is said.

## Why this one

Other TikTok MCP servers send your links to a hosted service that wants an account or a paid key. This one runs fully locally:

- **Captions first.** If TikTok already has captions for the video, they are used and no media is fetched at all.
- **Local Whisper otherwise.** The smallest copy of the clip goes to a temp folder, is transcribed with [faster-whisper](https://github.com/SYSTRAN/faster-whisper), sampled for frames, and deleted in the same call.
- **Polite by default.** Requests to TikTok are spaced out (8 seconds apart by default), which lowers the chance of your IP address being rate-limited.
- **Public videos only.** It never asks for your TikTok login, so your account is never involved.

## Install

You need Python 3.11 or newer and [uv](https://docs.astral.sh/uv/).

**Claude Code**

```bash
claude mcp add tiktok-watch -- uvx --from git+https://github.com/Ayoolaxrp/tiktok-watch-mcp tiktok-watch-mcp
```

**Claude Desktop, Cursor and other MCP clients** (add to the client's MCP config file):

```json
{
  "mcpServers": {
    "tiktok-watch": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/Ayoolaxrp/tiktok-watch-mcp", "tiktok-watch-mcp"]
    }
  }
}
```

**From the terminal, without an MCP client:**

```bash
uvx --from git+https://github.com/Ayoolaxrp/tiktok-watch-mcp tiktok-watch-mcp "https://www.tiktok.com/@user/video/123"
```

The first video without captions downloads the Whisper model once (about 3 GB for `large-v3`). Set a smaller model below if that is too much.

## Tools

- `tiktok_info(url)`: the facts only. Fast, nothing downloaded.
- `tiktok_watch(url, frames=4)`: facts, transcript and up to 12 frames. Use `frames=0` for text only.

## Settings

Set these as environment variables in your MCP config if you want to change them:

- `TIKTOK_WHISPER_MODEL`: Whisper model, default `large-v3` (most accurate). `small` or `base` are much faster on slow machines.
- `TIKTOK_WHISPER_LANGUAGE`: language code such as `en`. Leave unset to auto-detect.
- `TIKTOK_WHISPER_THREADS`: CPU threads for Whisper, default `4`.
- `TIKTOK_MIN_GAP_SECONDS`: seconds between requests to TikTok, default `8`. Lowering it raises the chance of being rate-limited.

## Is this safe to use?

- **Your TikTok account:** not at risk. The server never logs in and only reads public videos.
- **Your IP address:** TikTok may slow down or challenge addresses that send many requests quickly. The built-in spacing lowers that risk but cannot remove it. Some connections also reach TikTok poorly without any rate limit, and then requests time out.
- **TikTok's terms:** TikTok's Terms of Service do not allow automated collection of content. This tool is meant for personal research and analysis of a few videos at a time. Do not use it to bulk-download, re-upload or redistribute other people's videos. You are responsible for how you use it.

## How it works

[yt-dlp](https://github.com/yt-dlp/yt-dlp) reads the public video page (with browser impersonation from curl-cffi) and gets the facts and any caption track. If there are no captions, the lowest-quality copy is fetched to a temp folder. faster-whisper turns the audio into text on your CPU, PyAV pulls evenly spaced frames, and the folder is deleted before the tool returns.

## Limits

- Private videos, and videos that need a login, are not supported.
- Whisper on a CPU is slow: a one-minute clip can take a few minutes with `large-v3`.
- TikTok changes its site often. If extraction breaks, updating yt-dlp usually fixes it: add `--refresh` after `uvx` once to pull the newest version.
- Comments are not read.

## Develop

```bash
python -m venv .venv
.venv/bin/pip install -e . pytest      # on Windows: .venv\Scripts\pip
.venv/bin/python -m pytest tests       # offline tests
.venv/bin/python tests/live_check.py "https://www.tiktok.com/@user/video/123"   # real end-to-end run over MCP
```

## Licence

MIT
