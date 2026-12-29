# weather

An example MCP server that exposes US weather data from the
[National Weather Service API](https://www.weather.gov/documentation/services-web-api).
No API key is required. It communicates over `stdio`.

## Tools

| Tool | Arguments | Returns |
| --- | --- | --- |
| `get_alerts` | `state`: two-letter US state code (e.g. `CA`) | Active weather alerts for the state |
| `get_forecast` | `latitude`, `longitude` | The next 5 forecast periods for the location |

The NWS API only covers the United States and its territories.

## Setup

Requires Python 3.13+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
```

## Usage

An MCP server is started by an MCP client, so you normally don't run it on its
own.

### With the client in this repository

From the `mcp-client` folder, after following its
[setup instructions](../mcp-client/README.md):

```bash
uv run client.py ../weather/weather.py
```

### With other MCP clients

Clients configured through JSON, such as Claude Desktop, can use:

```json
{
  "mcpServers": {
    "weather": {
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/weather", "run", "weather.py"]
    }
  }
}
```
