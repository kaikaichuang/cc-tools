#!/usr/bin/env python3
"""ccline: Claude Code status line with context use and a prompt-cache countdown.

    ctx: 70k/1000k (7%) | cache: warm 52m left (sent 12:23)

The cache timer works like VS Code's: it restarts whenever the main agent sends a request.
The send time is the last main-thread "api-request" entry of the session transcript, and the TTL
comes from that request's cache_control. Subagent requests are kept in other files, so they do not
reset it; their result does, because the main agent sends a request when it arrives.
(The status line's own prompt_cache.expires_at missed those requests and went null after interrupts.)

Each new send time is appended to cache.log in ~/.local/share/ccline (or $CCLINE_DIR).
Claude Code runs this from settings.json:
    "statusLine": {"type": "command", "command": "python3 .../ccline.py", "refreshInterval": 5}
"""
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

DATA = Path(os.environ.get("CCLINE_DIR") or Path.home() / ".local/share/ccline")
TTL = {"5m": 300, "1h": 3600}
MARKS = (b'"type":"api-request"', b'"querySource":"repl_main_thread')


def ctx_text(info):
    c = info.get("context_window") or {}
    if c.get("used_percentage") is None:
        return "ctx: --"
    used, size = c.get("total_input_tokens") or 0, c.get("context_window_size") or 0
    return f"ctx: {used // 1000}k/{size // 1000}k ({int(c['used_percentage'])}%)"


def last_request(transcript, block=1 << 20):
    """The newest main-thread api-request entry, read backwards so long transcripts stay cheap."""
    with open(transcript, "rb") as f:
        end = f.seek(0, os.SEEK_END)
        tail = b""
        while end > 0:
            start = max(0, end - block)
            f.seek(start)
            chunk = f.read(end - start) + tail
            lines = chunk.split(b"\n")
            tail = lines.pop(0) if start > 0 else b""  # may be cut mid-line: finish it next round
            for line in reversed(lines):
                if all(m in line for m in MARKS):
                    try:
                        return json.loads(line)
                    except ValueError:  # still being written
                        continue
            end = start
    return None


def cache_text(info):
    transcript = info.get("transcript_path") or ""
    if not os.path.isfile(transcript):
        return ""
    req = last_request(transcript)
    if not req or not req.get("timestamp"):
        return ""
    sent = datetime.fromisoformat(req["timestamp"].replace("Z", "+00:00")).timestamp()
    ttls = [c.get("value", {}).get("ttl") for c in req.get("cacheControl") or [] if isinstance(c, dict)]
    ttl = ([t for t in ttls if t] or ["1h"])[-1]
    log_send(info, sent, ttl)

    left = sent + TTL.get(ttl, 3600) - time.time()
    at = time.strftime("%H:%M", time.localtime(sent))
    if left <= 0:
        return f"\033[31mcache: cold\033[0m (last {at})"
    color = 31 if left <= 300 else 33 if left <= 600 else 32
    return f"\033[{color}mcache: warm {int((left + 59) // 60)}m left\033[0m (sent {at})"


def log_send(info, sent, ttl):
    """Append a line to cache.log when this session's send time changes (to see what refreshed it)."""
    sid = info.get("session_id") or "-"
    state = DATA / "state" / sid
    if state.is_file() and state.read_text() == str(int(sent)):
        return
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(str(int(sent)))
    with (DATA / "cache.log").open("a") as f:
        f.write(f"{time.strftime('%F %T')} session={sid} name={info.get('session_name') or '-'} "
                f"request={time.strftime('%T', time.localtime(sent))} ttl={ttl}\n")


def main():
    try:
        info = json.load(sys.stdin)
    except ValueError:
        info = {}
    parts = [ctx_text(info)]
    try:
        cache = cache_text(info)
    except (OSError, ValueError):  # unreadable transcript or an unexpected format: show ctx only
        cache = ""
    if cache:
        parts.append(cache)
    print(" | ".join(parts))


if __name__ == "__main__":
    main()
