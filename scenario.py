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


def evaluate_matrix(variant):
    rows = []
    for case_id,sensor_id,path,expected in SCENARIOS:
        observed = None
        try:
            observed = decode_reading(response(path,variant),expected_sensor=sensor_id)
        except ContractError as exc:
            status, diagnostic = "contract_rejected", str(exc)
        else:
            status = "pass" if observed == expected else "semantic_drift"
            diagnostic = None if status == "pass" else "decoded value differs from frozen expectation"
        rows.append({"scenario":case_id,"sensor_id":sensor_id,"expected_celsius":expected,
                     "observed_celsius":observed,"status":status,"diagnostic":diagnostic})
    counts = {status:sum(row["status"]==status for row in rows)
              for status in ("pass","contract_rejected","semantic_drift")}
    return {"fixture":VERSION,"variant":variant,"cases":len(rows),"status_counts":counts,
            "gate_passed":counts["pass"]==len(rows),"results":rows}
