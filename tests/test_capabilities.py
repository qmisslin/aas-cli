import json
import os
import subprocess
import unittest


class CapabilitiesTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.executable = os.environ["AAS_CLI_EXECUTABLE"]

    def execute(self, command, params=None):
        requests = [
            {
                "id": "1",
                "command": command,
                "params": {} if params is None else params
            },
            {
                "id": "2",
                "command": "exit",
                "params": {}
            }
        ]

        payload = "\n".join(
            json.dumps(request) for request in requests
        ) + "\n"

        process = subprocess.run(
            [self.executable],
            input=payload,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=10,
            check=False
        )

        self.assertEqual(
            process.returncode,
            0,
            process.stderr
        )

        responses = [
            json.loads(line)
            for line in process.stdout.splitlines()
        ]

        self.assertEqual(len(responses), 2)
        self.assertTrue(responses[1]["ok"])

        return responses[0]

    def test_get_capabilities(self):
        response = self.execute("getCapabilities")

        self.assertTrue(response["ok"])
        self.assertEqual(response["id"], "1")

        result = response["result"]

        self.assertEqual(result["name"], "aas-cli")
        self.assertEqual(result["version"], "0.1.0")
        self.assertEqual(result["protocolVersion"], "1.0.0")
        self.assertEqual(result["profileVersion"], "1.0.0")
        self.assertEqual(result["aasMetamodelVersion"], "3.1")
        self.assertEqual(result["formats"], ["JSON"])
        self.assertTrue(result["persistent"])
        self.assertTrue(result["singleSession"])

    def test_unimplemented_capabilities(self):
        result = self.execute(
            "getCapabilities"
        )["result"]

        self.assertFalse(result["resourceVersioning"])
        self.assertFalse(result["provenance"])
        self.assertEqual(
            result["fileIntegrityAlgorithms"],
            []
        )

    def test_invalid_capabilities_parameters(self):
        response = self.execute(
            "getCapabilities",
            {"unknown": True}
        )

        self.assertFalse(response["ok"])
        self.assertEqual(
            response["error"]["code"],
            "INVALID_PARAMETERS"
        )

    def test_help_contains_capabilities(self):
        response = self.execute("help")

        self.assertTrue(response["ok"])

        commands = [
            command["command"]
            for command in response["result"]["commands"]
        ]

        self.assertIn("getCapabilities", commands)
        self.assertEqual(
            commands,
            sorted(commands)
        )

    def test_exit_discard_changes(self):
        request = {
            "id": "1",
            "command": "exit",
            "params": {
                "discardChanges": True
            }
        }

        process = subprocess.run(
            [self.executable],
            input=json.dumps(request) + "\n",
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=10,
            check=False
        )

        self.assertEqual(process.returncode, 0)
        self.assertEqual(
            json.loads(process.stdout),
            {
                "id": "1",
                "ok": True,
                "result": {}
            }
        )

    def test_invalid_exit_discard_changes(self):
        response = self.execute(
            "exit",
            {"discardChanges": "true"}
        )

        self.assertFalse(response["ok"])
        self.assertEqual(
            response["error"]["code"],
            "INVALID_PARAMETERS"
        )


if __name__ == "__main__":
    unittest.main()