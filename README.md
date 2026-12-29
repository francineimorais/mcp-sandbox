# mcp-learning

Learning projects for the Model Context Protocol (MCP). Each folder is an
independent Python project with its own dependencies, managed with
[uv](https://docs.astral.sh/uv/).

- [`mcp-client/`](mcp-client/) — command-line MCP client that exposes a
  server's tools to an LLM (Anthropic or Ollama).
- [`weather/`](weather/) — example MCP server with the `get_alerts` and
  `get_forecast` tools, backed by the US National Weather Service API.

## Quick start

```bash
cd mcp-client
uv sync
cp .env.example .env   # then edit it, see mcp-client/README.md
uv run client.py ../weather/weather.py
```

## Contributing

Contributions are welcome: fork the repository and open a pull request.

## License

[MIT](LICENSE)
