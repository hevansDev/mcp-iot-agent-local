#!/usr/bin/env python3
"""End-to-end check of the local stack: starts run.py, sends commands through the MCP server and
checks the simulated LEDs.   python simulator/selftest.py"""
import json
import os
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import send  # noqa: E402

VIEWER, MCP, SRC = 18765, 18000, 18766
send.URL = f"http://127.0.0.1:{MCP}/mcp"


def pixels():
    return json.load(urllib.request.urlopen(f"http://127.0.0.1:{VIEWER}/pixels", timeout=5))


def led(col, row):                      # inverse of the table's wiring: ten snaking columns, first one down
    return col * 20 + (row if col % 2 == 0 else 19 - row)


def wait_for(fn, what, timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        try:
            r = fn()
            if r:
                return r
        except Exception:
            pass
        time.sleep(0.2)
    raise SystemExit(f"FAIL: timed out waiting for {what}")


def check(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        raise SystemExit(1)


def main():
    env = dict(os.environ, TABLE_LOCK_FILE=f"/tmp/selftest-{os.getpid()}.lock")
    proc = subprocess.Popen([sys.executable, os.path.join(HERE, "run.py"), "--no-browser",
                             "--viewer-port", str(VIEWER), "--mcp-port", str(MCP), "--source-port", str(SRC)],
                            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        wait_for(lambda: pixels()["n"] == 200, "the simulated strip")
        wait_for(lambda: send.rpc("tools/list"), "the MCP server")
        tools = {t["name"] for t in send.rpc("tools/list")["result"]["tools"]}
        check({"set_color", "show_text", "draw", "animate"} <= tools, "MCP server lists the table tools")

        send.call_tool("set_brightness", brightness=200)
        send.call_tool("set_color", r=255, g=0, b=0)
        time.sleep(0.6)
        p = pixels()
        check(p["brightness"] == 200 and all(l == [200, 0, 0] for l in p["leds"]),
              "set_color + set_brightness: all 200 LEDs red at brightness 200")

        send.call_tool("draw", rows=send.heart_rows())
        time.sleep(0.6)
        p = pixels()
        lit = sum(1 for l in p["leds"] if sum(l) > 0)
        check(p["leds"][led(0, 7)][0] > 0 and sum(p["leds"][led(0, 5)]) == 0 and 0 < lit < 100,
              f"draw: heart shape appears in the right places ({lit} LEDs lit)")

        send.call_tool("show_text", text="HI", scroll=False)
        time.sleep(0.6)
        lit = sum(1 for l in pixels()["leds"] if sum(l) > 0)
        check(0 < lit < 100, f"show_text: static text lights some LEDs ({lit})")

        send.call_tool("set_effect", effect="Rainbow")
        time.sleep(0.5)
        f1 = pixels()["frame"]
        time.sleep(0.7)
        check(pixels()["frame"] > f1 + 5, "set_effect Rainbow: animates (frames keep advancing)")

        for e in ("Fire", "Plasma", "Aurora", "Rain", "Comet", "Fireworks", "Wave", "Twinkle", "Breathe", "Chase"):
            err, _ = send.call_tool("set_effect", effect=e)
            assert not err, e
        check(True, "every built-in effect is accepted")

        err, text = send.call_tool("set_effect", effect="disco")
        check(err and "Choose one of" in text, "unknown effect is rejected with a helpful message")
        err, text = send.call_tool("draw", rows=["x"] * 3)
        check(err, "malformed picture is rejected")
        check(proc.poll() is None, "controller and server still running after bad input")
        print("\nAll checks passed.")
    finally:
        proc.terminate()
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    main()
