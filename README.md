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

### Gate five frozen sensor scenarios

```sh
python3 cli.py --matrix additive       # 5 pass; exit 0
python3 cli.py --matrix drift-reading  # 5 semantic drift; exit 1
python3 cli.py --matrix rename-field   # 5 contract rejected; exit 1
```

The `frozen-sensor-contract-v1` matrix checks five fixed routes and expected
Celsius values in a separate consumer fixture: ordinary, negative, zero, and
the inclusive minimum and maximum. The scenario oracle is not generated from
the wire producer. A valid-looking but altered reading is **semantic drift**
when decoding succeeds and the value disagrees with the frozen expectation;
this differs from a **contract rejection**, where parsing or validation fails.
The gate exits 0 only if all five scenarios pass. The original no-option and
`--candidate` modes keep their original behavior.

These readings are frozen synthetic examples. The result is a regression
check for those routes and values, not evidence about unseen sensors,
measurements, clients, interfaces or hardware.
