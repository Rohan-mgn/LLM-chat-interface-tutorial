"""Matched exposed QA probes; run serially after other test workloads finish."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sys
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--application", type=Path, required=True)
parser.add_argument("--manifest", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
if args.output.exists():
    parser.error("Use a new immutable output path.")
app = args.application.resolve()
expected = json.loads(args.manifest.read_text())["source_hashes"]


def hashes():
    return {name: hashlib.sha256((app / name).read_bytes()).hexdigest() for name in expected}


assert hashes() == expected, "Application does not match its requested manifest"
sys.path.insert(0, str(app / "tests"))
sys.path.insert(0, str(app))
import check_rag as fixtures
from benchmark_completion import own_peak
import ollama

corpus = json.loads((app / "tests/evaluation_cases.json").read_text())
selections = {"museum_agreements": "museum_agreements-2", "long_chronicle": "long_chronicle-2"}
client = ollama.Client(timeout=30)
models = {m["model"]: m["digest"] for m in client.list()["models"]}
assert "llama3.2:3b" in models and "embeddinggemma:latest" in models
report = {
    "kind": "Matched exposed QA benchmark, two cases per cache state",
    "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "source_hashes": expected,
    "model_digests": {k: models[k] for k in ("llama3.2:3b", "embeddinggemma:latest")},
    "limits": "No p95: two cases per state. Cold means answering model unloaded, not flushed OS caches. Warm model is explicitly preloaded if the preceding zero-call answer left it unloaded. Real ingestion, prior comparison to establish the follow-up branch, and residency setup are outside the timed answer operation.",
    "memory_scope": "Python process lifetime peak including setup; Ollama residency is not GPU/OS peak",
    "rows": [], "complete": False,
}


def save():
    args.output.write_text(json.dumps(report, indent=2), encoding="utf8")


args.output.parent.mkdir(parents=True, exist_ok=True)
for family in corpus["families"]:
    if family["family"] not in selections:
        continue
    case = next(c for c in family["cases"] if c["id"] == selections[family["family"]])
    # Reuse the same scoped request twice, each in a fresh conversation/database.
    # The warm run is an immediate repeat; no other answering workload intervenes.
    for condition in ("cold", "warm"):
        fixture = fixtures.Checks()
        fixture.setUp()
        try:
            fixture.mock.stop()
            files = []
            for source in family["files"]:
                file = fixture.upload(source["name"], source["text"].encode(), source["mime"], ready=False)
                for _ in range(1200):
                    state = fixture.app.documents.row(fixture.cid, file["id"])
                    if state["state"] in ("ready", "failed"):
                        break
                    time.sleep(.1)
                if state["state"] != "ready":
                    raise RuntimeError("Isolated benchmark ingestion did not finish")
                files.append(file["id"])
            branch_setup = []
            if family['family'] == 'museum_agreements':
                earlier = family['cases'][0]['question']
                setup_events = fixture.send(earlier, use_files=True, file_ids=files)
                assert setup_events[-1]['status'] == 'completed'
                branch_setup.append({'question': earlier, 'answer': fixture.rows()[-1]['content'],
                                     'outside_request_timer': True})
            warm_primed = False
            if condition == "cold":
                client.generate(model="llama3.2:3b", keep_alive=0)
                if any(m["model"] == "llama3.2:3b" for m in client.ps()["models"]):
                    raise RuntimeError("Cold residency condition not established")
            elif not any(m["model"] == "llama3.2:3b" for m in client.ps()["models"]):
                client.generate(model="llama3.2:3b", keep_alive="5m")
                warm_primed = True
                if not any(m["model"] == "llama3.2:3b" for m in client.ps()["models"]):
                    raise RuntimeError("Warm residency condition not established")
            started = time.perf_counter()
            events = fixture.send(case["question"], use_files=True, file_ids=files)
            seconds = time.perf_counter() - started
            answer = fixture.rows()[-1]["content"]
            with closing(fixture.app.get_connection()) as db:
                trace = json.loads(db.execute("SELECT details FROM rag_runs ORDER BY message_id DESC LIMIT 1").fetchone()[0])
            report["rows"].append({
                "case": case["id"], "question": case["question"], "branch_setup": branch_setup, "cache": condition,
                "warm_model_preloaded_outside_timer": warm_primed,
                "document_sha256": [hashlib.sha256(f["text"].encode()).hexdigest() for f in family["files"]],
                "seconds": round(seconds, 3), "answer": answer, "trace": trace,
                "status": events[-1]["status"],
                "errors": [e for e in events if e["type"] == "error"],
                "released_equals_persisted": "".join(e.get("content", "") for e in events if e["type"] == "delta") == answer,
                "python_lifetime_peak_bytes": own_peak(),
                "model_residency": [{"model": m["model"], "bytes": m["size"], "vram_bytes": m["size_vram"]}
                                    for m in client.ps()["models"] if m["model"] == "llama3.2:3b"],
            })
            save()
            print(case["id"], condition, round(seconds, 3), events[-1]["status"], flush=True)
        finally:
            fixture.tearDown()
report.update(complete=True, sources_unchanged=hashes() == expected)
save()
client.close()
if not report["sources_unchanged"] or any(r["status"] != "completed" or r["errors"] or not r["released_equals_persisted"] for r in report["rows"]):
    raise SystemExit(1)
