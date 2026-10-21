"""Assemble measured final evidence without changing any acceptance threshold."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STAGE = ROOT.parent.parent


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf8"))


def write(name, value):
    with (ROOT / name).open("x", encoding="utf8") as stream:
        json.dump(value, stream, indent=2)


candidate = read("completion-session-final-manifest.json")
after = read("completion-session-final-after-manifest.json")
entry = read("completion-session-venv-entry-manifest.json")
assert candidate["source_hashes"] == after["source_hashes"]
assert entry["database_sha256"] == candidate["database_sha256"] == after["database_sha256"]
assert entry["models"] == candidate["models"] == after["models"]
assert entry["settings"] == candidate["settings"] == after["settings"]
assert entry["dependencies"] == candidate["dependencies"] == after["dependencies"]
commands = {}
for phase in ("regression", "browser", "live", "performance"):
    report = read(f"completion-session-final-{phase}/commands.json")
    assert report["complete"] and report["sources_unchanged"] and report["database_unchanged"]
    assert report["source_hashes"] == candidate["source_hashes"]
    assert all(row["exit_code"] == 0 and row["sources_unchanged"] for row in report["commands"])
    commands[phase] = [{k: row[k] for k in ("name", "exit_code", "seconds")} for row in report["commands"]]

regressions = {}
for name in ("focused", "full"):
    report = read(f"completion-session-final-regression/{name}.json")
    assert report["sources_unchanged"] and report["source_hashes"] == candidate["source_hashes"]
    assert report["successful"] and not report["failures"] and not report["errors"] and not report["skipped"]
    regressions[name] = {k: report[k] for k in ("tests", "failures", "errors", "skipped", "seconds")}

performance = []
documents = {}
for application in ("baseline", "candidate"):
    report = read(f"completion-session-final-performance/{application}.json")
    assert report["complete"] and report["sources_unchanged"]
    for row in report["rows"]:
        assert row["status"]["status"] == "completed" and not row["errors"]
        if row["case"] in documents:
            assert documents[row["case"]] == row["document_sha256"]
        documents[row["case"]] = row["document_sha256"]
        d = row["details"]
        performance.append({
            "application": application, "case": row["case"], "cache": row["cache_condition"],
            "total_seconds": row["seconds"], "first_released_ms": d.get("time_to_first_token_ms"),
            "preparation_ms": d.get("timings_ms", {}).get("document_preparation"),
            "verification_ms": d.get("timings_ms", {}).get("answer_verification"),
            "calls": d.get("model_call_count"), "call_breakdown": d.get("model_calls"),
            "tokens": d.get("model_token_usage"), "estimated_input_tokens": d.get("estimated_input_tokens"),
            "repair_attempts": d.get("claim_review", {}).get("repair_attempts"),
            "errors": row["errors"], "python_lifetime_peak_bytes": row["python_process_lifetime_peak_bytes"],
            "model_residency": row["model_residency"],
        })

defects = read("completion-session-defect-register.json")
for defect in defects["defects"]:
    if "final verification running" in defect["status"]:
        defect["status"] = defect["status"].replace(
            "final verification running", "final focused/full/browser/live verification passed within tested scope")
defects["closeout_evidence"] = "completion-session-final-validation.json"
write("completion-session-final-defect-register.json", defects)

result = {
    "version": 1,
    "source_hashes_unchanged": True, "source_count": len(candidate["source_hashes"]),
    "database_unchanged": True, "models_unchanged": True,
    "environment_settings_unchanged": True, "dependencies_unchanged": True,
    "regressions": regressions, "commands": commands, "matched_performance": performance,
    "performance_limits": "Two exposed cases per cache condition; no p95 or general speedup claim. Cold model residency only. Python lifetime peak and Ollama residency exclude GPU/OS peaks. Baseline separate preparation/verification timing unavailable.",
    "acceptance": {
        "engineering_regressions": "Passed",
        "automated_answer_quality": "Not Qualified",
        "experimental_planner": "Not Qualified",
        "general_human": "Pending",
        "real_pid_human": "Pending",
        "release_owner": "Pending",
        "remote_review": "Not Implemented",
    },
    "unperformed_security_probe": "Actual file symlink requires unavailable Windows privilege; recorded skipped. Directory-junction export rejection separately passed.",
    "documentation_sha256": {name: hashlib.sha256((STAGE / name).read_bytes()).hexdigest()
                             for name in ("STAGE9_COMPLETION_REPORT.md", "IMPLEMENTATION_STATUS.md")},
}
write("completion-session-final-validation.json", result)
print(json.dumps({"regressions": regressions, "acceptance": result["acceptance"]}, indent=2))
