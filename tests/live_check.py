"""Live end-to-end check over real MCP stdio. Hits TikTok, so it is not part of the offline suite.

Usage: python tests/live_check.py <public tiktok link> [frames]
"""

import asyncio
import base64
import glob
import os
import sys
import tempfile

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

SERVER = os.path.join(os.path.dirname(__file__), "..", "tiktok_watch_mcp.py")


async def main(url: str, frames: int) -> None:
    settings = {k: v for k, v in os.environ.items() if k.startswith("TIKTOK_")}
    params = StdioServerParameters(command=sys.executable, args=[SERVER], env=settings)
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        tools = sorted(t.name for t in (await session.list_tools()).tools)
        assert tools == ["tiktok_info", "tiktok_watch"], tools

        info = await session.call_tool("tiktok_info", {"url": url}, read_timeout_seconds=300)
        assert not info.is_error, info.content
        print(info.content[0].text, "\n")

        watch = await session.call_tool("tiktok_watch", {"url": url, "frames": frames}, read_timeout_seconds=1800)
        assert not watch.is_error, watch.content
        texts = [c for c in watch.content if c.type == "text"]
        images = [c for c in watch.content if c.type == "image"]
        print(texts[0].text)
        print(f"\n{len(images)} frame(s) returned")
        assert "Transcript (from" in texts[0].text
        assert len(images) == frames, len(images)
        for i, img in enumerate(images):
            with open(os.path.join(tempfile.gettempdir(), f"live-check-frame-{i}.jpg"), "wb") as f:
                f.write(base64.b64decode(img.data))

    leftovers = glob.glob(os.path.join(tempfile.gettempdir(), "tiktok-watch-*"))
    assert not leftovers, f"temp files left behind: {leftovers}"
    print("PASSED: no temp files left behind")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 3))
