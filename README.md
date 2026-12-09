# Zyte MCP Server

An MCP server for extracting structured data and HTML from web pages using [Zyte API](https://www.zyte.com/zyte-api/).

## Features

- Product data extraction (e-commerce sites)
- Article content extraction (news, blogs)
- Article list extraction
- Job posting extraction
- Generic page content extraction
- Static/dynamic HTML retrieval

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `ZYTE_API_KEY` | Yes | Zyte API key. Get it from [Zyte Dashboard](https://app.zyte.com/) |
| `ZYTE_TIMEOUT` | No | Request timeout in seconds (default: 60, max: 300) |
| `MCP_TRANSPORT` | No | `stdio` (default) or `http` |
| `MCP_HOST` | No | Bind address for HTTP transport (default: `127.0.0.1`; `0.0.0.0` in the Docker image) |
| `MCP_PORT` | No | Port for HTTP transport (default: `8000`) |

## Requirements

- Python 3.11 or later

## Setup

### Using uvx (Recommended)

No dependency installation required. Run directly with the `uvx` command.

### Local Development

```bash
pip install -r requirements.txt
# or
pip install -e .
```

## Usage with Claude Code / Claude Desktop

### Claude Code

Add the following to `~/.claude/settings.json`:

```json
{
  "mcpServers": {
    "zyte": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/jacopen/zyte-mcp",
        "zyte-mcp-server"
      ],
      "env": {
        "ZYTE_API_KEY": "YOUR_API_KEY"
      }
    }
  }
}
```

### Claude Desktop

Add the following to `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS) or `%APPDATA%\Claude\claude_desktop_config.json` (Windows):

```json
{
  "mcpServers": {
    "zyte": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/jacopen/zyte-mcp",
        "zyte-mcp-server"
      ],
      "env": {
        "ZYTE_API_KEY": "YOUR_API_KEY"
      }
    }
  }
}
```

### Using Local Path

```json
{
  "mcpServers": {
    "zyte": {
      "command": "uvx",
      "args": [
        "--from",
        "/path/to/zyte-mcp",
        "zyte-mcp-server"
      ],
      "env": {
        "ZYTE_API_KEY": "YOUR_API_KEY"
      }
    }
  }
}
```

### Using Docker

Build the image:

```bash
docker build -t zyte-mcp .
```

**stdio (default)** — for Claude Code / Claude Desktop:

```json
{
  "mcpServers": {
    "zyte": {
      "command": "docker",
      "args": ["run", "-i", "--rm", "-e", "ZYTE_API_KEY", "zyte-mcp"],
      "env": {
        "ZYTE_API_KEY": "YOUR_API_KEY"
      }
    }
  }
}
```

`-e ZYTE_API_KEY` (without a value) passes the variable through from the client's environment, so the key does not appear in the command line.

**HTTP (Streamable HTTP)** — to run as a long-lived server:

```bash
docker run -d --rm \
  -e ZYTE_API_KEY=YOUR_API_KEY \
  -e MCP_TRANSPORT=http \
  -p 127.0.0.1:8000:8000 \
  zyte-mcp
```

The MCP endpoint is `http://127.0.0.1:8000/mcp`.

> **Warning:** The HTTP endpoint has no authentication, and anyone who can reach it can spend your Zyte API credits. Publish the port on `127.0.0.1` only, or put it behind an authenticating reverse proxy.

## Available Tools

| Tool | Description |
|------|-------------|
| `extract_product` | Extract structured product data (name, price, SKU, availability, etc.) from product pages |
| `extract_article` | Extract structured article data (headline, body, author, date, etc.) from news/blog pages |
| `extract_article_list` | Extract article lists from index pages (news index, blog listings, etc.) |
| `extract_job_posting` | Extract structured job posting data (title, description, salary, location, etc.) |
| `extract_page_content` | Extract clean text content from any page (removes ads and navigation) |
| `extract_html` | Retrieve static HTML (fast and low-cost) |
| `extract_html_with_browser` | Retrieve HTML after JavaScript execution (for dynamic sites) |

## Extraction Options

AI extraction tools (`extract_product`, `extract_article`, `extract_article_list`, `extract_job_posting`, `extract_page_content`) support the `extract_from` parameter to specify the extraction source:

| Option | Description |
|--------|-------------|
| `httpResponseBody` | Uses raw HTTP response. Fast and low-cost |
| `browserHtmlOnly` | Uses browser rendering. For JavaScript-heavy pages |
| `browserHtml` | Uses browser rendering with visual features (default) |

## Security

- Dependency minimum versions exclude releases with known vulnerabilities (fastmcp, mcp, requests). Dependabot and a weekly `pip-audit` workflow keep them under watch.
- URLs are validated before being sent to Zyte API: only `http`/`https`, max 2048 characters, no whitespace/control characters, and no embedded credentials (`user:pass@host`).
- Logs record only `scheme://host/path`; query strings and fragments, which often carry tokens, are not logged.
- The API key is never written to logs or error messages. Do not commit `.env`.
- `ZYTE_TIMEOUT` is capped at 300 seconds.
- The Docker image runs as a non-root user (UID 10001) and contains no build tools or secrets.
- The HTTP transport has no authentication. Do not expose it to untrusted networks.

## Links

- [Zyte](https://www.zyte.com/) - Zyte official website
- [Zyte API Documentation](https://docs.zyte.com/zyte-api/get-started.html) - API documentation
- [Zyte Dashboard](https://app.zyte.com/) - Get and manage API keys
- [MCP (Model Context Protocol)](https://modelcontextprotocol.io/) - MCP specification

## License

MIT
