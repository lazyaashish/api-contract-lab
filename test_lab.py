import json
from pathlib import Path
import subprocess
import sys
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


if __name__ == "__main__":
    unittest.main()
