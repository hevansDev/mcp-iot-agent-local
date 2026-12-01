# Tetris table MCP

Control the lights of a 10 x 20 LED Tetris table from an AI agent.

```
AI agent ──MCP──► server (Aiven Runtime app) ──► Aiven for Apache Kafka ──► Raspberry Pi ──► LED strip
                  server/server.py              topic: table-lights        bridge/table_lights.py
```

The server exposes MCP tools. They publish JSON commands to Kafka, and a small controller on the Pi consumes
them and drives the LEDs. The Pi only makes outbound connections, so the home network needs no open ports.

| Folder | What it is |
| --- | --- |
| `server/` | The MCP server and `Containerfile`. Deployed as an Aiven Runtime app. |
| `bridge/` | The controller for the Raspberry Pi. See [bridge/README.md](bridge/README.md). |
| `simulator/` | A simulated table, so everything works without hardware. See [simulator/README.md](simulator/README.md). |
| `Containerfile.simulator` | Hosts the simulator (server and simulated table in one app, no Kafka) on Aiven Runtime. |

## Live demo (deployed on Aiven)

| What | Link |
| --- | --- |
| Simulated table (read-only viewer) | https://newly-handy-reptile.eur-1.aiven.app/ |
| MCP endpoint (needs `Authorization: Bearer <token>`) | https://newly-handy-reptile.eur-1.aiven.app/mcp |
| Aiven Agent using the MCP server (`tetris-table-agent`, needs access to the `dev-sandbox` project) | https://console.aiven.io/account/a2a42f288f66/project/dev-sandbox/agents |
| The social post | https://hachyderm.io/@HughEvansDev/117489692394491182 |

This is the hosted simulator from [path 2](#2-host-the-simulator-on-aiven-runtime), running as an Aiven Runtime
app. Ask the repository owner for the token, or deploy your own copy.

## Tools

| Tool | What it does |
| --- | --- |
| `set_color` | Fill the table with one RGB colour. |
| `set_brightness` | Set overall brightness (capped by `MAX_BRIGHTNESS` on the controller). |
| `set_effect` | Run a built-in effect: Solid, Rainbow, Twinkle, Breathe, Chase, Fire, Plasma, Aurora, Rain, Comet, Fireworks, Wave. |
| `show_text` | Scroll or show text (3x5 font), with colour, background, speed and direction. |
| `draw` | Show a picture: 20 rows x 10 characters, each character a colour. |
| `animate` | Play up to 40 frames of such pictures at a chosen fps. |
| `get_state` | Report the last command sent. |

## Choose a path

1. **Try it locally**, no accounts or hardware.
2. **Host the simulator on Aiven**, so an AI agent (or a viewer) can reach a table over the internet.
3. **The real table**: Kafka, the Runtime app and the Pi.

---

## 1. Try it locally

Needs Python 3.10 or newer.

```
python3 -m venv .venv && source .venv/bin/activate
pip install -r simulator/requirements.txt
python simulator/run.py            # prints the viewer URL and opens it in your browser
python simulator/send.py demo      # in a second terminal
```

- The viewer is at http://127.0.0.1:8765. It has rotate buttons (also `R`/`L`) and shows whether the controller
  and MCP server are up.
- The MCP endpoint is `http://127.0.0.1:8000/mcp` with `Authorization: Bearer local-dev-token`. Everything
  listens on `127.0.0.1` only.
- Other commands: `python simulator/send.py tools`, `python simulator/send.py set_effect effect=Fire`.
- Option: run the simulated table against real Kafka with `python simulator/run.py --kafka --env-file .env`.

More in [simulator/README.md](simulator/README.md).

## 2. Host the simulator on Aiven Runtime

You get a public URL showing the simulated table and an MCP endpoint, with no Kafka and no Pi.

1. Fork or clone this repository and push it to GitHub. A public repository needs no GitHub integration in
   Aiven. A private one needs your GitHub account connected to your Aiven organization.
2. Create an Aiven Runtime application:
   - Repository: your repository, branch `main`
   - Containerfile path: `./Containerfile.simulator`
   - Build path: `.`
   - Port: `8000`
   - Environment variable (secret): `MCP_AUTH_TOKEN`, a long random string:
     `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`
3. Wait for the build to finish. Then:
   - `https://<app-host>/` shows the live simulated table. It is read-only and needs no login.
   - `https://<app-host>/mcp` is the MCP endpoint. It needs `Authorization: Bearer <MCP_AUTH_TOKEN>`.

The app refuses to start without a real `MCP_AUTH_TOKEN`. Use a different token from the one for a real table.

## 3. The real table

### 3.1 Kafka

1. Create an Aiven for Apache Kafka service (the free plan is enough).
2. Create the topic `table-lights`. One partition is fine. Short retention is fine too, because the controller
   skips commands older than its start.
3. From the service's overview page, download `ca.pem`, `service.cert` and `service.key` (used by the Pi), and
   note the bootstrap server address (`host:port`).

### 3.2 The MCP server (Aiven Runtime app)

Create a Runtime application from this repository using `./Containerfile` (port `8000`), with these
environment variables:

| Variable | Value |
| --- | --- |
| `MCP_AUTH_TOKEN` (secret) | A long random string. The agent presents it as a bearer token. |
| `KAFKA_BOOTSTRAP_SERVERS` | `host:port` of the Kafka service |
| `KAFKA_TOPIC` | `table-lights` |
| `KAFKA_CA_CERT` (secret) | Contents of `ca.pem` (the PEM text, not a path) |
| `KAFKA_ACCESS_CERT` (secret) | Contents of `service.cert` |
| `KAFKA_ACCESS_KEY` (secret) | Contents of `service.key` |

The MCP endpoint is `https://<app-host>/mcp`. Check it: without a token it should answer `401`.
See [.env.example](.env.example) for all variables.

### 3.3 The Raspberry Pi

Follow [bridge/README.md](bridge/README.md). In short: copy `table_lights.py` and the certificates to
`/opt/table-lights`, create the venv and `.env`, and install the `table-lights.service` systemd unit.
**The game and the controller share the LEDs, so run one or the other.**

### 3.4 Connect an AI agent

Any MCP client that supports streamable HTTP works. For an Aiven Managed Agent: open the agent in the Aiven
Console, go to **Integrations**, add a **custom MCP**, then set the URL to `https://<app-host>/mcp` and the
header `Authorization: Bearer <MCP_AUTH_TOKEN>`.

The agent keeps a copy of the server's tool list. If you change the server's tools, remove and re-add the
integration.

Then try: "Fill the table with a slow blue breathing effect", "Scroll *HELLO* in white", or "Draw a heart".

## Troubleshooting

| Symptom | Likely cause |
| --- | --- |
| Agent: "tools not resolvable from the registry" | The Runtime app (or Kafka) is powered off, or the URL or token is wrong. Check the service is `RUNNING`. |
| `/mcp` returns `307`/`302` to a status page | The Runtime app is powered off. |
| `401` from `/mcp` | Missing or wrong bearer token. Without a token this is expected. |
| Commands are accepted but the table doesn't change | The controller on the Pi isn't running, or the game holds the LEDs (`sudo systemctl status table-lights`). |
| Text or pictures are mirrored or upside down | Set `FLIP_X=1` or `FLIP_Y=1` in the Pi's `.env`, or set `TETRIS_ORIENT_FILE`. |
| "Daily free tier limit reached" in the agent | The Aiven Agents free tier allows 25 runs a day for the project, and every chat message counts. It resets at 00:00 UTC. |

## Security notes

- Treat `MCP_AUTH_TOKEN` like a password. Anyone with it can drive the table. Rotate it by changing the app's
  environment variable and updating the agent integration.
- Brightness is capped by `MAX_BRIGHTNESS` on the Pi (default 200 of 255), so an agent can't draw the full
  current of every LED at once.
- The Pi only connects outwards, to Kafka, with client certificates.
