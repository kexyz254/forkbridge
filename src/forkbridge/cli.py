"""Stable JSON command-line interface for CI and automated agents."""
import argparse
import json
from pathlib import Path
from . import __version__
from .core import EXIT, VerificationError, verify
from .reporting import summarize

class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise VerificationError("invalid arguments")


def main(argv=None):
    parser = Parser(prog="forkbridge", description="Verify explicit fork invariants before merging upstream.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True, parser_class=Parser)
    check = sub.add_parser("verify", help="Inspect committed Git trees without checking out code")
    check.add_argument("--repo", type=Path, default=Path("."))
    check.add_argument("--fork", required=True)
    check.add_argument("--upstream", required=True)
    check.add_argument("--contracts", required=True, type=Path)
    check.add_argument("--resolution", help="Existing merge commit with fork and upstream as its two parents")
    check.add_argument("--summary", action="store_true", help="Return bounded JSON without file paths")
    sub.add_parser("capabilities", help="Discover supported agent operations and exit codes")
    args = None
    try:
        args = parser.parse_args(argv)
        if args.command == "capabilities":
            result = {"schema_version": 1, "version": __version__, "commands": ["verify", "capabilities"],
                      "contract_kinds": ["exists", "contains", "sha256", "json_equals"],
                      "exit_codes": EXIT, "executes_repository_code": False, "auto_merge": False,
                      "report_formats": ["full", "summary"], "verify_resolution": True}
            code = 0
        else:
            result = verify(args.repo, args.fork, args.upstream, args.contracts, resolution=args.resolution)
            code = EXIT[result["status"]]
    except (VerificationError, OSError, UnicodeError, ValueError, RecursionError) as exc:
        result = {"schema_version": 1, "status": "error", "reason": str(exc) if isinstance(exc, VerificationError) else type(exc).__name__}
        code = EXIT["error"]
    if args and args.command == "verify" and args.summary:
        result = summarize(result)
    print(json.dumps(result, sort_keys=True, ensure_ascii=True, allow_nan=False))
    return code
