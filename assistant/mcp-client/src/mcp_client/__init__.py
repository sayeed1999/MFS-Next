"""Typed MCP client for the MFS server. Imports nothing from the assistant service."""

from mcp_client.client import ALLOWED_TOOLS, MfsClient, MfsError, MfsUnavailable
from mcp_client.config import MfsClientConfig

__all__ = ["ALLOWED_TOOLS", "MfsClient", "MfsClientConfig", "MfsError", "MfsUnavailable"]
