"""Byte-level synthetic HTTP response producer; does not open sockets."""
import json

PATH = "/v1/sensors/DEMO-01/latest"
VARIANTS = ("unchanged","additive","rename-field","string-reading","wrong-unit",
            "wrong-media-type","endpoint-moved")


def response(path, variant):
    if variant not in VARIANTS:
        raise ValueError("unknown response scenario")
    status, media_type = "200 OK", "application/json"
    payload = {"sensor_id":"DEMO-01","reading":21800,"unit":"mC"}
    if path != PATH or variant == "endpoint-moved":
        status, payload = "404 Not Found", {"error":"not found"}
    elif variant == "additive":
        payload["quality"] = "synthetic"
    elif variant == "rename-field":
        payload["temperature_mc"] = payload.pop("reading")
    elif variant == "string-reading":
        payload["reading"] = str(payload["reading"])
    elif variant == "wrong-unit":
        payload["unit"] = "C"
    elif variant == "wrong-media-type":
        media_type = "text/plain"
    body = json.dumps(payload,separators=(",",":")).encode("utf-8")
    headers = (f"HTTP/1.1 {status}\r\nContent-Type: {media_type}\r\n"
               f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n").encode("ascii")
    return headers+body
