#!/usr/bin/env python3
"""Validate a native Xcode MCP test receipt without building or running tests."""

import argparse
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import time


PASS_STATES = {"passed", "expected failure"}
DEFAULT_DERIVED_DATA = Path.home() / "Library/Developer/Xcode/DerivedData"


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def count(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def result_data(result):
    if not isinstance(result, dict):
        raise ValueError("Missing native MCP result.")
    data = result.get("structuredContent")
    if data is None:
        for block in result.get("content", []):
            if block.get("type") == "text":
                try:
                    data = json.loads(block.get("text", ""))
                    break
                except (ValueError, TypeError):
                    continue
    if not isinstance(data, dict):
        raise ValueError("Native MCP result has no structured test data.")
    return data


def read_summary(path):
    run = subprocess.run(
        ["xcrun", "xcresulttool", "get", "test-results", "summary", "--path", str(path)],
        capture_output=True, text=True, timeout=30, check=False,
    )
    if run.returncode:
        raise ValueError(f"Cannot read result bundle: {run.stderr.strip()}")
    data = json.loads(run.stdout)
    if not isinstance(data, dict):
        raise ValueError("Invalid xcresulttool summary.")
    return data


def resolve_bundle(reported, started_at, scheme, reader, derived_data, wait_seconds):
    if not isinstance(reported, str) or not reported.endswith(".xcresult") or not Path(reported).is_absolute():
        raise ValueError("Xcode returned no absolute .xcresult bundle path.")
    reported = Path(reported)
    deadline = time.monotonic() + wait_seconds
    while True:
        if (reported / "Info.plist").is_file():
            paths = [reported]
        else:
            paths = sorted(path for path in derived_data.glob("*/Logs/Test/*.xcresult")
                           if path.name == reported.name and (path / "Info.plist").is_file())
        if len(paths) > 1:
            raise ValueError("No unique finalized result bundle; multiple originals match.")
        if paths:
            try:
                summary = reader(paths[0])
                break
            except (OSError, ValueError, subprocess.SubprocessError):
                if time.monotonic() >= deadline:
                    raise
        elif time.monotonic() >= deadline:
            raise ValueError("No unique finalized result bundle; Info.plist is missing.")
        time.sleep(min(0.5, max(0, deadline - time.monotonic())))
    start, finish = summary.get("startTime"), summary.get("finishTime")
    now = time.time()
    if (not number(start) or not number(finish) or start * 1000 < started_at - 2000
            or start > now + 2 or finish < start or finish > now + 2):
        raise ValueError("Result bundle is stale or has invalid execution timestamps.")
    if summary.get("title") != f"Test - {scheme}":
        raise ValueError("Result bundle belongs to a different scheme.")
    return paths[0], summary


def summary_entries(text):
    entries = []
    for block in re.split(r"^-{20,}\s*$", text, flags=re.MULTILINE):
        def field(name):
            match = re.search(rf"^{name}:[ \t]*(.*)$", block, re.MULTILINE)
            return match.group(1).strip() if match else ""
        identifier, state = field("TEST_IDENTIFIER"), field("TEST_STATE")
        if identifier and state:
            issues = re.split(r"^TEST_ISSUES:[ \t]*$", block, flags=re.MULTILINE)
            entries.append({"targetName": field("TEST_TARGET"), "identifier": identifier, "state": state,
                            "errorMessages": [line.strip() for line in issues[1].splitlines() if line.strip()] if len(issues) > 1 else []})
    return entries


def verify_receipt(receipt, *, summary_reader=read_summary, derived_data=DEFAULT_DERIVED_DATA, wait_seconds=30):
    errors = []
    output = {"verified": False, "verificationErrors": errors, "failures": []}
    if not isinstance(receipt, dict):
        errors.append("Test receipt must be an object.")
        return output
    expected = receipt.get("expected", {})
    if not isinstance(expected, dict) or not isinstance(expected.get("schemeName"), str) or not expected["schemeName"].strip():
        errors.append("Expected schemeName must be recorded before the run.")
        return output
    plan = expected.get("testPlanName")
    if "testPlanName" not in expected or (plan is not None and (not isinstance(plan, str) or not plan.strip())):
        errors.append("Record expected testPlanName, or null for a scheme without test plans.")
    for label in ("before", "after"):
        context = receipt.get(label)
        if not isinstance(context, dict) or any(key not in context or context[key] != expected.get(key)
                                                for key in ("schemeName", "testPlanName")):
            errors.append(f"Missing or wrong {label} scheme/test-plan context.")
    started_at = receipt.get("startedAt")
    if not number(started_at) or started_at <= 0 or started_at > time.time() * 1000 + 2000:
        errors.append("Invalid startedAt; record Date.now() immediately before the native test call.")
        return output
    try:
        data = result_data(receipt.get("result"))
    except ValueError as error:
        errors.append(str(error))
        return output
    if receipt["result"].get("isError"):
        errors.append("Native MCP reported an error.")
    status_parts = [str(data.get(key, "")) for key in ("summary", "status", "result", "buildResult", "message")]
    for block in receipt["result"].get("content", []):
        if block.get("type") == "text" and isinstance(block.get("text"), str):
            try:
                json.loads(block["text"])
            except ValueError:
                status_parts.append(block["text"])
    status = "\n".join(status_parts)
    if re.search(r"\b(?:test run|build(?: action)?|operation|request)(?: was| is)? (?:failed|cancelled|canceled|aborted)\b|^(?:failed|cancelled|canceled|aborted)$|\bno tests (?:ran|were run)\b", status, re.IGNORECASE | re.MULTILINE):
        errors.append("Xcode reported a failed or cancelled operation.")
    if data.get("schemeName") != expected["schemeName"] or data.get("activeTestPlanName") != plan:
        errors.append("Native test result belongs to a different or unknown scheme/test plan.")
    counts = data.get("counts", {})
    valid_counts = (isinstance(counts, dict) and all(count(counts.get(key)) for key in ("total", "passed", "failed", "skipped", "notRun"))
                    and count(counts.get("expectedFailures", 0)) and counts["total"] > 0
                    and counts["failed"] == counts["skipped"] == counts["notRun"] == 0
                    and counts["passed"] + counts.get("expectedFailures", 0) == counts["total"])
    if not valid_counts:
        errors.append("Native counts do not confirm a nonempty, complete run without failures or skips.")
    entries = data.get("results", [])
    entries = [entry for entry in entries if isinstance(entry, dict)] if isinstance(entries, list) else []
    summary_path = data.get("fullSummaryPath")
    if isinstance(summary_path, str):
        output["summaryPath"] = summary_path
        try:
            complete = summary_entries(Path(summary_path).read_text())
            if complete:
                entries = complete
            elif data.get("truncated"):
                errors.append("Full test summary contains no identifiable test results.")
        except OSError as error:
            if data.get("truncated"):
                errors.append(f"Cannot inspect truncated test results: {error}")
    elif data.get("truncated"):
        errors.append("Truncated test results have no full summary path.")
    requested = expected.get("tests", [])
    if not isinstance(requested, list):
        errors.append("Expected tests must be an array of native test specifiers.")
        requested = []
    for test in requested:
        if not isinstance(test, dict) or not all(isinstance(test.get(key), str) and test[key] for key in ("targetName", "testIdentifier")):
            errors.append("Invalid requested test specifier.")
            continue
        matches = [entry for entry in entries if entry.get("targetName") == test["targetName"]
                   and isinstance(entry.get("identifier"), str)
                   and (entry["identifier"] == test["testIdentifier"] or entry["identifier"].startswith(test["testIdentifier"] + "/"))]
        if not matches or any(str(entry.get("state", "")).strip().lower() not in PASS_STATES for entry in matches):
            errors.append(f"Requested test was not confirmed successful: {test['targetName']}/{test['testIdentifier']}.")
    failures = [{"identifier": f"{entry.get('targetName', '')}/{entry.get('identifier', '')}",
                 "state": entry.get("state", "unknown"), "issues": entry.get("errorMessages", [])[:5]}
                for entry in entries if str(entry.get("state", "")).strip().lower() not in PASS_STATES]
    if failures:
        errors.append("Individual test results contain unsuccessful tests.")
    output.update(failures=failures[:20], failureCount=len(failures))
    try:
        path, summary = resolve_bundle(data.get("xcresultBundlePath"), started_at, expected["schemeName"],
                                       summary_reader, Path(derived_data), wait_seconds)
        output["diagnosticBundlePath"] = str(path)
        if (summary.get("result") != "Passed" or not count(summary.get("totalTestCount"))
                or summary["totalTestCount"] <= 0 or not count(summary.get("failedTests")) or summary["failedTests"] != 0
                or not count(summary.get("skippedTests")) or summary["skippedTests"] != 0):
            errors.append("Result bundle does not confirm a complete, successful test run.")
        if valid_counts and summary.get("totalTestCount") != counts["total"]:
            errors.append("Native and result-bundle test counts disagree.")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        errors.append(str(error))
    output["verified"] = not errors
    if output["verified"]:
        output["verifiedBundlePath"] = output["diagnosticBundlePath"]
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path, help="JSON receipt described in the xcode skill")
    parser.add_argument("--derived-data", type=Path, default=DEFAULT_DERIVED_DATA)
    parser.add_argument("--wait-seconds", type=float, default=30)
    args = parser.parse_args()
    if not math.isfinite(args.wait_seconds) or args.wait_seconds < 0:
        parser.error("--wait-seconds must be finite and nonnegative")
    try:
        result = verify_receipt(json.loads(args.receipt.read_text()), derived_data=args.derived_data, wait_seconds=args.wait_seconds)
    except (OSError, ValueError, TypeError, AttributeError) as error:
        result = {"verified": False, "verificationErrors": [str(error)], "failures": []}
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result["verified"] else 1


if __name__ == "__main__":
    sys.exit(main())
