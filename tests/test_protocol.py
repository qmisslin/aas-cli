import json
import os
import subprocess
import unittest


class ProtocolTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.executable = os.environ.get("AAS_CLI_EXECUTABLE")

        if not cls.executable:
            raise RuntimeError("AAS_CLI_EXECUTABLE is not defined")

    def execute(self, lines):
        payload = "\n".join(lines) + "\n"

        process = subprocess.run(
            [self.executable],
            input=payload,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=10,
            check=False
        )

        self.assertEqual(process.returncode, 0)

        return [
            json.loads(line)
            for line in process.stdout.splitlines()
        ]

    def request(self, request_id, command, params=None):
        return json.dumps({
            "id": request_id,
            "command": command,
            "params": {} if params is None else params
        })

    def test_help(self):
        responses = self.execute([
            self.request("1", "help"),
            self.request("2", "exit")
        ])

        self.assertEqual(len(responses), 2)
        self.assertTrue(responses[0]["ok"])
        self.assertEqual(responses[0]["id"], "1")
        self.assertIn("commands", responses[0]["result"])

    def test_exit(self):
        responses = self.execute([
            self.request("1", "exit")
        ])

        self.assertEqual(responses, [{
            "id": "1",
            "ok": True,
            "result": {}
        }])

    def test_unknown_command(self):
        responses = self.execute([
            self.request("1", "unknownCommand"),
            self.request("2", "exit")
        ])

        self.assertFalse(responses[0]["ok"])
        self.assertEqual(
            responses[0]["error"]["code"],
            "UNKNOWN_COMMAND"
        )

    def test_invalid_json(self):
        responses = self.execute([
            "{invalid",
            self.request("2", "exit")
        ])

        self.assertFalse(responses[0]["ok"])
        self.assertIsNone(responses[0]["id"])
        self.assertEqual(
            responses[0]["error"]["code"],
            "INVALID_JSON"
        )

    def test_invalid_parameters(self):
        responses = self.execute([
            self.request("1", "help", {"unknown": True}),
            self.request("2", "exit")
        ])

        self.assertFalse(responses[0]["ok"])
        self.assertEqual(
            responses[0]["error"]["code"],
            "INVALID_PARAMETERS"
        )

    def test_missing_params(self):
        responses = self.execute([
            json.dumps({
                "id": "1",
                "command": "help"
            }),
            self.request("2", "exit")
        ])

        self.assertFalse(responses[0]["ok"])
        self.assertEqual(responses[0]["id"], "1")

    def test_unknown_request_field(self):
        responses = self.execute([
            json.dumps({
                "id": "1",
                "command": "help",
                "params": {},
                "debug": True
            }),
            self.request("2", "exit")
        ])

        self.assertFalse(responses[0]["ok"])
        self.assertEqual(
            responses[0]["error"]["code"],
            "INVALID_PARAMETERS"
        )

    def test_error_recovery(self):
        responses = self.execute([
            "{invalid",
            self.request("2", "unknownCommand"),
            self.request("3", "help"),
            self.request("4", "exit")
        ])

        self.assertEqual(len(responses), 4)
        self.assertFalse(responses[0]["ok"])
        self.assertFalse(responses[1]["ok"])
        self.assertTrue(responses[2]["ok"])
        self.assertTrue(responses[3]["ok"])

    def test_empty_lines(self):
        responses = self.execute([
            "",
            "   ",
            self.request("1", "exit")
        ])

        self.assertEqual(len(responses), 1)
        self.assertTrue(responses[0]["ok"])


if __name__ == "__main__":
    unittest.main()
