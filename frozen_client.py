"""Frozen legacy consumer: reads one known endpoint, returns degrees Celsius."""
import http.client
import io
import json

# Kept independent of the server's route and contract declarations.
LEGACY_PATH = "/v1/sensors/DEMO-01/latest"
MAX_BODY = 4096


class ContractError(ValueError):
    pass


class WireSource:
    def __init__(self, wire):
        self.wire = wire

    def makefile(self, *_args, **_kwargs):
        return io.BytesIO(self.wire)


def decode_reading(wire, expected_sensor="DEMO-01"):
    with http.client.HTTPResponse(WireSource(wire)) as incoming:
        try:
            incoming.begin()
            if incoming.status != 200:
                raise ContractError("unexpected HTTP status")
            if incoming.headers.get_content_type() != "application/json":
                raise ContractError("unexpected media type")
            body = incoming.read(MAX_BODY+1)
            truncated = incoming.length not in (None,0)
        except http.client.HTTPException as exc:
            raise ContractError("invalid HTTP response") from exc
    if len(body)>MAX_BODY:
        raise ContractError("body exceeds limit")
    if truncated:
        raise ContractError("invalid HTTP response: truncated body")
    try:
        record = json.loads(body.decode("utf-8"))
    except (ValueError,RecursionError) as exc:
        raise ContractError("invalid JSON body") from exc
    if type(record) is not dict or record.get("sensor_id") != expected_sensor:
        raise ContractError("unexpected sensor or record")
    if type(record.get("reading")) is not int or not -50000 <= record["reading"] <= 100000:
        raise ContractError("reading must be an in-range integer")
    if record.get("unit") != "mC":
        raise ContractError("unexpected temperature unit")
    return record["reading"]/1000
