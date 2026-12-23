import base64
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from frozen_client import ContractError, LEGACY_PATH, decode_reading
from wire import response


class ContractTest(unittest.TestCase):
    def test_legacy_client_reads_serialized_additive_response(self):
        original = response(LEGACY_PATH,"unchanged")
        additive = response(LEGACY_PATH,"additive")
        self.assertIn(b"\r\n\r\n", original)
        self.assertIn(b'"quality":"synthetic"',additive)
        self.assertEqual(decode_reading(original),21.8)
        self.assertEqual(decode_reading(additive),21.8)

    def test_truncation_and_route_regression(self):
        with self.assertRaisesRegex(ContractError,"invalid HTTP response"):
            decode_reading(response(LEGACY_PATH,"unchanged")[:-1])
        with self.assertRaisesRegex(ContractError,"unexpected HTTP status"):
            decode_reading(response("/v2/latest","unchanged"))

    def test_cli_fixture_and_gate(self):
        executable = [sys.executable,Path(__file__).with_name("cli.py")]
        def run(*args):
            return subprocess.run([*executable,*args],capture_output=True,text=True,timeout=5)
        proc = run()
        self.assertEqual(proc.returncode,0)
        self.assertEqual(proc.stdout,run().stdout)
        report = json.loads(proc.stdout)
        self.assertEqual((report["cases"],report["matches_fixture"],report["accepted"]),(7,7,2))
        cases = {
            "unchanged": (0,None),"additive": (0,None),
            "rename-field": (1,"reading must be an in-range integer"),
            "string-reading": (1,"reading must be an in-range integer"),
            "wrong-unit": (1,"unexpected temperature unit"),
            "wrong-media-type": (1,"unexpected media type"),
            "endpoint-moved": (1,"unexpected HTTP status"),
        }
        for variant,(code,error) in cases.items():
            with self.subTest(variant=variant):
                proc = run("--candidate",variant)
                self.assertEqual(proc.returncode,code)
                self.assertEqual(json.loads(proc.stdout)["diagnostic"],error)

    def test_matrix_cli_independent_values_and_failure_types(self):
        executable = [sys.executable,Path(__file__).with_name("cli.py"),"--matrix"]
        for variant, status, exit_code in (
            ("unchanged","pass",0),("additive","pass",0),("drift-reading","semantic_drift",1),
            ("rename-field","contract_rejected",1),("endpoint-moved","contract_rejected",1)
        ):
            with self.subTest(variant=variant):
                proc = subprocess.run([*executable,variant],capture_output=True,text=True,timeout=5)
                self.assertEqual(proc.returncode,exit_code)
                self.assertEqual(proc.stderr,"")
                report = json.loads(proc.stdout)
                self.assertEqual(report["fixture"],"frozen-sensor-contract-v1")
                self.assertEqual(report["gate_passed"],exit_code==0)
                self.assertEqual(sum(report["status_counts"].values()),5)
                self.assertEqual(report["status_counts"][status],5)
                self.assertEqual([r["expected_celsius"] for r in report["results"]],[21.8,-12.5,0,-50,100])
                if status == "semantic_drift":
                    self.assertEqual([r["observed_celsius"] for r in report["results"]],[22.8,-11.5,1,-49,99])
                if status == "contract_rejected":
                    self.assertTrue(all(r["observed_celsius"] is None for r in report["results"]))

    def test_cli_wire_export_import_and_fail_closed(self):
        command = [sys.executable,Path(__file__).with_name("cli.py")]
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name)/"not-echoed.json"
        def run(*args):
            return subprocess.run([*command,*args],capture_output=True,text=True,timeout=5)
        def load(data):
            path.write_text(data,encoding="utf-8")
            return run("--import-wire",path)
        for control,status,code in (("unchanged","pass",0),("additive","pass",0),("drift-reading","semantic_drift",1)):
            exported = run("--export-wire",control)
            self.assertEqual(exported.returncode,0)
            self.assertEqual(exported.stdout,run("--export-wire",control).stdout)
            pack = json.loads(exported.stdout)
            self.assertEqual(set(pack),{"version","fixture","responses"})
            self.assertEqual(len(pack["responses"]),5)
            observed = load(exported.stdout)
            self.assertEqual(observed.returncode,code)
            self.assertEqual(json.loads(observed.stdout)["status_counts"][status],5)

        pack["responses"] = {"ordinary":"%%%",'signed':base64.b64encode(b'not HTTP').decode("ascii"),"zero":[]}
        observed = load(json.dumps(pack))
        self.assertEqual(observed.returncode,1)
        self.assertEqual(json.loads(observed.stdout)["status_counts"],
                         {"pass":0,"contract_rejected":1,"semantic_drift":0,"missing":2,"invalid":2})
        for raw in (
            "{", " "*65537,
            json.dumps({**pack,"responses":{"unexpected-id":""}}),
            json.dumps({**pack,"responses":{"ordinary":base64.b64encode(b"x"*8193).decode("ascii")}}),
            json.dumps(pack).replace('"ordinary":', '"ordinary":"","ordinary":'),
            json.dumps({**pack,"version":"wrong"}),
        ):
            rejected = load(raw)
            self.assertEqual(rejected.returncode,2)
            self.assertEqual(rejected.stdout,"")
            self.assertNotIn("not-echoed",rejected.stderr)
            self.assertNotIn("unexpected-id",rejected.stderr)

    def test_strict_wire_errors_surface_via_import_cli(self):
        import tempfile

        def raw(body, length=None, headers=b""):
            size = str(len(body) if length is None else length).encode("ascii")
            return (b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "+
                    size+b"\r\n"+headers+b"\r\n"+body)

        base = b'{"sensor_id":"DEMO-01","reading":21800,"unit":"mC"}'
        cases = (
            (raw(base,headers=b"content-length: 48\r\n"),"duplicate fixture header"),
            (raw(base,headers=b"Content-Length: 10\r\n"),"duplicate fixture header"),
            (raw(base,len(base)+1),"body length differs"),
            (raw(base+b" ",len(base)),"body length differs"),
            (raw(base,headers=b"Transfer-Encoding: chunked\r\n"),"fixed Content-Length"),
            (raw(base).replace(b"\r\n",b"\n"),"invalid fixture framing"),
            (raw(base[:-1]+b',"reading":21800}'),"duplicate key"),
            (raw(base[:-1]+b',"extra":{"tag":1,"tag":2}}'),"duplicate key"),
            (raw(base[:-1]+b',"extra":NaN}'),"non-finite number"),
            (raw(base[:-1]+b',"extra":1e9999}'),"non-finite number"),
        )
        command = [sys.executable,Path(__file__).with_name("cli.py")]
        pack = json.loads(subprocess.check_output([*command,"--export-wire","unchanged"],text=True))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"fixture.json"
            for wire,diagnostic in cases:
                with self.subTest(diagnostic=diagnostic):
                    pack["responses"]["ordinary"] = base64.b64encode(wire).decode("ascii")
                    path.write_text(json.dumps(pack),encoding="utf-8")
                    run = subprocess.run([*command,"--import-wire",path],capture_output=True,text=True,timeout=5)
                    self.assertEqual(run.returncode,1)
                    row = json.loads(run.stdout)["results"][0]
                    self.assertEqual(row["status"],"contract_rejected")
                    self.assertIn(diagnostic,row["diagnostic"])


    def test_cli_comparison_regressions_and_untrusted_baseline(self):
        command = [sys.executable, Path(__file__).with_name("cli.py")]
        with tempfile.TemporaryDirectory() as directory:
            old = Path(directory) / "private-old.json"
            new = Path(directory) / "private-new.json"

            def export(variant):
                return json.loads(subprocess.check_output(
                    [*command, "--export-wire", variant], text=True))

            unchanged, additive, drift = map(export,
                                             ("unchanged", "additive", "drift-reading"))
            # One each of a missing, invalid, rejected and semantic-drift row.
            mixed = json.loads(json.dumps(additive))
            del mixed["responses"]["signed"]
            mixed["responses"]["zero"] = "%"
            mixed["responses"]["minimum"] = base64.b64encode(b"not HTTP").decode()
            mixed["responses"]["maximum"] = drift["responses"]["maximum"]

            for left, right, code, gate, transitions in (
                (unchanged, additive, 0, "compatible", (5, 0, 0, 0)),
                (unchanged, mixed, 1, "regression", (1, 4, 0, 0)),
                (mixed, unchanged, 2, "invalid_baseline", (1, 0, 4, 0)),
                (mixed, mixed, 2, "invalid_baseline", (1, 0, 0, 4)),
                (drift, additive, 2, "invalid_baseline", (0, 0, 5, 0)),
            ):
                with self.subTest(gate=gate, transitions=transitions):
                    old.write_text(json.dumps(left), encoding="utf-8")
                    new.write_text(json.dumps(right), encoding="utf-8")
                    run = subprocess.run([*command, "--compare-wire", old, new],
                                         capture_output=True, text=True, timeout=5)
                    self.assertEqual(run.returncode, code)
                    self.assertEqual(run.stderr, "")
                    report = json.loads(run.stdout)
                    self.assertEqual(report["release_gate"], gate)
                    self.assertEqual(tuple(report["transition_counts"].values()), transitions)
                    self.assertEqual(sum(transitions), report["cases"])
                    self.assertEqual(len(report["results"]), 5)
                    self.assertTrue(all(set(row) == {"scenario", "baseline_status",
                                                      "candidate_status", "transition"}
                                        for row in report["results"]))
                    if code == 1:
                        self.assertEqual([row["candidate_status"] for row in report["results"]],
                                         ["pass", "missing", "invalid",
                                          "contract_rejected", "semantic_drift"])
                    self.assertNotIn("private-old.json", run.stdout)
                    self.assertNotIn("private-new.json", run.stdout)
                    self.assertNotIn("responses", run.stdout)
                    repeat = subprocess.run([*command, "--compare-wire", old, new],
                                            capture_output=True, text=True, timeout=5)
                    self.assertEqual(run.stdout, repeat.stdout)
                    self.assertEqual(run.returncode, repeat.returncode)

            for path in (old, new):
                old.write_text(json.dumps(unchanged), encoding="utf-8")
                new.write_text(json.dumps(additive), encoding="utf-8")
                path.write_text("{", encoding="utf-8")
                run = subprocess.run([*command, "--compare-wire", old, new],
                                     capture_output=True, text=True, timeout=5)
                self.assertEqual(run.returncode, 2)
                self.assertEqual(run.stdout, "")
                self.assertNotIn(path.name, run.stderr)


if __name__ == "__main__":
    unittest.main()
