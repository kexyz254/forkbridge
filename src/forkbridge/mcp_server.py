"""Expose ForkBridge verification to a local MCP client over stdio."""

import argparse
from pathlib import Path
import re
from typing import Any, Literal

from . import __version__
from .core import VerificationError, load_contracts, verify
from .reporting import summarize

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
    def verify_merge(
        fork_oid: str, upstream_oid: str, resolution_oid: str | None = None,
        detail: Literal["full", "summary"] = "full",
    ) -> dict[str, Any]:
        """Check full local commit IDs. Request summary detail for a bounded response without paths."""
        commit_ids = (fork_oid, upstream_oid) if resolution_oid is None else (fork_oid, upstream_oid, resolution_oid)
        if not all(COMMIT_ID.fullmatch(commit) for commit in commit_ids):
            result = {"schema_version": 1, "status": "error", "reason": "expected full Git commit IDs"}
        else:
            try:
                result = verify(repo, fork_oid, upstream_oid, policy, resolution=resolution_oid)
            except (VerificationError, OSError, UnicodeError, ValueError, RecursionError):
                result = {"schema_version": 1, "status": "error", "reason": "verification failed"}
        return summarize(result) if detail == "summary" else result

    server.run(transport="stdio")


if __name__ == "__main__":
    main()
