# Universal Google Workspace MCP Server

Model Context Protocol (MCP) server that lets any MCP-compatible AI agent **send Gmail** and **append to Google Docs** over `stdio` or Streamable HTTP.

## Features

- Tools: `send_email`, `append_to_google_doc`
- Transports: `stdio` (IDE/desktop) and Streamable HTTP (`/mcp`) with Bearer `MCP_API_KEY`
- Google OAuth 2.0 (`gmail.send` + `documents`)
- Health check: `GET /health`
- Strong validation and agent-friendly JSON error payloads

## Prerequisites

1. Python 3.11+ and [uv](https://docs.astral.sh/uv/)
2. GCP project with **Gmail API** and **Google Docs API** enabled
3. OAuth client credentials downloaded as `credentials.json`

## Setup

```bash
cd MCP_Server
uv sync --extra dev --system-certs
cp .env.example .env
# Edit .env paths and (for HTTP) MCP_API_KEY
```

If `uv sync` fails with a TLS/certificate error, keep using `--system-certs` (common on some Windows setups).

Place `credentials.json` in the project root (or set `GOOGLE_CREDENTIALS_PATH`).

### First-time Google OAuth

Run once in a terminal (opens a browser consent screen):

```bash
uv run run_server.py --transport stdio
```

After consent, `token.json` is written to `GOOGLE_TOKEN_PATH`. For headless/HTTP deploy, copy that token file onto the host.

## Run

### stdio (Claude Desktop / Cursor)

```bash
uv run run_server.py --transport stdio
```

Example IDE config: [`configs/cursor_mcp.example.json`](configs/cursor_mcp.example.json)

### HTTP (custom / remote agents)

```bash
# Set MCP_API_KEY in .env first
uv run run_server.py --transport http --host 127.0.0.1 --port 8000
```

- MCP endpoint: `http://127.0.0.1:8000/mcp`
- Header: `Authorization: Bearer <MCP_API_KEY>`
- Health: `http://127.0.0.1:8000/health`

Expose via HTTPS (ngrok / Cloudflare Tunnel / reverse proxy) for cloud clients.

## Tools

### `send_email`

| Param | Required | Description |
|-------|----------|-------------|
| `to` | yes | Recipient email |
| `subject` | yes | Subject line |
| `body` | yes | Plain text or HTML |
| `cc` | no | Comma-separated CCs |
| `bcc` | no | Comma-separated BCCs |

### `append_to_google_doc`

| Param | Required | Description |
|-------|----------|-------------|
| `document_id` | yes | ID from the Doc URL |
| `text` | yes | Text to append |
| `add_newline` | no | Default `true` — prepend `\n` |

## Tests

```bash
uv run pytest
```

## Deploy (Vercel)

See [`deployment.md`](deployment.md). Quick path:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\prepare_railway_secrets.ps1
# Paste .railway/variables.env into Vercel → Settings → Environment Variables
# Deploy the GitHub repo (entrypoint: app.py)
```

MCP URL after deploy: `https://<project>.vercel.app/mcp` with `Authorization: Bearer <MCP_API_KEY>`.

## Project layout

See [`architecture.md`](architecture.md) for full design. Package code lives under `src/google_workspace_mcp/`.
