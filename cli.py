"""Evaluate synthetic serialized HTTP responses with a frozen client."""
import argparse
import json

from frozen_client import ContractError, LEGACY_PATH, decode_reading
from wire import MATRIX_VARIANTS, VARIANTS, response
from scenario import evaluate_matrix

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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--candidate",choices=VARIANTS,help="run one compatibility gate")
    modes.add_argument("--matrix",choices=MATRIX_VARIANTS,help="gate a candidate against all frozen v1 scenarios")
    args = parser.parse_args()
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
