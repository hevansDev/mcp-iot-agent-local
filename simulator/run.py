#!/usr/bin/env python3
"""Run the table side of the project on your own computer, with no table.

    python simulator/run.py              # fully local: MCP server + controller + browser viewer
    python simulator/run.py --kafka      # your real Aiven Kafka topic, but a simulated table
    python simulator/run.py --terminal   # draw the table in the terminal instead of a browser

Local mode needs no Aiven account: the MCP server hands commands straight to the controller.
"""
import argparse
import os
import subprocess
import sys
import tempfile
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def load_env_file(path):
    """Tiny KEY=VALUE reader (comments and quotes handled) so --env-file works without dotenv."""
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.split(" #", 1)[0].strip().strip('"').strip("'")
        os.environ.setdefault(k.strip(), v)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--kafka", action="store_true", help="read commands from Kafka (set the KAFKA_* variables from .env.example, or use --env-file)")
    ap.add_argument("--env-file", help="load KEY=VALUE settings from this file (e.g. FLIP_Y=1, KAFKA_* for --kafka)")
    ap.add_argument("--no-server", action="store_true", help="don't start the local MCP server")
    ap.add_argument("--terminal", action="store_true", help="draw the table in the terminal")
    ap.add_argument("--no-browser", action="store_true", help="don't open the viewer in a browser")
    ap.add_argument("--viewer-port", type=int, default=8765)
    ap.add_argument("--mcp-port", type=int, default=8000)
    ap.add_argument("--source-port", type=int, default=8766)
    args = ap.parse_args()

    if args.env_file:
        load_env_file(args.env_file)
    os.environ.setdefault("TABLE_LOCK_FILE", os.path.join(tempfile.gettempdir(), "table-simulator.lock"))
    os.environ["SIM_VIEWER_PORT"] = str(args.viewer_port)
    os.environ.setdefault("MAX_BRIGHTNESS", "255")
    if args.terminal:
        os.environ["SIM_TERMINAL"] = "1"
    os.environ["SIM_SOURCE"] = "kafka" if args.kafka else "local"
    if not args.kafka:
        os.environ["TABLE_SOURCE"] = "http"
        os.environ["TABLE_SOURCE_PORT"] = str(args.source_port)

    server = None
    token = os.environ.get("MCP_AUTH_TOKEN", "local-dev-token")
    if not args.kafka and not args.no_server:
        env = dict(os.environ, PORT=str(args.mcp_port), MCP_AUTH_TOKEN=token,
                   LOCAL_PUBLISH_URL=f"http://127.0.0.1:{args.source_port}/command")
        os.environ["SIM_MCP_PORT"] = str(args.mcp_port)
        server = subprocess.Popen([sys.executable, str(ROOT / "server" / "server.py")], env=env)

    viewer = f"http://127.0.0.1:{args.viewer_port}"
    if not args.terminal:
        print(f"\n  Simulated table : {viewer}")
    if server:
        print(f"  MCP server      : http://127.0.0.1:{args.mcp_port}/mcp   (Authorization: Bearer {token})")
        print(f"  Try it          : python simulator/send.py demo\n")
    if not args.terminal and not args.no_browser:
        try:
            webbrowser.open(viewer)
        except Exception:
            pass

    # Our fake rpi_ws281x must win over any real one, and the controller lives in bridge/.
    sys.path.insert(0, str(HERE))
    sys.path.insert(1, str(ROOT / "bridge"))
    import table_lights
    try:
        table_lights.main()
    finally:
        if server:
            server.terminate()


if __name__ == "__main__":
    main()
