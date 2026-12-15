# Handoff

## Where we stopped (15 Dec 2026)

- Public at https://github.com/Ayoolaxrp/tiktok-watch-mcp, release v0.1.0, topics set.
- Verified: 11 offline tests (Python 3.11 and 3.14 on GitHub), live end-to-end MCP run on GitHub Actions (facts, Whisper transcript, 3 frames, no temp files left), Whisper and frames on a real local TikTok clip.
- Live checks from a home connection get throttled by TikTok after about ten quick requests; run them on GitHub instead: `gh workflow run tests.yml -f live_url=<public tiktok link>`.
- Not done: demo GIF in the README, Glama listing, awesome-mcp-servers submissions, the caption path (no public video with TikTok captions found yet), comments.
