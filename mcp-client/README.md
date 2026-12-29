# mcp-client

A command-line MCP client that connects to any MCP server (`.py` or `.js`) and
lets you query it through an LLM, which can call the server's tools. Supports
two providers:

- **Anthropic** (Claude) — default.
- **Ollama** — any locally served model that supports tool calling (e.g.
  `qwen2.5`).

## Setup

```bash
uv sync
cp .env.example .env
```

Edit `.env`:

- For Anthropic: set `ANTHROPIC_API_KEY`.
- For Ollama: set `LLM_PROVIDER=ollama` and `OLLAMA_MODEL` to a tag you have
  pulled locally (check with `ollama list`; it must support `tools`).

## Run

```bash
uv run client.py path/to/server.py   # python server
uv run client.py path/to/build/index.js   # node server
```

Example, using the `weather` MCP server from this repository:

```bash
uv run client.py ../weather/weather.py
```

## Note for WSL + Ollama on Windows

If the client runs inside WSL and Ollama runs on the Windows host, `localhost`
may not reach it (depends on WSL networking mode). If you get a connection
error, find the Windows host IP from WSL with:

```bash
ip route show | grep default
```

and set `OLLAMA_BASE_URL` in `.env` to `http://<that-ip>:11434/v1`.
