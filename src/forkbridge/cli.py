"""Stable JSON command-line interface for CI and automated agents."""
import argparse
import json
from pathlib import Path
from . import __version__
from .core import EXIT, VerificationError, verify

class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise VerificationError(message)


def main(argv=None):
    parser = Parser(prog="forkbridge", description="Verify explicit fork invariants before merging upstream.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True, parser_class=Parser)
    check = sub.add_parser("verify", help="Inspect committed Git trees without checking out code")
    check.add_argument("--repo", type=Path, default=Path("."))
    check.add_argument("--fork", required=True)
    check.add_argument("--upstream", required=True)
    check.add_argument("--contracts", required=True, type=Path)
    sub.add_parser("capabilities", help="Discover supported agent operations and exit codes")
    try:
        args = parser.parse_args(argv)
        if args.command == "capabilities":
            result = {"schema_version": 1, "version": __version__, "commands": ["verify", "capabilities"],
                      "contract_kinds": ["exists", "contains", "sha256", "json_equals"],
                      "exit_codes": EXIT, "executes_repository_code": False, "auto_merge": False}
            code = 0
        else:
            result = verify(args.repo, args.fork, args.upstream, args.contracts)
            code = EXIT[result["status"]]
    except (VerificationError, OSError, UnicodeError, ValueError, RecursionError) as exc:
        result = {"schema_version": 1, "status": "error", "reason": str(exc) if isinstance(exc, VerificationError) else type(exc).__name__}
        code = EXIT["error"]
    print(json.dumps(result, sort_keys=True, ensure_ascii=True, allow_nan=False))
    return code
