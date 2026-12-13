"""MCP stdio adapter exposing LISA CLI primitives as first-class agent tools."""

from .server import LisaMcpServer, main, serve

__all__ = ["LisaMcpServer", "main", "serve"]
