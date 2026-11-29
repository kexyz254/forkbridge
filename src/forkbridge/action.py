"""Run the verifier and expose its report to subsequent GitHub Actions steps."""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile

from .core import EXIT


def main() -> int:
    command = [sys.executable, "-P", "-m", "forkbridge", "verify"]
    for flag, key in (
        ("repo", "REPO"),
        ("fork", "FORK"),
        ("upstream", "UPSTREAM"),
        ("contracts", "CONTRACTS"),
    ):
        command.append(f"--{flag}={os.environ[f'FORKBRIDGE_{key}']}")

    with NamedTemporaryFile(
        dir=os.environ["RUNNER_TEMP"], prefix="forkbridge-", suffix=".json", delete=False
    ) as report:
        result = subprocess.run(command, stdout=report, check=False)
    path = Path(report.name)
    try:
        payload = json.loads(path.read_bytes())
        status = payload["status"]
        if payload["schema_version"] != 1 or EXIT[status] != result.returncode:
            raise ValueError("invalid verifier result")
    except (KeyError, TypeError, ValueError):
        status = "error"
        path.write_text(
            json.dumps({"schema_version": 1, "status": status, "reason": "invalid_verifier_output"}),
            encoding="utf-8",
        )

    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8", newline="\n") as output:
        output.write(f"status={status}\nreport={path}\n")
    print(f"ForkBridge status: {status}")
    return EXIT[status]


if __name__ == "__main__":
    sys.exit(main())
