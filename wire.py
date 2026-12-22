"""Byte-level synthetic HTTP response producer; does not open sockets."""
import json

PATH = "/v1/sensors/DEMO-01/latest"
VARIANTS = ("unchanged","additive","rename-field","string-reading","wrong-unit",
            "wrong-media-type","endpoint-moved")
MATRIX_VARIANTS = VARIANTS+("drift-reading",)
READINGS = {"DEMO-01":21800,"DEMO-02":-12500,"DEMO-03":0,"DEMO-04":-50000,"DEMO-05":100000}
ROUTES = {f"/v1/sensors/{sensor}/latest":(sensor,reading) for sensor,reading in READINGS.items()}


def response(path, variant):
    if variant not in MATRIX_VARIANTS:
        raise ValueError("unknown response scenario")
    status, media_type = "200 OK", "application/json"
    sensor, reading = ROUTES.get(path,(None,None))
    payload = {"sensor_id":sensor,"reading":reading,"unit":"mC"}
    if sensor is None or variant == "endpoint-moved":
        status, payload = "404 Not Found", {"error":"not found"}
    elif variant == "additive":
        payload["quality"] = "synthetic"
    elif variant == "rename-field":
        payload["temperature_mc"] = payload.pop("reading")
    elif variant == "string-reading":
        payload["reading"] = str(payload["reading"])
    elif variant == "wrong-unit":
        payload["unit"] = "C"
    elif variant == "drift-reading":
        payload["reading"] += -1000 if reading == 100000 else 1000
    elif variant == "wrong-media-type":
        media_type = "text/plain"
    body = json.dumps(payload,separators=(",",":")).encode("utf-8")
    headers = (f"HTTP/1.1 {status}\r\nContent-Type: {media_type}\r\n"
               f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n").encode("ascii")
    return headers+body
