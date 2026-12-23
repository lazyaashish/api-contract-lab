"""Evaluate synthetic serialized HTTP responses with a frozen client."""
import argparse
import json

from frozen_client import ContractError, LEGACY_PATH, decode_reading
from wire import MATRIX_VARIANTS, VARIANTS, response
from scenario import evaluate_matrix
from envelope import EXPORTS, EnvelopeError, export_envelope, import_envelope

# Hand-labeled outcomes, not computed from the decoder.
EXPECTED = {
    "unchanged": True, "additive": True, "rename-field": False,
    "string-reading": False, "wrong-unit": False, "wrong-media-type": False,
    "endpoint-moved": False,
}


def observe(variant):
    try:
        celsius = decode_reading(response(LEGACY_PATH,variant))
    except ContractError as exc:
        return {"variant":variant,"accepted":False,"celsius":None,"diagnostic":str(exc)}
    return {"variant":variant,"accepted":True,"celsius":celsius,"diagnostic":None}


def compare_fixtures(baseline, candidate):
    """Compare each fixed case against the same independent expectations.

    A failing baseline is not a trustworthy release reference; even an
    improved candidate cannot authorize a release against that baseline.
    """
    rows = []
    for old, new in zip(baseline["results"], candidate["results"]):
        before, after = old["status"], new["status"]
        if before == "pass":
            transition = "preserved" if after == "pass" else "regression"
        else:
            transition = "recovered" if after == "pass" else "still_failing"
        rows.append({"scenario": old["scenario"], "baseline_status": before,
                     "candidate_status": after, "transition": transition})
    counters = {name: sum(row["transition"] == name for row in rows)
                for name in ("preserved", "regression", "recovered", "still_failing")}
    outcome = ("invalid_baseline" if not baseline["gate_passed"] else
               "compatible" if candidate["gate_passed"] else "regression")
    return {"report_version": "synthetic-wire-comparison-v1",
            "fixture": baseline["fixture"], "cases": len(rows),
            "baseline_gate_passed": baseline["gate_passed"],
            "candidate_gate_passed": candidate["gate_passed"],
            "release_gate": outcome, "transition_counts": counters,
            "results": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--candidate",choices=VARIANTS,help="run one compatibility gate")
    modes.add_argument("--matrix",choices=MATRIX_VARIANTS,help="gate a candidate against all frozen v1 scenarios")
    modes.add_argument("--export-wire",choices=EXPORTS,
                       help="export a local synthetic response envelope (no expected values)")
    modes.add_argument("--import-wire",metavar="FILE",help="check a bounded synthetic response envelope")
    modes.add_argument("--compare-wire", nargs=2, metavar=("BASELINE", "CANDIDATE"),
                       help="compare two bounded local fixtures; require a passing baseline")
    args = parser.parse_args()
    if args.compare_wire is not None:
        try:
            baseline, candidate = (import_envelope(path) for path in args.compare_wire)
        except EnvelopeError as exc:
            parser.exit(2,"Envelope rejected: "+str(exc)+"\n")
        report = compare_fixtures(baseline, candidate)
        print(json.dumps(report, indent=2))
        return {"compatible": 0, "regression": 1, "invalid_baseline": 2}[report["release_gate"]]
    if args.export_wire:
        print(json.dumps(export_envelope(args.export_wire),indent=2))
        return 0
    if args.import_wire is not None:
        try:
            result = import_envelope(args.import_wire)
        except EnvelopeError as exc:
            parser.exit(2,"Envelope rejected: "+str(exc)+"\n")
        print(json.dumps(result,indent=2))
        return 0 if result["gate_passed"] else 1
    if args.matrix:
        result = evaluate_matrix(args.matrix)
        print(json.dumps(result,indent=2))
        return 0 if result["gate_passed"] else 1
    if args.candidate:
        result = observe(args.candidate)
        print(json.dumps(result,indent=2))
        return 0 if result["accepted"] and result["celsius"] == 21.8 else 1

    rows = []
    for variant,expected in EXPECTED.items():
        result = observe(variant)
        rows.append({**result,"expected_acceptance":expected,"matches_fixture":
                     result["accepted"] == expected and (not expected or result["celsius"] == 21.8)})
    report = {"fixture":"fictional telemetry response v1","cases":len(rows),
              "matches_fixture":sum(row["matches_fixture"] for row in rows),
              "accepted":sum(row["accepted"] for row in rows),"results":rows}
    print(json.dumps(report,indent=2))
    return 0 if report["matches_fixture"] == report["cases"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
