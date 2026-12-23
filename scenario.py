"""Frozen synthetic consumer cases; expectations are independent of producer data."""
from frozen_client import ContractError, decode_reading
from wire import response

VERSION = "frozen-sensor-contract-v1"
SCENARIOS = (
    ("ordinary","DEMO-01","/v1/sensors/DEMO-01/latest",21.8),
    ("signed","DEMO-02","/v1/sensors/DEMO-02/latest",-12.5),
    ("zero","DEMO-03","/v1/sensors/DEMO-03/latest",0.0),
    ("minimum","DEMO-04","/v1/sensors/DEMO-04/latest",-50.0),
    ("maximum","DEMO-05","/v1/sensors/DEMO-05/latest",100.0),
)


def evaluate_matrix(variant, *, responses=None):
    rows = []
    for case_id,sensor_id,path,expected in SCENARIOS:
        observed = None
        if responses is not None and case_id not in responses:
            status, diagnostic = "missing", "no response provided for scenario"
        elif responses is not None and responses[case_id] is None:
            status, diagnostic = "invalid", "response must be canonical Base64"
        else:
            try:
                wire = response(path,variant) if responses is None else responses[case_id]
                observed = decode_reading(wire,expected_sensor=sensor_id)
            except (ContractError, OverflowError) as exc:
                status = "contract_rejected"
                diagnostic = str(exc) if isinstance(exc, ContractError) else "invalid HTTP response"
            else:
                status = "pass" if observed == expected else "semantic_drift"
                diagnostic = None if status == "pass" else "decoded value differs from frozen expectation"
        rows.append({"scenario":case_id,"sensor_id":sensor_id,"expected_celsius":expected,
                     "observed_celsius":observed,"status":status,"diagnostic":diagnostic})
    statuses = ("pass","contract_rejected","semantic_drift")
    if responses is not None:
        statuses += ("missing","invalid")
    counts = {status:sum(row["status"]==status for row in rows) for status in statuses}
    return {"fixture":VERSION,"variant":variant,"cases":len(rows),"status_counts":counts,
            "gate_passed":counts["pass"]==len(rows),"results":rows}
