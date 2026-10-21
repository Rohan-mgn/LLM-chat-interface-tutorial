"""Reconstruct the prior candidate only when every byte hash matches entry.

Only isolated test artifacts are written. Never modifies the working source.
This is a verified reconstruction, not a claim of a pre-edit checkout copy.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STAGE = ROOT.parent.parent
manifest = json.loads((ROOT / "completion-quality2-entry-manifest.json").read_text())
target = STAGE / "tests/.artifacts/completion-quality2-baseline"


def replace(text, before, after):
    assert text.count(before) == 1, before[:100]
    return text.replace(before, after, 1)


def restore(name, text):
    if name == "RAG/evidence_contract.py":
        begin = text.index("def entity_ids(text):")
        end = text.index("def source_synthesis(", begin)
        text = text[:begin] + text[end:]
        text = replace(text, "maximum=10,require_relationship=False", "maximum=10")
        text = replace(text, "            if unrelated_identifier(question,sentence):continue\n"
                       "            if require_relationship and not explicit_question_subject(question,sentence):continue\n", "")
    elif name == "RAG/claim_gate.py":
        text = replace(text,
            "    from .evidence_contract import (claims, supported_by, packet, direct_fact, named_answer_supported,\n"
            "        source_synthesis, claim_status, unrelated_identifier, unavailable_statement)",
            "    from .evidence_contract import claims, supported_by, packet, direct_fact, named_answer_supported, source_synthesis, claim_status")
        text = replace(text,
            "        if unrelated_identifier(question,body):\n"
            "            record.update(reason='Statement concerns a different requested identifier',support='unresolved')\n"
            "            rejected.append(record);continue\n", "")
        text = replace(text, "    declined=any(unavailable_statement(r['text']) for r in rejected)\n", "")
        text = replace(text,
            "else 3,\n            require_relationship=declined and not debug.get('coverage_manifest'))",
            "else 3)")
        text = replace(text,
            '            output+=("\\n\\nI couldn\'t find evidence for the remaining requested detail in the supplied passages."\n'
            '                if declined else "\\n\\nI couldn\'t verify the remaining drafted claims against the selected sources.")',
            '            output+="\\n\\nI couldn\'t verify the remaining drafted claims against the selected sources."')
        text = replace(text,
            '        output="I couldn\'t find evidence for the requested detail in the supplied passages."',
            '        output="The selected sources do not establish a supported answer to this question."\n'
            '        if rejected:output+=" I couldn\'t verify the requested relationships or claims against those sources."')
        start = text.index("    complete_acquisition=debug.get('qa_context_coverage'")
        end = text.index("\n        gaps=", start)
        text = text[:start] + "    if not explicit_complete and (coverage.get('partial') or coverage.get('complete') is False):" + text[end:]
        text = replace(text,
            "        'rejected':rejected,'fallback':fallback,'abstained':not ledger and not competing,\n"
            "        'recovery_limited_by_abstention':declined and not bool(debug.get('coverage_manifest')),\n"
            "        'field_conflicts':competing,'independent_semantic_verification':False,",
            "        'rejected':rejected,'fallback':fallback,'field_conflicts':competing,'independent_semantic_verification':False,")
    elif name == "RAG/document_agent.py":
        start = text.index("        # A short selected document may answer a paraphrase")
        end = text.index('        missing=set(file_ids)-', start)
        text = text[:start] + text[end:]
    elif name == "main.py":
        text = replace(text,
            ' and not retrieval["debug"].get("claim_gate",{}).get("abstained")', "")
    elif name == "tests/evaluate_rag.py":
        start = text.index('                    "errors":[e.get("message") for e in events if e["type"]=="error"],')
        end = text.index('==response}', start) + len('==response}')
        text = text[:start] + '                    "errors":[e.get("message") for e in events if e["type"]=="error"]}' + text[end:]
    elif name == "tests/verify_completion.py":
        text = replace(text, "            '--pattern','check_rag.py','--pattern','check_answer_references.py',\n", "")
        text = replace(text, "    parser.add_argument('--baseline-path',type=Path,help='Verified isolated baseline snapshot for matched performance only.')\n", "")
        text = replace(text, "old=args.baseline_path.resolve() if args.baseline_path else STAGE/",
                       "old=STAGE/")
    return text


verified = {}
for name, expected in manifest["source_hashes"].items():
    name = name.replace("\\", "/")
    raw = (STAGE / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        restored = restore(name, raw.decode("utf8").replace("\r\n", "\n"))
        choices = [restored.encode("utf8"), restored.replace("\n", "\r\n").encode("utf8")]
        raw = next((data for data in choices if hashlib.sha256(data).hexdigest() == expected), None)
        if raw is None:
            raise ValueError("Cannot reconstruct exact entry bytes: " + name)
    verified[name] = raw

target.mkdir(parents=True, exist_ok=False)
for name, raw in verified.items():
    path = target / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
(target / "snapshot.json").write_text(json.dumps({
    "label": "Reconstructed previous candidate; all 157 source hashes match the immutable entry manifest",
    "entry_manifest_sha256": hashlib.sha256((ROOT / "completion-quality2-entry-manifest.json").read_bytes()).hexdigest(),
    "source_hashes": {name: hashlib.sha256(raw).hexdigest() for name, raw in verified.items()},
    "database_copied": False,
}, indent=2), encoding="utf8")
print("Verified isolated baseline:", len(verified), "matching files")
