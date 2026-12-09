# Deploying Google Workspace MCP Server on Vercel

This project deploys as a **Vercel Python Function** exposing FastMCP Streamable HTTP at `/mcp` (stateless).

> Railway/Docker remains supported via `Dockerfile`, but this guide focuses on **Vercel**.

---

## 1. What you get

| Item | Value |
|------|--------|
| Entrypoint | [`app.py`](app.py) → top-level ASGI `app` |
| MCP URL | `https://<project>.vercel.app/mcp` |
| Health | `https://<project>.vercel.app/health` |
| Auth | `Authorization: Bearer <MCP_API_KEY>` |
| Mode | `stateless_http=True` (required for serverless) |
| Secrets | `GOOGLE_*_B64` decoded into `/tmp/google-secrets/` at runtime |

---

## 2. Limits to know (Vercel)

- **Serverless**: cold starts; no sticky MCP sessions (stateless mode handles this)
- **Timeout**: `vercel.json` sets `maxDuration` to **60s** (plan limits still apply)
- **Ephemeral disk**: `token.json` is re-materialized from `GOOGLE_TOKEN_B64` each cold start
- Prefer **Hobby/Pro** with enough function duration for Gmail/Docs API calls

---

## 3. Prerequisites

1. Vercel account linked to GitHub
2. Repo pushed (e.g. `nshanthi24/mcp-server-1`)
3. Local `token.json` already generated
4. OAuth client JSON (`client_secret_*.json` / `credentials.json`)

---

## 4. Prepare env vars (local)

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\prepare_railway_secrets.ps1
```

This writes **`.railway/variables.env`** (gitignored) including:

- `MCP_API_KEY`
- `GOOGLE_CREDENTIALS_B64`
- `GOOGLE_TOKEN_B64`
- paths under `/tmp/google-secrets/`

---

## 5. Deploy on Vercel

1. [vercel.com](https://vercel.com) → **Add New… → Project** → import this GitHub repo  
2. Framework preset: **Other** / Python (auto-detect `app.py` + `requirements.txt`)  
3. **Settings → Environment Variables** → add every key from `.railway/variables.env`  
   (Production + Preview if you want preview deploys to work)  
4. Deploy  
5. Open `https://<project>.vercel.app/health`

### Required variables

| Name | Required |
|------|----------|
| `MCP_API_KEY` | yes |
| `GOOGLE_CREDENTIALS_B64` | yes |
| `GOOGLE_TOKEN_B64` | yes |
| `GOOGLE_CREDENTIALS_PATH` | recommended: `/tmp/google-secrets/credentials.json` |
| `GOOGLE_TOKEN_PATH` | recommended: `/tmp/google-secrets/token.json` |
| `MCP_TRANSPORT` | `http` |
| `LOG_LEVEL` | optional |

---

## 6. Verify

```bash
curl -sS https://<project>.vercel.app/health

curl -sS -o /dev/null -w "%{http_code}\n" https://<project>.vercel.app/mcp
# expect 401 without Authorization
```

MCP client:

- Transport: **Streamable HTTP**
- URL: `https://<project>.vercel.app/mcp`
- Header: `Authorization: Bearer <MCP_API_KEY>`

```python
import asyncio
from fastmcp import Client

async def main():
    async with Client(
        "https://<project>.vercel.app/mcp",
        auth="<MCP_API_KEY>",
    ) as client:
        print(await client.list_tools())

asyncio.run(main())
```

---

## 7. Repo files for Vercel

| File | Role |
|------|------|
| [`app.py`](app.py) | FastAPI `app` entry (required by Vercel Python/FastAPI runtime) |
| [`requirements.txt`](requirements.txt) | Vercel Python installer |
| [`vercel.json`](vercel.json) | `maxDuration` / memory |
| [`pyproject.toml`](pyproject.toml) | `[tool.vercel] entrypoint = "app:app"` |
| [`src/google_workspace_mcp/asgi.py`](src/google_workspace_mcp/asgi.py) | Stateless FastMCP HTTP factory |
| [`src/google_workspace_mcp/bootstrap.py`](src/google_workspace_mcp/bootstrap.py) | B64 → `/tmp` secrets |

---

## 8. Local smoke test (optional)

```bash
# Set env from .railway/variables.env first, then:
uv run uvicorn app:app --host 127.0.0.1 --port 8000
curl http://127.0.0.1:8000/health
```

---

## 9. Troubleshooting

| Error | Fix |
|-------|-----|
| `PYTHON_ENTRYPOINT_NOT_FOUND` / FastAPI not detected | Root `app.py` must export `app = FastAPI(...)` (fixed). Redeploy latest `main`. |
| Build fails on old `server.py` | CLI entry is now `run_server.py` so Vercel does not confuse it with the API entrypoint. |
| `MCP_API_KEY is required` | Add env var in Vercel → Production **and Preview**, redeploy |
| `Google credentials/token missing` | Paste **`GOOGLE_*_B64` from `.railway/variables.env`** (base64), not only the raw JSON (raw JSON also works now as fallback) |
| Function timeout | Raise plan limits / keep tool calls small; `maxDuration` is 60 in `vercel.json` |
| MCP client session errors | Use Streamable HTTP + Bearer; server is **stateless** |
| 401 on `/mcp` | Wrong `MCP_API_KEY` |
| `/health` returns 503 with hint | Env vars missing/wrong on that Vercel environment — fix vars, redeploy |

---

## 10. Checklist

- [ ] `prepare_railway_secrets.ps1` run
- [ ] Vercel env vars pasted (incl. both B64 secrets + `MCP_API_KEY`)
- [ ] Deploy succeeded
- [ ] `/health` returns ok
- [ ] MCP client `tools/list` works with Bearer token

---

## 11. Related

- Local stdio: [`README.md`](README.md)
- Design: [`architecture.md`](architecture.md)
- Optional Docker/Railway: `Dockerfile` + `railway.toml` still in repo
