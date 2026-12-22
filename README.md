# API Contract Compatibility Lab

Assistant-authored, synthetic Python demonstration of one legacy temperature
client. No sensor, real endpoint, socket, secrets, dependencies, or user/team
code. Python 3.10+; standard library only.

```sh
python3 cli.py
python3 cli.py --candidate additive      # exit 0
python3 cli.py --candidate rename-field  # exit 1
python3 -m unittest -v
```

The producer serializes an HTTP/1.1 response with CRLF headers, byte length
and a UTF-8 JSON body. The CLI passes those bytes through Python's
`http.client.HTTPResponse` parser over an in-memory stream rather than
calling a real service. A frozen consumer requests its hard-coded legacy
route, requires status 200 and JSON media type, validates sensor/reading/unit,
and converts millidegrees to degrees Celsius. Extra JSON fields are ignored.
The gate requires the fixed reference reading to still be consumed as 21.8 °C.

The fixture independently labels seven expected outcomes: unchanged and
additive responses pass; a renamed field, stringified reading, unit change,
wrong media type, and moved endpoint fail. The default CLI succeeds when
all expected outcomes are observed, including expected rejections. The
single-candidate CLI exits 1 on a compatibility failure and emits a diagnostic.

Results speak only for the authored cases and this one client. This is not
a general HTTP validator, real transport test, formal compatibility proof,
or claim about other clients or schema changes.
