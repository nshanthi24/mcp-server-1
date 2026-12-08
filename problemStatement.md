# Problem Statement: Universal Google Workspace MCP Server

## 1. Overview

Build a Model Context Protocol (MCP) server that acts as a universal, model-agnostic bridge between **any AI agent or client**—including local IDE/desktop assistants (Claude Desktop, Cursor, Antigravity), cloud-based assistants (ChatGPT / OpenAI Agents), and custom-built AI agents (LangGraph, CrewAI, AutoGen, or custom Python/Node.js agent loops)—and Google Workspace services.

By adhering strictly to the open MCP specification and supporting both local and remote transport protocols, the server will expose standardized tools allowing any compatible AI agent to execute real-world actions—specifically **sending emails via Gmail** and **appending text to Google Docs**—based on natural language instructions.

## 2. Objectives

* Implement a fully compliant MCP server using the official MCP SDK (Python `mcp` / `FastMCP` or TypeScript `@modelcontextprotocol/sdk`).
* Support **dual transport layers** (`stdio` and `Streamable HTTP` / `SSE`) so both local CLI-spawned clients and remote/custom HTTP-based AI agents can connect seamlessly.
* Authenticate securely with Google APIs (OAuth 2.0) to manage user permissions safely.
* Expose two well-defined, strongly-typed MCP tools with clear JSON schemas so any LLM (Claude, GPT, Gemini, Llama, etc.) can reliably discover and invoke them.
* Ensure graceful error handling, transport security, and informative feedback loops for the calling agent.

## 3. Functional Requirements

### Tool 1: `send_email`

Allows any connected AI agent to compose and dispatch an email through the authenticated user's Gmail account.

* **Description:** Sends an email to a specified recipient with a subject and body.
* **Input Parameters:**
  * `to` (string, **required**): Recipient's email address (e.g., `colleague@example.com`).
  * `subject` (string, **required**): The subject line of the email.
  * `body` (string, **required**): The plain text or HTML content of the email.
  * `cc` (string, *optional*): Comma-separated list of CC email addresses.
  * `bcc` (string, *optional*): Comma-separated list of BCC email addresses.
* **Expected Behavior:**
  * Validate email format before attempting to send.
  * Construct a MIME message, encode it in base64url format, and send via the Gmail API (`users.messages.send`).
* **Output:** Returns a structured text/JSON confirmation containing the sent Message ID or a descriptive error message if delivery fails.

### Tool 2: `append_to_google_doc`

Allows any connected AI agent to add new text content to the end of an existing Google Document.

* **Description:** Appends a block of text (with optional newline formatting) to the end of a specified Google Doc.
* **Input Parameters:**
  * `document_id` (string, **required**): The unique ID of the Google Doc (found in the document's URL: `https://docs.google.com/document/d/<DOCUMENT_ID>/edit`).
  * `text` (string, **required**): The content to append to the document.
  * `add_newline` (boolean, *optional*, default: `true`): Whether to prepend a newline (`\n`) before inserting the text so it starts on a fresh paragraph.
* **Expected Behavior:**
  * Fetch the document metadata/content using `documents.get` to determine the current end index of the document body.
  * Execute `documents.batchUpdate` with an `InsertTextRequest` targeting the end index (specifically `endIndex - 1` to remain inside the final body section).
* **Output:** Returns a confirmation message with the Document ID and character count appended, or a descriptive error (e.g., `404 Not Found`, `403 Permission Denied`).

## 4. Technical & Architectural Requirements

1. **Universal Transport Layer (Local & Remote):**
   * **`stdio` (Standard Input/Output):** For local subprocess integration with desktop apps and IDEs (Claude Desktop, Cursor, Antigravity, local CLI agents).
   * **`Streamable HTTP` (and legacy `SSE` fallback):** Expose an HTTP endpoint (e.g., `/mcp`) so remote agents, web-based AI platforms (like ChatGPT Connectors/Actions), and custom-built backend AI agents can connect over the network.
   * Allow switching transports via CLI flags or environment variables (e.g., `--transport stdio` vs. `--transport http --port 8000`).

2. **Authentication & Security:**
   * **Google Workspace Auth:** Utilize Google Cloud Platform (GCP) with **Gmail API** and **Google Docs API** enabled. Implement OAuth 2.0 desktop/web flow (`credentials.json` generating `token.json`) with minimal scopes:
     * `https://www.googleapis.com/auth/gmail.send`
     * `https://www.googleapis.com/auth/documents`
   * **MCP Endpoint Auth (for HTTP transport):** Protect remote HTTP connections using Bearer token authentication (`MCP_API_KEY`) or OAuth so unauthorized agents cannot invoke tools.
   * Never hardcode credentials or tokens in source files; load paths and keys via environment variables (`.env`).

3. **Schema & Validation:**
   * Use Pydantic (Python) or Zod (TypeScript) to generate clean, standard JSON Schemas compatible across all LLM providers (Anthropic, OpenAI, Google, open-weight models).
   * Catch Google API `HttpError` exceptions and return clean, actionable error messages to the MCP client rather than crashing the server process.

## 5. Multi-Agent Integration (Acceptance Criteria)

The implementation is considered complete when it can connect to any agent architecture:

1. **Local IDE / Desktop Client (`stdio`):**
   Registers cleanly in `claude_desktop_config.json`, Cursor MCP settings, or Antigravity.
2. **Custom AI Agent (`stdio` or `HTTP`):**
   A custom agent can connect to `http://localhost:8000/mcp`, list tools, and invoke `send_email` or `append_to_google_doc`.
3. **Remote / Cloud AI Clients:**
   When exposed via HTTPS with Bearer token protection, cloud-based agents can connect and execute both tools.
4. **End-to-End Functional Verification:**
   Email send and Doc append via natural-language agent prompts.
