"""Google API service wrappers."""

from google_workspace_mcp.services.container import GoogleServices
from google_workspace_mcp.services.docs import append_text_to_doc, compute_insert_index
from google_workspace_mcp.services.gmail import build_raw_message, send_email, validate_email_list

__all__ = [
    "GoogleServices",
    "append_text_to_doc",
    "build_raw_message",
    "compute_insert_index",
    "send_email",
    "validate_email_list",
]
