"""Render an agent budget and a human review view from the same verdict."""

from collections import Counter
from html import escape
from itertools import islice
import json

from . import __version__

MAX_ATTENTION = 10

NEXT_ACTION = {
    "verified": "continue_review",
    "regression": "review_failed_contracts",
    "conflict": "resolve_merge_conflicts",
    "inconclusive": "inspect_missing_evidence",
    "error": "correct_inputs_or_environment",
}
NEXT_ACTION_BY_REASON = {
    "resolution_parents_mismatch": "select_resolution_for_current_commits",
    "unrelated_histories": "check_repository_history",
}
ACTION_DESCRIPTION = {
    "continue_review": "Continue normal review. The listed contracts passed.",
    "review_failed_contracts": "Review the failed contracts before merging. Recheck any proposed resolution.",
    "resolve_merge_conflicts": "Resolve the conflicts in a local merge commit, then verify that commit.",
    "inspect_missing_evidence": "Check the baseline and the missing or unsupported evidence before merging.",
    "select_resolution_for_current_commits": "Use a merge commit whose first parent is the fork and second parent is upstream.",
    "check_repository_history": "Check that the refs share history and that the local repository has complete history.",
    "correct_inputs_or_environment": "Check the inputs and runner configuration, then rerun verification.",
}


def next_action(report: dict) -> str:
    return NEXT_ACTION_BY_REASON.get(report.get("reason"), NEXT_ACTION[report["status"]])


def summarize(report: dict) -> dict:
    """Return a fixed-size response that keeps paths, blobs, and literals out of model context."""
    counts = Counter(entry["status"] for entry in report.get("contracts", []))
    attention = []
    for entry in report.get("contracts", []):
        if entry["status"] != "preserved" and len(attention) < MAX_ATTENTION:
            attention.append({
                "id": entry["id"], "status": entry["status"],
                "baseline_state": entry["baseline"]["state"],
                "candidate_state": entry["candidate"]["state"],
            })

    compact = {
        key: report[key] for key in (
            "schema_version", "status", "fork_oid", "upstream_oid", "merge_base_oid",
            "candidate_tree_oid", "contracts_sha256", "resolution_oid",
        ) if key in report
    }
    compact.update(
        format="summary",
        verifier_version=__version__,
        next_action=next_action(report),
        contract_counts={state: counts[state] for state in ("preserved", "regression", "inconclusive")},
        attention=attention,
        omitted_attention=counts["regression"] + counts["inconclusive"] - len(attention),
    )
    if report["status"] == "conflict":
        compact["conflict_count"] = report.get("conflict_details", {}).get("total")
    return compact


def _display(path: str) -> str:
    value = json.dumps(path, ensure_ascii=True)
    return value if len(value) <= 180 else value[:177] + "..."


def render_markdown(report: dict) -> str:
    compact = summarize(report)
    lines = [
        f'## ForkBridge · {compact["status"].upper()}',
        "",
        ACTION_DESCRIPTION[compact["next_action"]],
        "",
    ]
    details = [
        f"{label}: {report[key]}" for label, key in (
            ("Fork", "fork_oid"), ("Upstream", "upstream_oid"), ("Resolution", "resolution_oid"),
        ) if key in report
    ]
    counts = compact["contract_counts"]
    if sum(counts.values()):
        details.append("Contracts: " + ", ".join(f"{count} {state}" for state, count in counts.items()))
    findings = (item for item in report.get("contracts", []) if item["status"] != "preserved")
    for entry in islice(findings, MAX_ATTENTION):
        detail = f'{entry["baseline"]["reason"]} → {entry["candidate"]["reason"]}'
        details.append(f'{entry["status"]}: {entry["id"]} {_display(entry["path"])} ({detail})')
    if compact["omitted_attention"]:
        details.append(f'{compact["omitted_attention"]} additional contract findings in the JSON report.')

    conflicts = report.get("conflict_details")
    if conflicts and conflicts["available"]:
        shown = conflicts["records"][:5]
        for entry in shown:
            paths = ", ".join(_display(path) for path in entry["paths"][:3])
            remaining = entry["omitted_paths"] + max(0, len(entry["paths"]) - 3)
            if remaining:
                paths += f" (+{remaining} omitted)"
            details.append(f'{entry["kind"]}: {paths or "(no displayable paths)"}')
        if conflicts["total"] > len(shown):
            details.append(f'{conflicts["total"] - len(shown)} additional conflict records. See the JSON report.')
    elif report["status"] == "conflict":
        details.append("Structured conflict details were unavailable for this Git result.")
        for path in (conflicts or {}).get("staged_paths", [])[:5]:
            details.append(f"Unmerged path: {_display(path)}")

    if details:
        lines.extend(["<pre>", escape("\n".join(details)), "</pre>", ""])
    return "\n".join(lines) + "\n"
