"""Stand-in for the rpi_ws281x library, so table_lights.py runs on any computer.

Same API surface table_lights.py (and tetris_led.py) use: PixelStrip, Color. Instead of driving a
strip, show() publishes the pixels to a browser viewer (http://127.0.0.1:8765) and, with
SIM_TERMINAL=1, to the terminal. Colours are scaled by the strip brightness exactly as the real
driver does, so what you see matches how bright the real LEDs would be.

simulator/run.py puts this folder first on sys.path, so `from rpi_ws281x import ...` finds this file.
"""
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

COLS, ROWS = 10, 20
_HERE = os.path.dirname(os.path.abspath(__file__))
_lock = threading.Lock()
_snapshot = {"frame": 0, "brightness": 0, "n": 0, "leds": []}
_viewer_started = False
_last_term = 0.0


def Color(red, green, blue, white=0):
    return (white << 24) | (red << 16) | (green << 8) | blue


def _unpack(c):
    return (c >> 16) & 255, (c >> 8) & 255, c & 255


def _led_to_cell(i):
    """LED index -> (col, row) on the physical table: ten 20-LED columns, snaking, first one down."""
    col, k = divmod(i, ROWS)
    return col, (k if col % 2 == 0 else ROWS - 1 - k)


def _mcp_alive(port):
    """True if something answers HTTP on the MCP port. A 401 counts: the server is up, we just have no token."""
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{port}/mcp", timeout=0.6)
        return True
    except urllib.error.HTTPError:
        return True
    except Exception:
        return False


def _status():
    port = os.environ.get("SIM_MCP_PORT")
    with _lock:
        n = _snapshot["n"]
    return {"controller": True, "leds": n,
            "source": os.environ.get("SIM_SOURCE", "unknown"),
            "mcp": _mcp_alive(int(port)) if port else None,
            "mcp_port": int(port) if port else None}


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlparse(self.path).path          # ignore ?rot=90 and friends
        if path.startswith("/status"):
            body = json.dumps(_status()).encode()
            ctype = "application/json"
        elif path.startswith("/pixels"):
            with _lock:
                body = json.dumps(_snapshot).encode()
            ctype = "application/json"
        elif path in ("/", "/index.html"):
            with open(os.path.join(_HERE, "viewer.html"), "rb") as f:
                body = f.read()
            ctype = "text/html; charset=utf-8"
        else:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def _start_viewer():
    global _viewer_started
    if _viewer_started:
        return
    _viewer_started = True
    port = int(os.environ.get("SIM_VIEWER_PORT", "8765"))
    try:
        httpd = ThreadingHTTPServer(("127.0.0.1", port), _Handler)   # localhost only
    except OSError as e:
        print(f"[simulator] viewer not started on port {port}: {e}", file=sys.stderr)
        return
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    print(f"[simulator] viewer: http://127.0.0.1:{port}")


def _draw_terminal(leds):
    global _last_term
    now = time.monotonic()
    if now - _last_term < 0.07:        # ~14 fps is plenty for a terminal
        return
    _last_term = now
    grid = [[(0, 0, 0)] * COLS for _ in range(ROWS)]
    for i, rgb in enumerate(leds[:COLS * ROWS]):
        c, r = _led_to_cell(i)
        grid[r][c] = rgb
    out = ["\x1b[H"]
    for r in range(ROWS):
        out.append("".join(f"\x1b[48;2;{R};{G};{B}m  " for R, G, B in grid[r]) + "\x1b[0m\n")
    sys.stdout.write("".join(out))
    sys.stdout.flush()


class PixelStrip:
    def __init__(self, num, pin, freq_hz=800000, dma=10, invert=False, brightness=255,
                 channel=0, strip_type=None, gamma=None):
        self._n = num
        self._pix = [0] * num
        self._bri = max(0, min(255, int(brightness)))
        self.pin = pin

    def begin(self):
        _start_viewer()
        if os.environ.get("SIM_TERMINAL"):
            sys.stdout.write("\x1b[2J")
        self.show()

    def numPixels(self):
        return self._n

    def setBrightness(self, brightness):
        self._bri = max(0, min(255, int(brightness)))

    def getBrightness(self):
        return self._bri

    def setPixelColor(self, n, color):
        self._pix[n] = color

    def setPixelColorRGB(self, n, red, green, blue, white=0):
        self._pix[n] = Color(red, green, blue, white)

    def getPixelColor(self, n):
        return self._pix[n]

    def show(self):
        k = self._bri + 1       # the real driver scales each channel by (brightness+1)/256
        leds = [[(v * k) >> 8 for v in _unpack(c)] for c in self._pix]
        with _lock:
            _snapshot.update(frame=_snapshot["frame"] + 1, brightness=self._bri, n=self._n, leds=leds)
        if os.environ.get("SIM_TERMINAL"):
            _draw_terminal(leds)
