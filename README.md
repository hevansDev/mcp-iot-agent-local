# Tetris table MCP

Control the lights of a LED Tetris table from an AI agent.

```
AI agent ──MCP──► server (Aiven Runtime app) ──► Aiven for Apache Kafka ──► Raspberry Pi ──► LED strip
                  server/server.py              topic: table-lights        bridge/table_lights.py
```

The server exposes tools (`set_color`, `set_brightness`, `set_effect`, `show_text`, `draw`, `animate`,
`get_state`). They publish JSON commands to Kafka, and a small controller on the Pi consumes them and
drives the 10 x 20 matrix. The Pi only makes outbound connections, so the home network needs no open ports.

- `server/`: the MCP server and its Containerfile (deploy as an Aiven Runtime app).
- `bridge/`: the controller for the Pi. See [bridge/README.md](bridge/README.md).
- `simulator/`: **run it all locally without the table.** See [simulator/README.md](simulator/README.md).

Try it without any hardware or cloud account:

```
python3 -m venv .venv && source .venv/bin/activate
pip install -r simulator/requirements.txt
python simulator/run.py            # opens the simulated table in your browser
python simulator/send.py demo      # in a second terminal
```
