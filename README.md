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

### Import or export a local synthetic wire fixture

```sh
python3 cli.py --export-wire unchanged > baseline.json
python3 cli.py --import-wire baseline.json
python3 cli.py --export-wire additive > additive.json
python3 cli.py --import-wire additive.json
python3 cli.py --export-wire drift-reading > drift.json
python3 cli.py --import-wire drift.json  # exits 1
```

The envelope contains `version` (`synthetic-http-wire-v1`), `fixture`
(`frozen-sensor-contract-v1`), and a `responses` object mapping the five
fixed scenario names to canonical standard Base64 of the serialized HTTP
bytes. Expected readings are not imported; the evaluator uses its frozen
local oracle and the same client as the built-in matrix.

Input must be a regular UTF-8 JSON file of at most 64 KiB and each decoded
response must be at most 8 KiB. Wrong envelope schema/version, duplicate
JSON keys, unknown scenario IDs, and oversized rows fail the whole file
with exit 2 and a generic error. A missing case, non-Base64 row, client
rejection or semantic drift leaves all five scenarios in the report but
fails the gate with exit 1. Exit 0 means all five passed. Reports omit
response bytes and filenames. Use only local fictional fixtures: never
capture real endpoints, network traffic, private data or hardware readings.

### Exact framing for the offline fixture subset

The assistant-authored client validates one fixed-length HTTP/1.1 response
before invoking the standard parser. It requires CRLF lines, distinct header
names (case-insensitively), exactly one canonical decimal Content-Length,
no Transfer-Encoding, and an exact byte count with no trailing bytes. The
wire and body caps are 8 KiB and 4 KiB respectively. JSON rejects duplicate
object keys at every depth and non-finite numbers, including parsed
floating-point overflow. Other valid additive fields remain compatible.

These are deliberately narrow constraints for synthetic fixtures, not a
general HTTP parser, proxy/server security check, or an assertion that
otherwise valid HTTP outside this subset is malformed.

### Compare two local fixtures before release

```sh
python3 cli.py --export-wire unchanged > baseline.json
python3 cli.py --export-wire additive > candidate.json
python3 cli.py --compare-wire baseline.json candidate.json  # exit 0
python3 cli.py --export-wire drift-reading > drift.json
python3 cli.py --compare-wire baseline.json drift.json      # exit 1
python3 cli.py --compare-wire drift.json candidate.json     # exit 2
```

Both fixtures are checked independently against the unchanged, five-case
oracle. The versioned comparison report labels each case as preserved,
regression, recovered, or still failing. Statuses differentiate semantic
drift from invalid/missing responses and contract rejections. A clean
baseline is required; a passing candidate cannot approve a release against
an already failing baseline (exit 2, `invalid_baseline`). Malformed whole
envelopes also exit 2, with no comparison report. Exit 0 requires both
gates to pass; exit 1 means a valid baseline and at least one failing
candidate case.

This deterministic report contains case IDs and statuses, not raw bytes,
readings, filenames or paths. It compares only frozen fictional cases and
is not an estimate of actual production reliability or client coverage.
