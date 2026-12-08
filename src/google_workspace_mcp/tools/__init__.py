"""MCP tool registration."""

from google_workspace_mcp.tools.append_to_doc import register_append_to_doc
from google_workspace_mcp.tools.send_email import register_send_email

__all__ = ["register_append_to_doc", "register_send_email"]
