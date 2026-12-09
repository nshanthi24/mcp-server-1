# Architecture: Universal Google Workspace MCP Server

## 1. Purpose & Scope

This document defines the architecture for an MCP server that bridges any MCP-compatible AI client to Google Workspace. The server exposes two tools—`send_email` (Gmail) and `append_to_google_doc` (Google Docs)—over dual transports (`stdio` and Streamable HTTP / SSE), with OAuth 2.0 for Google APIs and Bearer-token protection for remote HTTP access.

**In scope**

- MCP-compliant tool discovery and invocation
- Dual transport (local `stdio`, remote Streamable HTTP with SSE fallback)
- Google OAuth 2.0 (minimal scopes) and HTTP endpoint auth
- Strongly typed tool schemas, validation, and structured errors
- Integration with IDE clients, custom agent SDKs, and remote/cloud agents

**Out of scope (v1)**

- Full Gmail/Docs feature parity (read inbox, edit mid-document, Drive file management)
- Multi-tenant user switching at runtime (one Google identity per server process/token)
- Stretch goals (`create_google_doc`, `search_google_docs`, elicitation, Docker)—designed for but not required in v1

---

## 2. Design Principles

| Principle | Implication |
|-----------|-------------|
| Spec-first | Follow the official MCP protocol; prefer official SDKs (`mcp` / FastMCP or `@modelcontextprotocol/sdk`) |
| Model-agnostic | Tools use JSON Schema only; no vendor-specific prompt formats |
| Transport-agnostic core | Business logic (Gmail/Docs) is isolated from transport adapters |
| Least privilege | Google scopes limited to `gmail.send` and `documents` |
| Fail safely | Never crash the process on API errors; return actionable MCP tool results |
| Secrets outside code | Credentials, tokens, and API keys via env / `.env` paths only |

---

## 3. High-Level System Context

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         MCP Clients (any LLM stack)                      │
│  Claude Desktop │ Cursor │ Antigravity │ LangGraph │ CrewAI │ ChatGPT   │
│  OpenAI Agents  │ AutoGen │ custom mcp.ClientSession / HTTP agents      │
└─────────────┬───────────────────────────────┬───────────────────────────┘
              │ stdio (subprocess)            │ Streamable HTTP / SSE
              │ JSON-RPC over pipes           │ JSON-RPC over HTTPS + Bearer
              ▼                               ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    Universal Google Workspace MCP Server                 │
│  ┌─────────────┐  ┌──────────────────┐  ┌────────────────────────────┐ │
│  │ Transport   │→ │ MCP Protocol     │→ │ Tool Handlers              │ │
│  │ Adapter     │  │ (list/call/…)    │  │ send_email                 │ │
│  │ stdio│HTTP  │  │ Schema registry  │  │ append_to_google_doc       │ │
│  └─────────────┘  └──────────────────┘  └─────────────┬──────────────┘ │
│                                                         │               │
│                       ┌─────────────────────────────────┘               │
│                       ▼                                                 │
│              ┌─────────────────┐     ┌──────────────────────────────┐  │
│              │ Auth & Config   │     │ Google API Clients           │  │
│              │ OAuth + MCP key │     │ Gmail │ Docs                 │  │
│              └─────────────────┘     └──────────────┬───────────────┘  │
└─────────────────────────────────────────────────────┼──────────────────┘
                                                      │ HTTPS
                                                      ▼
                                    ┌─────────────────────────────────────┐
                                    │         Google Cloud / APIs         │
                                    │  Gmail API  │  Google Docs API      │
                                    └─────────────────────────────────────┘
```

The MCP server is the single integration point: clients never talk to Google APIs directly; they discover and call MCP tools.

---

## 4. Logical Components

### 4.1 Transport Layer

Responsible for accepting MCP JSON-RPC messages and returning responses.

| Mode | Mechanism | Typical clients |
|------|-----------|-----------------|
| `stdio` | stdin/stdout pipes; process lifecycle owned by the host app | Claude Desktop, Cursor, Antigravity, local CLI agents |
| Streamable HTTP | HTTP endpoint (e.g. `POST /mcp`); session-aware streaming where supported | Custom backends, LangChain adapters, cloud agents |
| SSE (legacy fallback) | Server-Sent Events endpoint for older MCP HTTP clients | Legacy remote MCP clients |

**Selection**

- CLI: `--transport stdio` \| `--transport http --port 8000`
- Env: `MCP_TRANSPORT`, `MCP_PORT`, `MCP_HOST` (defaults: `stdio`, `8000`, `127.0.0.1`)

**HTTP security boundary**

- Require `Authorization: Bearer <MCP_API_KEY>` (or equivalent middleware) before MCP methods run
- Bind to localhost by default; expose publicly only behind TLS (reverse proxy, Cloud Run, ngrok/Cloudflare Tunnel)

### 4.2 MCP Protocol Core

- Registers tools and their JSON Schemas
- Implements `tools/list` and `tools/call` (and any SDK-required lifecycle: initialize, capabilities)
- Maps tool names → handler functions
- Normalizes handler return values into MCP content (text/JSON structured results)

Recommended stack (choose one implementation language for the repo):

| Language | SDK | Notes |
|----------|-----|--------|
| **Python (preferred for FastMCP velocity)** | `mcp` + FastMCP | Pydantic models → schemas; easy stdio + HTTP |
| TypeScript | `@modelcontextprotocol/sdk` | Zod schemas; strong Node ecosystem fit |

Architecture below is language-agnostic; examples lean Python/FastMCP.

### 4.3 Tool Handlers

Thin orchestration layer:

1. Validate inputs (schema / Pydantic / Zod)
2. Call Google service module
3. Map success → confirmation payload
4. Map failures → non-throwing structured error text for the agent

### 4.4 Google Integration Layer

| Module | Responsibility |
|--------|----------------|
| `auth.google` | Load `credentials.json`, run/refresh OAuth, persist `token.json`, build authorized `Credentials` |
| `services.gmail` | Build MIME message, base64url-encode, `users.messages.send` |
| `services.docs` | `documents.get` → end index; `documents.batchUpdate` InsertText |

Shared concerns: retries for transient 5xx/429 (bounded), timeouts, and mapping `HttpError` → domain errors.

### 4.5 Configuration & Secrets

| Variable | Purpose |
|----------|---------|
| `GOOGLE_CREDENTIALS_PATH` | Path to OAuth client secrets (`credentials.json`) |
| `GOOGLE_TOKEN_PATH` | Path to stored user token (`token.json`) |
| `MCP_API_KEY` | Bearer token for HTTP transport (required when `transport=http`) |
| `MCP_TRANSPORT` / `MCP_PORT` / `MCP_HOST` | Transport selection |
| `LOG_LEVEL` | Logging verbosity |

Never commit `credentials.json`, `token.json`, or `.env`.

---

## 5. Authentication Architecture

### 5.1 Google OAuth 2.0 (Workspace APIs)

```
First run / missing token:
  Client secrets (credentials.json)
       → Browser OAuth consent (desktop/web flow)
       → Exchange code → token.json (access + refresh)

Subsequent runs:
  Load token.json → refresh if expired → Authorized HTTP client → Gmail/Docs APIs
```

**Scopes (minimal)**

- `https://www.googleapis.com/auth/gmail.send`
- `https://www.googleapis.com/auth/documents`

**Operational notes**

- Consent must complete once per machine/user identity before agents can call tools
- For headless/cloud deploy: pre-generate `token.json` offline, or use a service account only if product requirements later expand (v1 assumes user OAuth as specified)
- Token refresh happens inside the Google auth helper; tool handlers always receive a ready client

### 5.2 MCP HTTP Endpoint Auth

```
Remote client
  → HTTPS request to /mcp
  → Middleware checks Authorization: Bearer <MCP_API_KEY>
  → 401 if missing/invalid
  → MCP router if valid
```

`stdio` mode does not use `MCP_API_KEY` (trust boundary is the local OS user / host app). Document that exposing stdio over untrusted networks is unsupported.

### 5.3 Trust Boundaries

```
[Untrusted network] --TLS+Bearer--> [MCP HTTP] --OAuth token--> [Google APIs]
[Local desktop app] ----stdio----> [MCP process] --OAuth token--> [Google APIs]
```

---

## 6. Tool Design

### 6.1 `send_email`

| Field | Type | Required | Rules |
|-------|------|----------|-------|
| `to` | string | yes | Valid email |
| `subject` | string | yes | Non-empty |
| `body` | string | yes | Plain text or HTML |
| `cc` | string | no | Comma-separated emails |
| `bcc` | string | no | Comma-separated emails |

**Flow**

```
validate emails
  → build MIME (To/Cc/Bcc/Subject/Body)
  → base64url encode (URL-safe, strip padding as required by Gmail API)
  → gmail.users.messages.send(userId="me", body={raw: ...})
  → return { status, message_id, to, subject }
```

**Success result (example shape)**

```json
{
  "status": "sent",
  "message_id": "18c…",
  "to": "colleague@example.com",
  "subject": "MCP Test"
}
```

### 6.2 `append_to_google_doc`

| Field | Type | Required | Rules |
|-------|------|----------|-------|
| `document_id` | string | yes | Docs ID from URL |
| `text` | string | yes | Content to append |
| `add_newline` | boolean | no (default `true`) | Prepend `\n` before insert |

**Flow**

```
documents.get(document_id)
  → endIndex = body.content[-1].endIndex
  → insertAt = endIndex - 1
  → content = ("\n" if add_newline else "") + text
  → documents.batchUpdate(InsertTextRequest{ location.index=insertAt, text=content })
  → return { status, document_id, chars_appended }
```

**Error mapping**

| Google status | Agent-facing meaning |
|---------------|----------------------|
| 404 | Document not found or inaccessible |
| 403 | Permission denied / insufficient scope |
| 401 | Google auth expired/invalid—re-auth required |
| 429 / 5xx | Transient; suggest retry |

### 6.3 Schema Strategy

- Define request models with Pydantic (or Zod)
- Let the MCP SDK advertise JSON Schema from those models
- Keep descriptions agent-friendly (what the tool does, format of IDs, defaults)
- Prefer returning a single `text` content block containing JSON for maximum client compatibility; optionally add structured content if the SDK version supports it consistently

### 6.4 Tool Annotations (forward-compatible)

For stretch human-in-the-loop:

- Mark `send_email` with destructive / side-effect hints (`destructiveHint: true` where supported)
- Optional elicitation / confirmation before send

v1 may ship annotations as metadata without blocking on elicitation support.

---

## 7. Runtime & Process Model

### 7.1 stdio Mode

```
Host (Cursor / Claude Desktop)
  spawns: uv run run_server.py --transport stdio
  env: GOOGLE_* paths
  ↔ JSON-RPC on stdin/stdout
  process exits when host closes pipes
```

Logging must not write to stdout (corrupts MCP framing). Use stderr or a log file.

### 7.2 HTTP Mode

```
Process listens on MCP_HOST:MCP_PORT
  GET/POST /mcp (per SDK Streamable HTTP conventions)
  Optional health: GET /health → 200 { "ok": true }
  Auth middleware on /mcp
```

One process holds one Google user token. Horizontal scale = N processes with distinct tokens/config, not sticky multi-user sessions in v1.

### 7.3 Startup Sequence

```
1. Parse CLI + env
2. Validate config (credentials path exists; if http → MCP_API_KEY set)
3. Initialize Google auth (load/refresh token; interactive consent if needed and TTY available)
4. Build Gmail + Docs service clients
5. Register MCP tools
6. Start selected transport
7. Ready for tools/list and tools/call
```

If Google consent is required in non-interactive HTTP/cloud start, fail fast with a clear log instructing offline token bootstrap.

---

## 8. Suggested Project Structure

```
MCP_Server/
├── architecture.md
├── deployment.md                # Vercel (primary) + Docker/Railway notes
├── problemStatement.md
├── README.md
├── app.py                       # Vercel ASGI entry (stateless Streamable HTTP)
├── requirements.txt             # Vercel Python installer
├── vercel.json
├── Dockerfile / railway.toml    # optional container deploy
├── pyproject.toml
├── .env.example
├── .gitignore                   # credentials.json, token.json, .env
├── src/
│   └── google_workspace_mcp/
│       ├── __init__.py
│       ├── server.py            # FastMCP core (imported by run_server.py / app.py)
│       ├── asgi.py              # serverless ASGI factory
│       ├── bootstrap.py         # GOOGLE_*_B64 → filesystem secrets
│       ├── config.py            # env loading & validation
│       ├── schemas.py           # Pydantic tool input models
│       ├── auth/
│       │   ├── google_oauth.py  # credentials, token, refresh
│       │   └── http_bearer.py   # MCP_API_KEY middleware
│       ├── tools/
│       │   ├── send_email.py
│       │   └── append_to_doc.py
│       ├── services/
│       │   ├── gmail.py
│       │   ├── docs.py
│       │   └── retries.py       # bounded 429/5xx retries
│       └── errors.py            # HttpError → agent messages
├── tests/
└── configs/
```

TypeScript variant mirrors the same layers (`src/server.ts`, `src/auth/`, `src/tools/`, `src/services/`).

---

## 9. Sequence Diagrams

### 9.1 Local Agent Sends Email (stdio)

```
Agent/IDE          MCP Server           Google Auth          Gmail API
   │                    │                    │                   │
   │ tools/call         │                    │                   │
   │ send_email{...}    │                    │                   │
   │───────────────────▶│                    │                   │
   │                    │ get_credentials()  │                   │
   │                    │───────────────────▶│                   │
   │                    │◀── Credentials ────│                   │
   │                    │ messages.send(raw)                     │
   │                    │───────────────────────────────────────▶│
   │                    │◀────────────── message id ─────────────│
   │◀── result JSON ────│                    │                   │
```

### 9.2 Remote Agent Appends to Doc (HTTP)

```
Custom Agent      TLS Proxy      MCP HTTP(+Bearer)     Docs API
     │                │                 │                 │
     │ POST /mcp      │                 │                 │
     │ Authorization  │                 │                 │
     │───────────────▶│────────────────▶│                 │
     │                │            validate API key       │
     │                │            documents.get          │
     │                │──────────────────────────────────▶│
     │                │            batchUpdate insert     │
     │                │──────────────────────────────────▶│
     │◀───────────────│◀──────── result ──────────────────│
```

---

## 10. Error Handling Strategy

| Layer | Behavior |
|-------|----------|
| Schema validation | Reject bad args before Google calls; return validation message |
| Google `HttpError` | Catch; map status → clear string; do not raise out of tool handler |
| Auth failures | Instruct re-run OAuth / check token path |
| Unexpected exceptions | Log stack to stderr; return generic safe error to client |
| Transport errors | SDK/framework handling; process stays up in HTTP mode |

Principle: **tool failures are data returned to the LLM**, not process crashes.

---

## 11. Observability

- Structured logs on stderr: request id (if available), tool name, latency, success/failure, Google status code
- Never log full email bodies, BCC lists, or OAuth tokens
- Optional `GET /health` for orchestrators (HTTP mode only)

---

## 12. Security Architecture

1. **Secrets**: filesystem paths via env; gitignore secrets; rotate `MCP_API_KEY`
2. **Scopes**: only send-mail + documents write/read as required by Docs API usage
3. **HTTP**: Bearer required; prefer TLS termination; default bind `127.0.0.1`
4. **Input validation**: email format; reject empty subject/body; sane max length on `text`/`body` to avoid abuse
5. **Supply chain**: pin SDK and Google client library versions in lockfile
6. **Destructive actions**: document that `send_email` has external side effects; stretch goal adds confirmation

---

## 13. Multi-Client Integration Architecture

### 13.1 Desktop / IDE (`stdio`)

Example registration (matches acceptance criteria):

```json
{
  "mcpServers": {
    "google-workspace-mcp": {
      "command": "uv",
      "args": ["run", "run_server.py", "--transport", "stdio"],
      "env": {
        "GOOGLE_CREDENTIALS_PATH": "/path/to/credentials.json",
        "GOOGLE_TOKEN_PATH": "/path/to/token.json"
      }
    }
  }
}
```

### 13.2 Custom Agents

- **stdio**: spawn server as subprocess; `ClientSession` over stdio streams
- **HTTP**: `ClientSession` or framework MCP adapter targeting `http://localhost:8000/mcp` with Bearer header

Capability checks for acceptance:

1. `tools/list` returns both tools with schemas
2. `tools/call` `send_email` delivers mail
3. `tools/call` `append_to_google_doc` updates the live Doc

### 13.3 Remote / Cloud

```
Internet clients → HTTPS (ngrok / Cloudflare Tunnel / Cloud Run)
                 → Bearer MCP_API_KEY
                 → Streamable HTTP /mcp
                 → Google APIs (token.json mounted as secret)
```

---

## 14. Deployment Views

### 14.1 Local developer

- `uv sync`
- Place GCP OAuth client file; run once for consent (`scripts/generate_token.py`)
- IDE config points at `stdio`

### 14.2 Remote / serverless (Vercel — primary cloud path)

- Entrypoint: `app.py` (`stateless_http=True` Streamable HTTP)
- Secrets via `GOOGLE_CREDENTIALS_B64` + `GOOGLE_TOKEN_B64` (+ `MCP_API_KEY`)
- See [`deployment.md`](deployment.md)

### 14.3 Container (optional)

```
Image: slim Python base + uv (Dockerfile)
Env: GOOGLE_*, MCP_API_KEY, MCP_TRANSPORT=http
Secrets: volume `/secrets` or B64 bootstrap
Expose: $PORT / 8000
Healthcheck: /health
```

Suitable for Railway, Cloud Run, Render, ECS when a long-lived process is preferred.

---

## 15. GCP Prerequisites (External Dependency)

1. Create GCP project
2. Enable **Gmail API** and **Google Docs API**
3. Configure OAuth consent screen
4. Create OAuth client ID (Desktop or Web, matching flow)
5. Download `credentials.json`
6. First-run consent produces `token.json`

Architecture assumes these exist before production tool calls succeed.

---

## 16. Testing Architecture

| Layer | What |
|-------|------|
| Unit | MIME encoding, email validation, endIndex − 1 insert math, Bearer middleware |
| Contract | Tool JSON Schema shape; MCP list/call with in-memory or stdio test client |
| Integration (opt-in) | Real Gmail + Docs against a test account; gated by env credentials |
| Acceptance | Scripts/prompts matching §5 of the problem statement (email + doc append E2E) |

Mock Google API clients in CI by default so PRs do not need live Workspace access.

---

## 17. Stretch Goals — Architectural Hooks

| Goal | Hook |
|------|------|
| `create_google_doc` / `search_google_docs` | New tools + Drive scope `drive.readonly` (and docs create as needed); same service layer pattern |
| Human-in-the-loop | MCP elicitation or client-side confirmation via tool annotations on `send_email` |
| Docker | Dockerfile + compose with secret mounts; HTTP transport default in container |

Keep v1 tool surface minimal; add tools without changing transport or auth cores.

---

## 18. Implementation Phases

| Phase | Deliverable |
|-------|-------------|
| P0 | Project scaffold, config, Google OAuth helper, stdio MCP with both tools |
| P1 | Hardened validation, error mapping, example IDE config, unit tests |
| P2 | Streamable HTTP + Bearer auth + `/health` |
| P3 | E2E acceptance with local agent + documented remote tunnel setup |
| P4 (optional) | Stretch tools, elicitation, Docker |

---

## 19. Key Architectural Decisions (ADR Summary)

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Protocol | MCP (official SDK) | Universal client compatibility |
| Dual transport | stdio + Streamable HTTP (SSE fallback) | Local IDEs and remote/custom agents |
| Google auth | User OAuth, token file | Matches Workspace user actions (send as user, edit user docs) |
| HTTP auth | Static Bearer `MCP_API_KEY` | Simple, sufficient for single-tenant remote access in v1 |
| Tool count | Two tools only in v1 | Clear MVP; extensible service layer |
| Errors | Soft-fail to client | Agents can recover; server stays alive |

---

## 20. Non-Goals & Constraints Recap

- Not a general Google Workspace admin platform
- Not multi-user SaaS auth in v1 (one Google identity per running server)
- Not a substitute for Google’s own rate limits and quota policies
- stdout reserved for MCP in stdio mode—no incidental prints

---

## 21. Success Criteria (Architecture Traceability)

| Acceptance criterion | Architectural support |
|----------------------|------------------------|
| IDE `stdio` registration | Transport switch + env-based Google paths |
| Custom agent `tools/list` + `tools/call` | Protocol core + HTTP `/mcp` |
| Remote ChatGPT/cloud via HTTPS + Bearer | Streamable HTTP + `MCP_API_KEY` + TLS edge |
| Email E2E | `send_email` → Gmail MIME + `messages.send` |
| Doc append E2E | `append_to_google_doc` → get + batchUpdate insert at end |

When these paths are implemented as specified above, the system meets the problem statement’s definition of done.
