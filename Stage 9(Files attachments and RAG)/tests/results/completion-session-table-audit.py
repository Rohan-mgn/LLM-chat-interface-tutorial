"""Post-hoc exposed-cohort audit; not a new qualification threshold or holdout."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# Manual contracts transcribed from the eleven exposed questions, separately
# from the application interpreter and the pre-existing arithmetic grader.
# group, measure, aggregation, baseline, current, optional equality filter
CONTRACTS = {
    "period-percentage": ("Period", "Amount", "sum", "Q1", "Q2", None),
    "department-ranking": ("Department", "Spend", "sum", None, None, None),
    "zero-baseline": ("Period", "Amount", "sum", "Q1", "Q2", None),
    "filtered-comparison": ("Period", "Amount", "sum", "Q1", "Q2", ("Region", "East")),
    "missing-period": ("Period", "Amount", "sum", "Q1", "Q4", None),
    "monthly-decline": ("Month", "Sales", "sum", "March", "April", None),
    "tied-teams": ("Team", "Cost", "sum", None, None, None),
    "mean-comparison": ("Phase", "Score", "average", "Before", "After", None),
    "subset-renamed-fields": ("Month", "Units", "sum", "May", "June", ("Zone", "South")),
    "negative-baseline": ("Period", "Balance", "sum", "Start", "End", None),
    "incomplete-numeric-group": ("Month", "Revenue", "sum", "July", "August", None),
}
PHRASES = {
    "period-percentage": ["sum Amount: 100", "sum Amount: 125", "25.000000%"],
    "department-ranking": ["sum Spend: 100", "sum Spend: 50", "'Engineering'} = 100", "not their causes"],
    "zero-baseline": ["sum Amount: 0", "sum Amount: 40", "undefined (zero baseline)"],
    "filtered-comparison": ["sum Amount: 50", "sum Amount: 75", "50.000000%", "Region eq East"],
    "missing-period": ["Comparison unavailable: missing_group"],
    "monthly-decline": ["sum Sales: 80", "sum Sales: 60", "-25.000000%"],
    "tied-teams": ["Rank 1: {'Team': 'North'} = 30", "Rank 1: {'Team': 'South'} = 30"],
    "mean-comparison": ["average Score: 1.5", "average Score: 3", "100.000000%"],
    "subset-renamed-fields": ["sum Units: 20", "sum Units: 40", "100.000000%", "Zone eq South"],
    "negative-baseline": ["sum Balance: -40", "sum Balance: -20", "-50.000000%"],
    "incomplete-numeric-group": ["1 non-numeric", "Comparison unavailable: incomplete_numeric_values"],
}
rows = []
inputs = {}
for cohort in ("table-development", "table-historical-regression"):
    path = ROOT / "completion-session-final-live" / (cohort + ".json")
    inputs[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    report = json.loads(path.read_text())
    assert report["complete"]
    for row in report["rows"]:
        ident = row["case"]["id"]
        group, measure, op, baseline, current, eq = CONTRACTS[ident]
        expected = {
            "table": "CSV", "group_by": [group],
            "filters": [{"column": eq[0], "op": "eq", "value": eq[1]}] if eq else [],
            "aggregates": [{"column": measure, "op": op}],
            "comparisons": [{"aggregate": 0, "baseline": {group: baseline},
                             "current": {group: current}, "metrics": ["percent_change"]}] if baseline else [],
            "ranking": None if baseline else {"aggregate": 0, "direction": "descending", "limit": 1},
        }
        evidence = row.get("evidence", [])
        text = row["answer"].replace("\\", "")
        checks = {phrase: phrase in text for phrase in PHRASES[ident]}
        if baseline:
            checks["explicit baseline and current selection"] = (
                f"{{'{group}': '{baseline}'}} (baseline)" in text and
                f"{{'{group}': '{current}'}} (current)" in text)
        emitted = "".join(e.get("content", "") for e in row["events"] if e["type"] == "delta")
        rows.append({
            "id": ident, "cohort": cohort,
            "expected_arguments": expected,
            "arguments_match": len(evidence) == 1 and evidence[0]["arguments"] == expected,
            "existing_arithmetic_or_safe_unavailable_grader": row["passed"],
            "answer_statement_checks": checks,
            "answer_statement_checks_pass": all(checks.values()),
            "released_equals_persisted": emitted == row["answer"],
        })
result = {
    "kind": "Implementation-authored post-hoc audit of exposed table outputs",
    "limitations": "Exact argument and selected answer-statement checks, not full semantic entailment, independent human scores, or fresh holdout qualification.",
    "input_sha256": inputs, "rows": rows, "total": len(rows),
    "arguments_correct": sum(r["arguments_match"] for r in rows),
    "arithmetic_or_safe_unavailable_correct": sum(r["existing_arithmetic_or_safe_unavailable_grader"] for r in rows),
    "selected_answer_statements_correct": sum(r["answer_statement_checks_pass"] for r in rows),
    "released_equals_persisted": sum(r["released_equals_persisted"] for r in rows),
}
with (ROOT / "completion-session-final-table-audit.json").open("x", encoding="utf8") as stream:
    json.dump(result, stream, indent=2)
print(json.dumps({k: v for k, v in result.items() if k not in ("rows", "input_sha256")}, indent=2))
