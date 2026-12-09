#!/usr/bin/env python3
"""Print a compact summary of a CodeRabbit agent-mode NDJSON review log."""

import json
import sys
from collections import Counter

SEVERITY_ORDER = ["critical", "major", "minor", "trivial", "info", "none"]


def severity_rank(severity):
    try:
        return SEVERITY_ORDER.index(severity)
    except ValueError:
        return len(SEVERITY_ORDER)


def main(path):
    findings = []
    complete = None
    errors = []

    with open(path, encoding="utf-8") as log:
        for line in log:
            line = line.strip()
            if not line:
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue

            event_type = event.get("type")
            if event_type == "finding":
                findings.append(event)
            elif event_type == "complete":
                complete = event
            elif event_type == "error":
                errors.append(event)

    findings.sort(key=lambda item: severity_rank(item.get("severity", "")))
    counts = Counter(item.get("severity", "unknown") for item in findings)

    print("\nCodeRabbit summary")
    if complete:
        gate = complete.get("gate") or {}
        print(
            "  status={status} gate={gate} findings={findings}".format(
                status=complete.get("status", "unknown"),
                gate=gate.get("status", "n/a"),
                findings=complete.get("findings", len(findings)),
            )
        )
        if complete.get("outcome"):
            print("  outcome={}".format(complete["outcome"]))
        if complete.get("unreviewedFileCount"):
            print("  unreviewed_files={}".format(complete["unreviewedFileCount"]))
    else:
        print("  status=incomplete (no complete event received)")
        print("  findings={}".format(len(findings)))

    if counts:
        print(
            "  severities="
            + ", ".join(
                "{}:{}".format(severity, counts[severity])
                for severity in SEVERITY_ORDER
                if counts[severity]
            )
        )

    if errors:
        print("  errors:")
        for error in errors:
            print(
                "    {}: {}".format(
                    error.get("errorType", "error"),
                    error.get("message", "unknown error"),
                )
            )

    for finding in findings:
        location = finding.get("fileName", "?")
        if finding.get("startLine"):
            location += ":{}".format(finding["startLine"])
            if finding.get("endLine") and finding["endLine"] != finding["startLine"]:
                location += "-{}".format(finding["endLine"])
        title = finding.get("title") or finding.get("comment") or "finding"
        print(
            "  [{}] {} - {}".format(finding.get("severity", "unknown"), location, title)
        )

    if not findings and complete:
        print("  No findings.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: coderabbit-summary.py <review.ndjson>", file=sys.stderr)
        raise SystemExit(64)
    main(sys.argv[1])
