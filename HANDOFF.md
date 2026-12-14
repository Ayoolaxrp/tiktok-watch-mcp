# Handoff

## Where we stopped (14 Dec 2026)

- Done: MCP server (`tiktok_watch_mcp.py`, mcp 2.x `MCPServer`), two tools, plain error messages, offline tests (11 pass), live stdio check script. Live: tiktok_info passed over MCP on 14 Dec; tiktok_watch reuses the first page load (one TikTok page hit per video).
- Next: run `tests/live_check.py` on a video that has TikTok captions (none found yet among recent public videos tested).
- Not done: comments, private videos, a demo GIF for the README.
