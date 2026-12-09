import json
import os
import subprocess
import unittest


class CapabilitiesTests(unittest.TestCase):

    EXPECTED_COMMANDS = {
        "create": (
            ["path", "name"],
            ["description", "discardChanges"]
        ),
        "exit": (
            [],
            ["discardChanges"]
        ),
        "getCapabilities": (
            [],
            []
        ),
        "help": (
            [],
            []
        ),
        "load": (
            ["path"],
            ["discardChanges"]
        ),
        "projectGet": (
            [],
            []
        ),
        "projectUpdate": (
            [],
            ["name", "description"]
        ),
        "provenanceGetAncestors": (
            ["id"],
            ["recursive"]
        ),
        "provenanceGetDescendants": (
            ["id"],
            ["recursive"]
        ),
        "provenanceGetOutdated": (
            [],
            ["sceneId"]
        ),
        "relationshipCreate": (
            ["sourceId", "targetId", "type"],
            []
        ),
        "relationshipDelete": (
            ["id"],
            []
        ),
        "relationshipGet": (
            ["id"],
            []
        ),
        "relationshipGetAll": (
            [],
            ["sourceId", "targetId"]
        ),
        "relationshipUpdate": (
            ["id"],
            ["targetId", "type"]
        ),
        "resourceCreate": (
            ["sceneId", "name", "type"],
            ["description"]
        ),
        "resourceDelete": (
            ["id"],
            []
        ),
        "resourceGet": (
            ["id"],
            []
        ),
        "resourceGetAll": (
            [],
            ["sceneId"]
        ),
        "resourceUpdate": (
            ["id"],
            ["name", "description"]
        ),
        "resourceVerify": (
            ["id"],
            ["versionId"]
        ),
        "resourceVerifyAll": (
            [],
            ["sceneId"]
        ),
        "save": (
            ["path"],
            ["overwrite"]
        ),
        "sceneCreate": (
            ["name"],
            ["description"]
        ),
        "sceneDelete": (
            ["id"],
            []
        ),
        "sceneGet": (
            ["id"],
            []
        ),
        "sceneGetAll": (
            [],
            []
        ),
        "sceneUpdate": (
            ["id"],
            ["name", "description"]
        ),
        "validate": (
            [],
            []
        ),
        "versionActivate": (
            ["id"],
            []
        ),
        "versionCreate": (
            ["resourceId", "files"],
            ["description", "createdBy"]
        ),
        "versionGet": (
            ["id"],
            []
        ),
        "versionGetAll": (
            ["resourceId"],
            []
        )
    }

    EXPECTED_CAPABILITIES = {
        "name": "aas-cli",
        "version": "0.1.0",
        "protocolVersion": "1.0.0",
        "profileVersion": "1.0.0",
        "aasMetamodelVersion": "3.1",
        "formats": ["JSON"],
        "persistent": True,
        "singleSession": True,
        "resourceVersioning": True,
        "provenance": True,
        "fileIntegrityAlgorithms": ["SHA-256"]
    }

    @classmethod
    def setUpClass(cls):
        cls.executable = os.environ.get("AAS_CLI_EXECUTABLE")

        if not cls.executable:
            raise RuntimeError(
                "AAS_CLI_EXECUTABLE is not defined"
            )

    # Protocol helpers

    def execute_requests(self, requests):
        payload = "\n".join(
            json.dumps(request, ensure_ascii=False)
            for request in requests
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

        self.assertEqual(
            len(responses),
            len(requests),
            process.stdout
        )

        for request, response in zip(requests, responses):
            self.assertIsInstance(response, dict)

            self.assertEqual(
                response["id"],
                request["id"]
            )

            self.assertIsInstance(
                response["ok"],
                bool
            )

            if response["ok"]:
                self.assertEqual(
                    set(response),
                    {"id", "ok", "result"}
                )
            else:
                self.assertEqual(
                    set(response),
                    {"id", "ok", "error"}
                )

                self.assertEqual(
                    set(response["error"]),
                    {"code", "message", "details"}
                )

                self.assertIsInstance(
                    response["error"]["details"],
                    dict
                )

        return responses

    def request(self, request_id, command, params=None):
        return {
            "id": request_id,
            "command": command,
            "params": {} if params is None else params
        }

    def execute(self, command, params=None):
        responses = self.execute_requests([
            self.request("1", command, params),
            self.request("2", "exit")
        ])

        self.assertEqual(
            responses[1],
            {
                "id": "2",
                "ok": True,
                "result": {}
            }
        )

        return responses[0]

    def assert_protocol_error(self, response, code):
        self.assertIs(response["ok"], False)

        self.assertEqual(
            response["error"]["code"],
            code
        )

        self.assertIsInstance(
            response["error"]["message"],
            str
        )

        self.assertTrue(
            response["error"]["message"]
        )

        self.assertIsInstance(
            response["error"]["details"],
            dict
        )

    # Capability tests

    def test_get_capabilities(self):
        response = self.execute("getCapabilities")

        self.assertIs(response["ok"], True)

        self.assertEqual(
            response["result"],
            self.EXPECTED_CAPABILITIES
        )

    def test_capability_field_types(self):
        result = self.execute(
            "getCapabilities"
        )["result"]

        string_fields = [
            "name",
            "version",
            "protocolVersion",
            "profileVersion",
            "aasMetamodelVersion"
        ]

        boolean_fields = [
            "persistent",
            "singleSession",
            "resourceVersioning",
            "provenance"
        ]

        array_fields = [
            "formats",
            "fileIntegrityAlgorithms"
        ]

        for field in string_fields:
            with self.subTest(field=field):
                self.assertIsInstance(
                    result[field],
                    str
                )

                self.assertTrue(result[field])

        for field in boolean_fields:
            with self.subTest(field=field):
                self.assertIsInstance(
                    result[field],
                    bool
                )

        for field in array_fields:
            with self.subTest(field=field):
                self.assertIsInstance(
                    result[field],
                    list
                )

                self.assertTrue(result[field])

                for value in result[field]:
                    self.assertIsInstance(value, str)
                    self.assertTrue(value)

    def test_implemented_capabilities(self):
        result = self.execute(
            "getCapabilities"
        )["result"]

        self.assertIs(
            result["resourceVersioning"],
            True
        )

        self.assertIs(
            result["provenance"],
            True
        )

        self.assertEqual(
            result["fileIntegrityAlgorithms"],
            ["SHA-256"]
        )

    def test_supported_formats(self):
        result = self.execute(
            "getCapabilities"
        )["result"]

        self.assertEqual(
            result["formats"],
            ["JSON"]
        )

        self.assertNotIn(
            "AASX",
            result["formats"]
        )

        self.assertNotIn(
            "XML",
            result["formats"]
        )

    def test_persistent_single_session(self):
        result = self.execute(
            "getCapabilities"
        )["result"]

        self.assertIs(
            result["persistent"],
            True
        )

        self.assertIs(
            result["singleSession"],
            True
        )

    def test_invalid_capabilities_parameters(self):
        invalid_parameters = [
            {"unknown": True},
            {"version": "0.1.0"},
            {"format": "JSON"},
            {"verbose": True},
            {"id": "1"},
            {"discardChanges": False}
        ]

        for params in invalid_parameters:
            with self.subTest(params=params):
                response = self.execute(
                    "getCapabilities",
                    params
                )

                self.assert_protocol_error(
                    response,
                    "INVALID_PARAMETERS"
                )

    # Help tests

    def test_help_result_structure(self):
        response = self.execute("help")

        self.assertIs(response["ok"], True)

        result = response["result"]

        self.assertIsInstance(
            result,
            dict
        )

        self.assertEqual(
            set(result),
            {"commands"}
        )

        self.assertIsInstance(
            result["commands"],
            list
        )

    def test_help_command_count(self):
        commands = self.execute(
            "help"
        )["result"]["commands"]

        self.assertEqual(
            len(commands),
            33
        )

        names = [
            command["command"]
            for command in commands
        ]

        self.assertEqual(
            len(set(names)),
            33
        )

    def test_help_contains_all_commands(self):
        commands = self.execute(
            "help"
        )["result"]["commands"]

        names = {
            command["command"]
            for command in commands
        }

        self.assertEqual(
            names,
            set(self.EXPECTED_COMMANDS)
        )

    def test_help_command_ordering(self):
        commands = self.execute(
            "help"
        )["result"]["commands"]

        names = [
            command["command"]
            for command in commands
        ]

        self.assertEqual(
            names,
            sorted(names)
        )

    def test_help_command_structure(self):
        commands = self.execute(
            "help"
        )["result"]["commands"]

        expected_fields = {
            "command",
            "description",
            "requiredParams",
            "optionalParams"
        }

        for command in commands:
            with self.subTest(command=command):
                self.assertIsInstance(
                    command,
                    dict
                )

                self.assertEqual(
                    set(command),
                    expected_fields
                )

                self.assertIsInstance(
                    command["command"],
                    str
                )

                self.assertTrue(
                    command["command"]
                )

                self.assertIsInstance(
                    command["description"],
                    str
                )

                self.assertTrue(
                    command["description"].strip()
                )

                self.assertIsInstance(
                    command["requiredParams"],
                    list
                )

                self.assertIsInstance(
                    command["optionalParams"],
                    list
                )

    def test_help_command_parameters(self):
        commands = self.execute(
            "help"
        )["result"]["commands"]

        for command in commands:
            name = command["command"]

            with self.subTest(command=name):
                self.assertIn(
                    name,
                    self.EXPECTED_COMMANDS
                )

                expected_required, expected_optional = (
                    self.EXPECTED_COMMANDS[name]
                )

                self.assertCountEqual(
                    command["requiredParams"],
                    expected_required
                )

                self.assertCountEqual(
                    command["optionalParams"],
                    expected_optional
                )

    def test_help_parameter_uniqueness(self):
        commands = self.execute(
            "help"
        )["result"]["commands"]

        for command in commands:
            name = command["command"]

            with self.subTest(command=name):
                required = command["requiredParams"]
                optional = command["optionalParams"]

                for parameter in required + optional:
                    self.assertIsInstance(
                        parameter,
                        str
                    )

                    self.assertTrue(parameter)

                self.assertEqual(
                    len(required),
                    len(set(required))
                )

                self.assertEqual(
                    len(optional),
                    len(set(optional))
                )

                self.assertTrue(
                    set(required).isdisjoint(
                        set(optional)
                    )
                )

    def test_invalid_help_parameters(self):
        invalid_parameters = [
            {"unknown": True},
            {"command": "create"},
            {"verbose": True},
            {"id": "1"},
            {"format": "JSON"}
        ]

        for params in invalid_parameters:
            with self.subTest(params=params):
                response = self.execute(
                    "help",
                    params
                )

                self.assert_protocol_error(
                    response,
                    "INVALID_PARAMETERS"
                )

    # Session-independent command tests

    def test_help_without_loaded_project(self):
        responses = self.execute_requests([
            self.request("1", "projectGet"),
            self.request("2", "help"),
            self.request("3", "exit")
        ])

        self.assert_protocol_error(
            responses[0],
            "NO_MODEL_LOADED"
        )

        self.assertIs(
            responses[1]["ok"],
            True
        )

        self.assertEqual(
            len(responses[1]["result"]["commands"]),
            33
        )

        self.assertIs(
            responses[2]["ok"],
            True
        )

    def test_capabilities_without_loaded_project(self):
        responses = self.execute_requests([
            self.request("1", "projectGet"),
            self.request("2", "getCapabilities"),
            self.request("3", "exit")
        ])

        self.assert_protocol_error(
            responses[0],
            "NO_MODEL_LOADED"
        )

        self.assertIs(
            responses[1]["ok"],
            True
        )

        self.assertEqual(
            responses[1]["result"],
            self.EXPECTED_CAPABILITIES
        )

        self.assertIs(
            responses[2]["ok"],
            True
        )

    def test_repeated_help_is_deterministic(self):
        responses = self.execute_requests([
            self.request("1", "help"),
            self.request("2", "help"),
            self.request("3", "help"),
            self.request("4", "exit")
        ])

        for response in responses:
            self.assertIs(
                response["ok"],
                True
            )

        self.assertEqual(
            responses[0]["result"],
            responses[1]["result"]
        )

        self.assertEqual(
            responses[1]["result"],
            responses[2]["result"]
        )

    def test_repeated_capabilities_are_deterministic(self):
        responses = self.execute_requests([
            self.request("1", "getCapabilities"),
            self.request("2", "getCapabilities"),
            self.request("3", "getCapabilities"),
            self.request("4", "exit")
        ])

        for response in responses:
            self.assertIs(
                response["ok"],
                True
            )

        self.assertEqual(
            responses[0]["result"],
            responses[1]["result"]
        )

        self.assertEqual(
            responses[1]["result"],
            responses[2]["result"]
        )

    # Exit parameter tests

    def test_exit_without_parameters(self):
        responses = self.execute_requests([
            self.request("1", "exit")
        ])

        self.assertEqual(
            responses,
            [{
                "id": "1",
                "ok": True,
                "result": {}
            }]
        )

    def test_exit_discard_changes(self):
        for discard_changes in [True, False]:
            with self.subTest(
                discardChanges=discard_changes
            ):
                responses = self.execute_requests([
                    self.request(
                        "1",
                        "exit",
                        {
                            "discardChanges": discard_changes
                        }
                    )
                ])

                self.assertEqual(
                    responses,
                    [{
                        "id": "1",
                        "ok": True,
                        "result": {}
                    }]
                )

    def test_invalid_exit_discard_changes(self):
        invalid_values = [
            "true",
            "false",
            "",
            0,
            1,
            -1,
            None,
            [],
            {}
        ]

        for value in invalid_values:
            with self.subTest(value=value):
                response = self.execute(
                    "exit",
                    {
                        "discardChanges": value
                    }
                )

                self.assert_protocol_error(
                    response,
                    "INVALID_PARAMETERS"
                )

    def test_exit_rejects_unknown_parameters(self):
        invalid_parameters = [
            {"force": True},
            {"save": True},
            {"path": "project.aas.json"},
            {
                "discardChanges": True,
                "unknown": False
            }
        ]

        for params in invalid_parameters:
            with self.subTest(params=params):
                response = self.execute(
                    "exit",
                    params
                )

                self.assert_protocol_error(
                    response,
                    "INVALID_PARAMETERS"
                )

    def test_invalid_exit_does_not_terminate_process(self):
        responses = self.execute_requests([
            self.request(
                "1",
                "exit",
                {"discardChanges": "true"}
            ),
            self.request("2", "getCapabilities"),
            self.request("3", "help"),
            self.request("4", "exit")
        ])

        self.assert_protocol_error(
            responses[0],
            "INVALID_PARAMETERS"
        )

        for response in responses[1:]:
            self.assertIs(
                response["ok"],
                True
            )


if __name__ == "__main__":
    unittest.main()