"""Frozen legacy consumer: reads one known endpoint, returns degrees Celsius."""
import http.client
import io
import json
import math
import re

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


def frame_body(wire):
    """Check only our fixed-length, single-response HTTP/1.1 fixture subset."""
    if len(wire) > 8192:
        raise ContractError("invalid HTTP response: wire fixture exceeds limit")
    headers, separator, body = wire.partition(b"\r\n\r\n")
    lines = headers.split(b"\r\n")
    if not separator or not re.fullmatch(rb"HTTP/1\.1 [1-5][0-9]{2} [ -~]+",lines[0]):
        raise ContractError("invalid HTTP response: invalid fixture framing")
    fields = {}
    for line in lines[1:]:
        match = re.fullmatch(rb"([A-Za-z0-9-]+):([ -~]*)",line)
        if not match:
            raise ContractError("invalid HTTP response: invalid fixture header")
        key,value = match.groups()
        key = key.lower()
        if key in fields:
            raise ContractError("invalid HTTP response: duplicate fixture header")
        fields[key] = value.strip()
    length = fields.get(b"content-length",b"")
    if b"transfer-encoding" in fields or not re.fullmatch(rb"0|[1-9][0-9]{0,3}",length):
        raise ContractError("invalid HTTP response: expected one fixed Content-Length")
    size = int(length)
    if size > MAX_BODY:
        raise ContractError("body exceeds limit")
    if len(body) != size:
        raise ContractError("invalid HTTP response: body length differs from Content-Length")
    return body


def unique_object(pairs):
    data = {}
    for key,value in pairs:
        if key in data:
            raise ContractError("invalid JSON body: duplicate key")
        data[key] = value
    return data


def reject_constant(_token):
    raise ContractError("invalid JSON body: non-finite number")


def finite_float(token):
    value = float(token)
    if not math.isfinite(value):
        reject_constant(token)
    return value


def decode_reading(wire, expected_sensor="DEMO-01"):
    framed = frame_body(wire)
    with http.client.HTTPResponse(WireSource(wire)) as incoming:
        try:
            incoming.begin()
            if incoming.status != 200:
                raise ContractError("unexpected HTTP status")
            if incoming.headers.get_content_type() != "application/json":
                raise ContractError("unexpected media type")
            body = incoming.read(MAX_BODY+1)
        except http.client.HTTPException as exc:
            raise ContractError("invalid HTTP response") from exc
    if body != framed:
        raise ContractError("invalid HTTP response: inconsistent framing")
    try:
        record = json.loads(body.decode("utf-8"),object_pairs_hook=unique_object,
                            parse_constant=reject_constant,parse_float=finite_float)
    except ContractError:
        raise
    except (ValueError,RecursionError) as exc:
        raise ContractError("invalid JSON body") from exc
    if type(record) is not dict or record.get("sensor_id") != expected_sensor:
        raise ContractError("unexpected sensor or record")
    if type(record.get("reading")) is not int or not -50000 <= record["reading"] <= 100000:
        raise ContractError("reading must be an in-range integer")
    if record.get("unit") != "mC":
        raise ContractError("unexpected temperature unit")
    return record["reading"]/1000
