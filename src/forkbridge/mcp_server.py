"""Expose ForkBridge verification to a local MCP client over stdio."""

import argparse
from pathlib import Path
import re
from typing import Any

from . import __version__
from .core import VerificationError, load_contracts, verify

COMMIT_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve ForkBridge verification over MCP stdio.")
    parser.add_argument("--repo", type=Path, required=True, help="Trusted local Git repository")
    parser.add_argument("--contracts", type=Path, required=True, help="Policy file outside the checkout")
    args = parser.parse_args()
    repo = args.repo.resolve()
    policy = args.contracts.resolve()
    if not repo.is_dir():
        parser.error("--repo must be an existing directory")
    if not policy.is_file() or policy.is_relative_to(repo):
        parser.error("--contracts must be an existing file outside the repository")
    try:
        load_contracts(policy)
    except (OSError, VerificationError):
        parser.error("--contracts could not be loaded")
    try:
        from mcp.server import MCPServer
        from mcp.types import ToolAnnotations
    except ModuleNotFoundError as exc:
        if exc.name != "mcp":
            raise
        parser.error("install ForkBridge with the mcp extra to start the server")

    server = MCPServer(
        "ForkBridge",
        version=__version__,
        instructions="Check the operator's static fork contracts before reviewing an upstream merge.",
    )

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
    def verify_merge(fork_oid: str, upstream_oid: str) -> dict[str, Any]:
        """Compare full local commit IDs and return the ForkBridge JSON evidence report."""
        if not COMMIT_ID.fullmatch(fork_oid) or not COMMIT_ID.fullmatch(upstream_oid):
            return {"schema_version": 1, "status": "error", "reason": "expected full Git commit IDs"}
        try:
            return verify(repo, fork_oid, upstream_oid, policy)
        except (VerificationError, OSError, UnicodeError, ValueError, RecursionError):
            return {"schema_version": 1, "status": "error", "reason": "verification failed"}

    server.run(transport="stdio")


if __name__ == "__main__":
    main()
