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


if __name__ == "__main__":
    unittest.main()
