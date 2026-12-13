"""Local read-only MCP server for Tandem Source exports."""

from importlib.metadata import version

__version__ = version("tandem-mcp").replace("b", "-beta.")
