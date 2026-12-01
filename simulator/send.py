#!/usr/bin/env python3
"""Call the table's MCP tools from the command line (what an AI agent would do).

    python simulator/send.py tools
    python simulator/send.py set_color r=255 g=0 b=120
    python simulator/send.py show_text text="HELLO" color=[0,255,200]
    python simulator/send.py set_effect effect=fire
    python simulator/send.py demo

Values are read as JSON where they parse (numbers, lists, true/false), otherwise as text.
Talks to http://127.0.0.1:8000/mcp by default; override with MCP_URL and MCP_AUTH_TOKEN.
"""
import json
import os
import sys
import time
import urllib.request

URL = os.environ.get("MCP_URL", "http://127.0.0.1:8000/mcp")
TOKEN = os.environ.get("MCP_AUTH_TOKEN", "local-dev-token")


def rpc(method, params=None, rid=1):
    body = json.dumps({"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}}).encode()
    req = urllib.request.Request(URL, body, {
        "Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream"})
    raw = urllib.request.urlopen(req, timeout=15).read().decode()
    for line in raw.splitlines():               # the server may answer as JSON or as one SSE event
        if line.startswith("data:"):
            raw = line[5:].strip()
            break
    return json.loads(raw)


def call_tool(name, **arguments):
    """Returns (is_error, text)."""
    res = rpc("tools/call", {"name": name, "arguments": arguments}).get("result", {})
    text = " ".join(c.get("text", "") for c in res.get("content", []))
    return bool(res.get("isError")), text


def heart_rows():
    art = ["..rr..rr..", ".rrrrrrrr.", "rrrrrrrrrr", "rrrrrrrrrr", ".rrrrrrrr.", "..rrrrrr..", "...rrrr...", "....rr...."]
    return ["." * 10] * 5 + art + ["." * 10] * 7


def ball_frames():
    frames = []
    for y in list(range(0, 18, 2)) + list(range(16, 0, -2)):
        rows = ["." * 10 for _ in range(20)]
        rows[y] = rows[y + 1] = "....cc...."
        frames.append(rows)
    return frames


def demo():
    steps = [
        ("Warm white, dim", "set_color", dict(r=255, g=147, b=41), 1.5),
        ("Brightness 150", "set_brightness", dict(brightness=150), 1),
        ("Scrolling text", "show_text", dict(text="HELLO TABLE", color=[0, 255, 200]), 9),
        ("A heart", "draw", dict(rows=heart_rows()), 2.5),
        ("Bouncing ball", "animate", dict(frames=ball_frames(), palette={"c": [0, 200, 255]}, fps=10), 4),
    ] + [(f"Effect: {e}", "set_effect", dict(effect=e), 3.5)
         for e in ("Rainbow", "Fire", "Plasma", "Aurora", "Rain", "Comet", "Fireworks", "Wave", "Twinkle")]
    for label, tool, args, wait in steps:
        err, text = call_tool(tool, **args)
        print(f"{'ERROR' if err else 'ok   '} {label}: {text}")
        time.sleep(wait)
    call_tool("set_color", r=255, g=147, b=41)


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd = argv[0]
    if cmd == "demo":
        demo()
        return 0
    if cmd == "tools":
        for t in rpc("tools/list")["result"]["tools"]:
            print(f"- {t['name']}: {t.get('description', '').splitlines()[0]}")
        return 0
    args = {}
    for kv in argv[1:]:
        k, _, v = kv.partition("=")
        try:
            args[k] = json.loads(v)
        except ValueError:
            args[k] = v
    err, text = call_tool(cmd, **args)
    print(("ERROR: " if err else "") + text)
    return 1 if err else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
