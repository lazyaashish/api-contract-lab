"""Bounded offline wire-response exchange for the five fictional fixture cases."""
import base64
import binascii
import json
import os
import stat

from scenario import SCENARIOS, VERSION, evaluate_matrix
from wire import response

ENVELOPE_VERSION = "synthetic-http-wire-v1"
MAX_FILE_BYTES = 65536
MAX_WIRE_BYTES = 8192
MAX_BASE64_LENGTH = ((MAX_WIRE_BYTES+2)//3)*4
EXPORTS = ("unchanged","additive","drift-reading")


class EnvelopeError(ValueError):
    pass


def _object(pairs):
    obj = {}
    for key,value in pairs:
        if key in obj:
            raise EnvelopeError("duplicate JSON key")
        obj[key] = value
    return obj


def _constant(_):
    raise EnvelopeError("non-JSON number")


def export_envelope(variant):
    if variant not in EXPORTS:
        raise EnvelopeError("unsupported export variant")
    return {"version":ENVELOPE_VERSION,"fixture":VERSION,"responses":{
        case_id:base64.b64encode(response(path,variant)).decode("ascii")
        for case_id,_,path,_ in SCENARIOS}}


def import_envelope(path):
    try:
        with open(path,"rb",opener=lambda name,flags: os.open(name,flags | getattr(os,"O_NONBLOCK",0))) as file:
            if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
                raise EnvelopeError("input must be a regular local file")
            payload = file.read(MAX_FILE_BYTES+1)
    except OSError:
        raise EnvelopeError("candidate file could not be read") from None
    if len(payload)>MAX_FILE_BYTES:
        raise EnvelopeError("candidate file exceeds byte limit")
    try:
        data = json.loads(payload.decode("utf-8"),object_pairs_hook=_object,parse_constant=_constant)
    except EnvelopeError:
        raise
    except (ValueError,RecursionError):
        raise EnvelopeError("malformed candidate JSON") from None
    if (type(data) is not dict or set(data) != {"version","fixture","responses"}
            or data["version"] != ENVELOPE_VERSION or data["fixture"] != VERSION
            or type(data["responses"]) is not dict):
        raise EnvelopeError("invalid envelope schema or version")
    records = data["responses"]
    if set(records) - {case[0] for case in SCENARIOS}:
        raise EnvelopeError("candidate contains unknown scenario ID")
    decoded = {}
    for key,value in records.items():
        if type(value) is not str:
            decoded[key] = None
            continue
        if len(value)>MAX_BASE64_LENGTH:
            raise EnvelopeError("response row exceeds byte limit")
        try:
            wire = base64.b64decode(value,validate=True)
        except (ValueError,binascii.Error):
            decoded[key] = None
            continue
        if len(wire)>MAX_WIRE_BYTES:
            raise EnvelopeError("response row exceeds byte limit")
        decoded[key] = wire if base64.b64encode(wire).decode("ascii") == value else None
    return evaluate_matrix("imported",responses=decoded)
