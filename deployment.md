# Deploying Google Workspace MCP Server on Railway

This guide deploys the MCP server as a **long-running HTTP service** on [Railway](https://railway.app). Remote agents connect to Streamable HTTP at `/mcp` with a Bearer `MCP_API_KEY`.

> **Why not Vercel?** This app is a persistent Python process with MCP streaming sessions and a Google OAuth token file. Railway (containers) fits; Vercel serverless does not.

---

## 1. What you are deploying

| Item | Value |
|------|--------|
| Transport | `http` (Streamable HTTP) |
| MCP endpoint | `https://<your-domain>/mcp` |
| Health check | `GET /health` → `{"ok": true, ...}` |
| Auth (MCP) | `Authorization: Bearer <MCP_API_KEY>` |
| Auth (Google) | Pre-generated `token.json` + OAuth client JSON |
| Process entry | `scripts/docker_entrypoint.py` (secrets bootstrap → HTTP server) |

Local `stdio` mode is for Cursor/Claude Desktop only. **Railway always uses HTTP.**

---

## 2. Prerequisites

1. Railway account ([railway.app](https://railway.app))
2. This repo on GitHub (or deploy via Railway CLI)
3. GCP project with **Gmail API** + **Google Docs API** enabled
4. OAuth client JSON (`credentials.json` or `client_secret_*.json`)
5. **`token.json` already generated locally** (you already have this)

Railway cannot open a browser for Google consent. Upload the existing token.

---

## 3. Security rules

- **Never commit** `token.json`, `credentials.json`, `client_secret_*.json`, `.env`, or `.railway/`
- Inject secrets via Railway **Variables** (base64) and/or a **Volume** at `/secrets`
- Use a long random `MCP_API_KEY`
- Keep **replicas = 1** (one Google identity / token per process)

---

## 4. Repo deploy artifacts

| File | Purpose |
|------|---------|
| [`Dockerfile`](Dockerfile) | Production image; runs entrypoint |
| [`scripts/docker_entrypoint.py`](scripts/docker_entrypoint.py) | Writes secrets from `GOOGLE_*_B64` or validates mounts, then starts HTTP |
| [`scripts/prepare_railway_secrets.ps1`](scripts/prepare_railway_secrets.ps1) | Encodes local secrets → `.railway/variables.env` |
| [`railway.toml`](railway.toml) | Docker builder + `/health` |
| [`.dockerignore`](`.dockerignore`) | Excludes secrets/venv from the image |
| [`configs/railway.variables.example`](configs/railway.variables.example) | Variable template |

Default in-container paths:

- `/secrets/credentials.json`
- `/secrets/token.json`

---

## 5. Prepare secrets (local, one-time)

From the project root on Windows:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\prepare_railway_secrets.ps1
```

This reads your local `client_secret_*.json` (or `credentials.json`) + `token.json` and writes:

```text
.railway/variables.env   # gitignored — paste into Railway Variables
```

It also generates a random `MCP_API_KEY`.

---

## 6. Environment variables

| Variable | Required | Notes |
|----------|----------|-------|
| `MCP_TRANSPORT` | yes | `http` |
| `MCP_HOST` | yes | `0.0.0.0` |
| `MCP_API_KEY` | yes | Bearer token for `/mcp` |
| `GOOGLE_CREDENTIALS_PATH` | yes | `/secrets/credentials.json` |
| `GOOGLE_TOKEN_PATH` | yes | `/secrets/token.json` |
| `GOOGLE_CREDENTIALS_B64` | Option B | Base64 OAuth client JSON |
| `GOOGLE_TOKEN_B64` | Option B | Base64 `token.json` |
| `LOG_LEVEL` | no | `INFO` |
| `PORT` | auto | Injected by Railway |

### Option B — Base64 variables (fastest first deploy)

1. Run `prepare_railway_secrets.ps1`
2. Paste `.railway/variables.env` into Railway → Variables
3. Deploy — entrypoint decodes B64 into `/secrets` (or `/tmp/google-secrets` if the mount is not writable)

### Option A — Volume at `/secrets` (better for token refresh persistence)

1. Attach a Railway Volume mounted at `/secrets`
2. Still set `MCP_*` and path vars
3. Either upload files into the volume **or** also set `GOOGLE_*_B64` once so the first boot writes them onto the volume

---

## 7. Deploy steps (GitHub → Railway)

1. Commit and push this repo (**secrets stay gitignored**).
2. Railway → **New Project** → **Deploy from GitHub repo**.
3. Select the repo. `railway.toml` selects the `Dockerfile`.
4. Open **Variables** → paste from `.railway/variables.env`.
5. (Optional) Add Volume mount `/secrets`.
6. **Settings → Networking → Generate Domain**.
7. Deploy and wait until healthy.

### CLI

```bash
railway login
railway link   # or railway init
railway up
railway variables set MCP_API_KEY=... # or import RAW file
railway domain
```

---

## 8. Verify

```bash
curl -sS https://<your-domain>/health
# {"ok": true, "service": "google-workspace-mcp"}

curl -sS -o /dev/null -w "%{http_code}\n" https://<your-domain>/mcp
# expect 401 without Authorization
```

MCP client:

- URL: `https://<your-domain>/mcp`
- Header: `Authorization: Bearer <MCP_API_KEY>`
- `tools/list` → `send_email`, `append_to_google_doc`

```python
import asyncio
from fastmcp import Client

async def main():
    async with Client("https://<your-domain>/mcp", auth="<MCP_API_KEY>") as client:
        print(await client.list_tools())

asyncio.run(main())
```

---

## 9. Connect clients

**Remote / cloud agents** → Railway HTTPS `/mcp` + Bearer key.

**Local Cursor / Claude** → keep `stdio` (see `configs/cursor_mcp.example.json`). Do not point desktop apps at Railway unless you intentionally want remote HTTP.

---

## 10. Operations

| Topic | Guidance |
|-------|----------|
| Logs | Railway → service → Logs (stderr) |
| Token refresh | Server refreshes access tokens; with a writable `/secrets` volume, updated `token.json` can persist |
| Revoked Google access | Re-run `scripts/generate_token.py` locally, re-run `prepare_railway_secrets.ps1`, update vars / volume, restart |
| Scaling | **Replicas = 1** |
| Sleep / cold start | Hobby plans may sleep; first request can be slow |

---

## 11. Troubleshooting

| Symptom | Fix |
|---------|-----|
| `MCP_API_KEY is required` | Set variable, redeploy |
| `Google credentials missing` | Set `GOOGLE_CREDENTIALS_B64` or mount file |
| `Google token missing` | Set `GOOGLE_TOKEN_B64` or mount `token.json` |
| Interactive OAuth / TTY errors | HTTP mode never opens a browser — upload a valid token |
| `/mcp` 401 | Wrong Bearer token |
| Gmail/Docs 403/401 | Wrong account, scopes, or revoked token — regenerate token |

---

## 12. Checklist

- [x] `token.json` generated locally
- [ ] `prepare_railway_secrets.ps1` run → `.railway/variables.env` created
- [ ] Repo pushed without secrets
- [ ] Railway service from `Dockerfile`
- [ ] Variables pasted (`MCP_API_KEY`, `GOOGLE_*_B64`, paths)
- [ ] Public domain generated
- [ ] `GET /health` OK
- [ ] MCP `tools/list` with Bearer works
- [ ] Replicas = 1

---

## 13. Related docs

- [`architecture.md`](architecture.md)
- [`README.md`](README.md)
- [`problemStatement.md`](problemStatement.md)
