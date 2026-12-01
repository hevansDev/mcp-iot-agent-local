# Table simulator

Run the table side of this project on your own computer, with no Tetris table, no Raspberry Pi and
(by default) no Aiven account. The real controller, `bridge/table_lights.py`, runs unchanged. A fake
`rpi_ws281x` library draws the 10 x 20 LED matrix in your browser instead of driving a strip.

```
 AI agent / MCP client ──► MCP server ──► controller (table_lights.py) ──► simulated LEDs
                           server/server.py   bridge/table_lights.py        browser viewer
        (Aiven: Kafka sits between the server and the controller; locally a small HTTP hop replaces it)
```

## Quick start

Python 3.10+.

```
python3 -m venv .venv && source .venv/bin/activate
pip install -r simulator/requirements.txt
python simulator/run.py
```

A browser tab opens with the simulated table. In a second terminal:

```
python simulator/send.py demo                                  # tour: colours, text, drawing, every effect
python simulator/send.py set_color r=255 g=0 b=120
python simulator/send.py show_text text="HELLO" color=[0,255,200]
python simulator/send.py set_effect effect=fire
python simulator/send.py tools                                 # list every tool
```

That is exactly the path an agent takes: `send.py` makes real MCP calls to the server.

## The viewer

- **Rotate** the view with the buttons, or press `R` / `L`. It's remembered in your browser, or set it with
  `?rot=90` in the URL (0, 90, 180, 270). The teal line marks row 0, the edge where game pieces spawn.
  Landscape (90 or 270) is handy for screen recordings.
- **Status line** under the table: whether the controller is live, whether the MCP server is answering,
  and where commands come from (the local MCP server, or Aiven Kafka with `--kafka`). It checks every 2 seconds.
- **Show wiring order** draws the snake the LEDs are wired in.

## Connect your own MCP client

`run.py` also starts the MCP server at `http://127.0.0.1:8000/mcp`, protected by the bearer token
`local-dev-token` (set `MCP_AUTH_TOKEN` to change it). Point any MCP client that supports streamable
HTTP and custom headers at it, for example:

```
claude mcp add --transport http tetris-table http://127.0.0.1:8000/mcp --header "Authorization: Bearer local-dev-token"
```

or use the MCP Inspector with the same URL and header.

## Options

| Command | What it does |
| --- | --- |
| `python simulator/run.py` | Fully local: MCP server + controller + viewer |
| `python simulator/run.py --terminal` | Draw the table in the terminal (24-bit colour) instead of a browser |
| `python simulator/run.py --kafka --env-file .env` | Read from your real Aiven Kafka topic (see `.env.example` for the `KAFKA_*` file paths), so you can test your deployed server or agent without the table. Needs `pip install confluent-kafka` |
| `python simulator/run.py --no-server` | Only the controller and viewer; send commands yourself |
| `--viewer-port`, `--mcp-port`, `--source-port` | Change the ports (8765, 8000, 8766) |

Set `FLIP_X=1` or `FLIP_Y=1` (in the environment or an `--env-file`) to see how orientation settings
change what the table shows. The viewer's "show wiring order" box draws the LED snake.

## Host it (Aiven Runtime)

`Containerfile.simulator` packages the simulated table, the MCP server and the viewer as one app, with no Kafka.
Deploy it as an Aiven Runtime app with the Containerfile path `./Containerfile.simulator`, port `8000`, and a
secret `MCP_AUTH_TOKEN`. Then:

- the app's URL shows the live simulated table (read-only, no login);
- `<app URL>/mcp` is the MCP endpoint (bearer token required), so an Aiven Agent or any MCP client can drive it.

It refuses to start in this mode without a real `MCP_AUTH_TOKEN`. Locally, `run.py` listens on `127.0.0.1` only.

## How it works

- `simulator/rpi_ws281x.py` implements the small part of the library the controller uses
  (`PixelStrip`, `Color`). Brightness is applied the way the real driver does it. `run.py` puts this folder
  first on the import path, so no controller code changes.
- `table_lights.py` has a second command source, `TABLE_SOURCE=http`: it listens on
  `127.0.0.1:8766` for the same JSON messages that normally arrive through Kafka.
- `server/server.py` has a local mode, `LOCAL_PUBLISH_URL`: it posts its commands there instead of
  producing to Kafka. Neither mode changes how the deployed server or the Pi behave.
- Everything listens on `127.0.0.1` only.

## Check it works

```
python simulator/selftest.py
```

Starts the whole stack on spare ports, calls the tools through MCP and checks the simulated LEDs
(colours, drawing, text, effects, error handling).

## What the simulator does not cover

It shows the logical picture, so it can't catch real-world issues such as power limits, LED colour
order, signal timing or the exact way your table is oriented. It also doesn't run the Tetris game.
