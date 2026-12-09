import json
import os
import queue
import subprocess
import threading
import unittest


class ProtocolTests(unittest.TestCase):

    TIMEOUT = 10

    @classmethod
    def setUpClass(cls):
        cls.executable = os.environ.get("AAS_CLI_EXECUTABLE")

        if not cls.executable:
            raise RuntimeError(
                "AAS_CLI_EXECUTABLE is not defined"
            )

    # Protocol helpers

    @staticmethod
    def request(request_id, command, params=None):
        return json.dumps(
            {
                "id": request_id,
                "command": command,
                "params": {} if params is None else params
            },
            ensure_ascii=False
        )

    def execute(self, lines, trailing_newline=True):
        payload = "\n".join(lines)

        if trailing_newline:
            payload += "\n"

        return self.execute_bytes(
            payload.encode("utf-8")
        )

    def execute_bytes(self, payload):
        process = subprocess.run(
            [self.executable],
            input=payload,
            capture_output=True,
            timeout=self.TIMEOUT,
            check=False
        )

        self.assertEqual(
            process.returncode,
            0,
            process.stderr.decode(
                "utf-8",
                errors="replace"
            )
        )

        return self.parse_responses(
            process.stdout
        )

    def parse_responses(self, output):
        if not output:
            return []

        self.assertTrue(
            output.endswith(b"\n"),
            "JSONL output must end with a newline"
        )

        lines = output.decode("utf-8").split("\n")[:-1]

        responses = []

        for line in lines:
            self.assertTrue(
                line.strip(),
                "Unexpected empty line on stdout"
            )

            try:
                response = json.loads(line)
            except json.JSONDecodeError as error:
                self.fail(
                    f"Unexpected non-JSON output: {line!r}: {error}"
                )

            self.assert_response_envelope(response)

            responses.append(response)

        return responses

    def assert_response_envelope(self, response):
        self.assertIsInstance(response, dict)

        self.assertIn("id", response)
        self.assertIn("ok", response)

        self.assertIsInstance(
            response["ok"],
            bool
        )

        request_id = response["id"]

        if request_id is not None:
            self.assertIsInstance(request_id, str)
            self.assertTrue(request_id)

        if response["ok"]:
            self.assertEqual(
                set(response),
                {"id", "ok", "result"}
            )

            self.assertIsInstance(
                request_id,
                str
            )
        else:
            self.assertEqual(
                set(response),
                {"id", "ok", "error"}
            )

            error = response["error"]

            self.assertIsInstance(error, dict)

            self.assertEqual(
                set(error),
                {"code", "message", "details"}
            )

            self.assertIsInstance(error["code"], str)
            self.assertIsInstance(error["message"], str)
            self.assertIsInstance(error["details"], dict)

            self.assertTrue(error["code"])
            self.assertTrue(error["message"].strip())

    def assert_success(self, response, request_id):
        self.assertEqual(
            response["id"],
            request_id
        )

        self.assertIs(
            response["ok"],
            True,
            response
        )

        return response["result"]

    def assert_error(self, response, request_id, code):
        self.assertEqual(
            response["id"],
            request_id
        )

        self.assertIs(
            response["ok"],
            False,
            response
        )

        self.assertEqual(
            response["error"]["code"],
            code,
            response
        )

        return response["error"]

    def assert_invalid_requests(self, cases):
        lines = [
            case[0]
            for case in cases
        ]

        lines.append(
            self.request("recovery", "help")
        )

        responses = self.execute(lines)

        self.assertEqual(
            len(responses),
            len(cases) + 1
        )

        for case, response in zip(cases, responses):
            line, request_id, code = case

            with self.subTest(request=line):
                self.assert_error(
                    response,
                    request_id,
                    code
                )

        self.assert_success(
            responses[-1],
            "recovery"
        )

    # Valid request and response tests

    def test_valid_request_envelopes(self):
        requests = [
            self.request("1", "help"),
            self.request("2", "getCapabilities"),
            self.request("3", "exit")
        ]

        responses = self.execute(requests)

        self.assertEqual(
            len(responses),
            len(requests)
        )

        for index, response in enumerate(responses, start=1):
            self.assert_success(
                response,
                str(index)
            )

        self.assertEqual(
            responses[-1]["result"],
            {}
        )

    def test_request_field_order_is_irrelevant(self):
        responses = self.execute([
            '{"params":{},"id":"1","command":"help"}',
            '{"command":"help","params":{},"id":"2"}',
            '{"command":"help","id":"3","params":{}}'
        ])

        self.assertEqual(
            len(responses),
            3
        )

        for index, response in enumerate(responses, start=1):
            self.assert_success(
                response,
                str(index)
            )

    # Invalid JSON tests

    def test_malformed_json(self):
        invalid_lines = [
            "{",
            "{invalid",
            '{"id":"1","command":"help","params":{',
            '{"id":"1","command":"help","params":{},}',
            '{"id":"1","command":"help","params":{}} trailing',
            '{"id":"1","command":"help","params":{}} {}',
            "{'id':'1','command':'help','params':{}}",
            '{"id":"1","command":"help","params":{/* comment */}}',
            '{"id":"1","command":"help","params":{"value":NaN}}',
            '{"id":"1","command":"help","params":{"value":Infinity}}',
            '{"id":"1","command":"help","params":{"value":undefined}}',
            '{"id":"\\q","command":"help","params":{}}',
            '{"id":"\\uD800","command":"help","params":{}}',
            "help"
        ]

        self.assert_invalid_requests([
            (line, None, "INVALID_JSON")
            for line in invalid_lines
        ])

    def test_non_object_json_roots(self):
        invalid_lines = [
            "null",
            "true",
            "false",
            "42",
            "3.14",
            '"help"',
            '""',
            "[]",
            '[{"id":"1","command":"help","params":{}}]'
        ]

        self.assert_invalid_requests([
            (line, None, "INVALID_JSON")
            for line in invalid_lines
        ])

    def test_invalid_utf8_input(self):
        payload = (
            b'{"id":"\xff","command":"help","params":{}}\n'
            b'{"id":"recovery","command":"help","params":{}}\n'
        )

        responses = self.execute_bytes(payload)

        self.assertEqual(
            len(responses),
            2
        )

        self.assert_error(
            responses[0],
            None,
            "INVALID_JSON"
        )

        self.assert_success(
            responses[1],
            "recovery"
        )

    # Required request fields

    def test_missing_request_fields(self):
        valid_request = {
            "id": "request-1",
            "command": "help",
            "params": {}
        }

        cases = []

        for field in valid_request:
            request = valid_request.copy()

            del request[field]

            cases.append((
                json.dumps(request),
                request.get("id"),
                "INVALID_PARAMETERS"
            ))

        cases.append((
            "{}",
            None,
            "INVALID_PARAMETERS"
        ))

        self.assert_invalid_requests(cases)

    def test_unknown_request_fields(self):
        valid_request = {
            "id": "request-1",
            "command": "help",
            "params": {}
        }

        cases = []

        for field in [
            "args",
            "method",
            "debug",
            "version",
            "requestId",
            "jsonrpc"
        ]:
            request = {
                **valid_request,
                field: True
            }

            cases.append((
                json.dumps(request),
                "request-1",
                "INVALID_PARAMETERS"
            ))

        self.assert_invalid_requests(cases)

    def test_alternative_request_formats_are_rejected(self):
        requests = [
            {
                "id": "1",
                "method": "help",
                "params": {}
            },
            {
                "id": "2",
                "command": "help",
                "args": {}
            },
            {
                "requestId": "3",
                "command": "help",
                "params": {}
            },
            {
                "id": "4",
                "command": "help",
                "params": []
            },
            {
                "jsonrpc": "2.0",
                "id": "5",
                "method": "help",
                "params": {}
            }
        ]

        self.assert_invalid_requests([
            (
                json.dumps(request),
                request.get("id"),
                "INVALID_PARAMETERS"
            )
            for request in requests
        ])

    # Request field type validation

    def test_invalid_request_ids(self):
        invalid_values = [
            None,
            "",
            0,
            42,
            -1,
            1.5,
            True,
            False,
            [],
            {}
        ]

        cases = []

        for value in invalid_values:
            request = {
                "id": value,
                "command": "help",
                "params": {}
            }

            cases.append((
                json.dumps(request),
                None,
                "INVALID_PARAMETERS"
            ))

        self.assert_invalid_requests(cases)

    def test_invalid_command_types(self):
        invalid_values = [
            None,
            "",
            0,
            42,
            True,
            False,
            [],
            {}
        ]

        cases = []

        for value in invalid_values:
            request = {
                "id": "request-1",
                "command": value,
                "params": {}
            }

            cases.append((
                json.dumps(request),
                "request-1",
                "INVALID_PARAMETERS"
            ))

        self.assert_invalid_requests(cases)

    def test_invalid_params_types(self):
        invalid_values = [
            None,
            "",
            "parameters",
            0,
            1.5,
            True,
            False,
            [],
            ["parameter"]
        ]

        cases = []

        for value in invalid_values:
            request = {
                "id": "request-1",
                "command": "help",
                "params": value
            }

            cases.append((
                json.dumps(request),
                "request-1",
                "INVALID_PARAMETERS"
            ))

        self.assert_invalid_requests(cases)

    # Duplicate JSON object keys

    def test_duplicate_root_keys(self):
        cases = [
            (
                '{"id":"1","id":"2","command":"help","params":{}}',
                None,
                "INVALID_PARAMETERS"
            ),
            (
                '{"id":"1","id":"1","command":"help","params":{}}',
                None,
                "INVALID_PARAMETERS"
            ),
            (
                '{"id":"1","command":"help","command":"exit","params":{}}',
                "1",
                "INVALID_PARAMETERS"
            ),
            (
                '{"id":"1","command":"help","params":{},"params":{}}',
                "1",
                "INVALID_PARAMETERS"
            ),
            (
                '{"id":"1","command":"help","params":{},"extra":1,"extra":2}',
                "1",
                "INVALID_PARAMETERS"
            )
        ]

        self.assert_invalid_requests(cases)

    def test_duplicate_parameter_keys(self):
        cases = [
            (
                '{"id":"1","command":"exit","params":{"discardChanges":true,"discardChanges":false}}',
                "1",
                "INVALID_PARAMETERS"
            ),
            (
                '{"id":"2","command":"sceneGet","params":{"id":"scene:1","id":"scene:2"}}',
                "2",
                "INVALID_PARAMETERS"
            ),
            (
                '{"id":"3","command":"sceneCreate","params":{"name":"A","name":"B"}}',
                "3",
                "INVALID_PARAMETERS"
            )
        ]

        self.assert_invalid_requests(cases)

    def test_duplicate_nested_keys(self):
        cases = [
            (
                '{"id":"1","command":"versionCreate","params":{"resourceId":"resource:1","files":[{"path":"a.ifc","path":"b.ifc","contentType":"application/octet-stream"}]}}',
                "1",
                "INVALID_PARAMETERS"
            ),
            (
                '{"id":"2","command":"versionCreate","params":{"resourceId":"resource:1","files":[{"path":"a.ifc","contentType":"application/octet-stream","role":"MODEL","role":"HEADER"}]}}',
                "2",
                "INVALID_PARAMETERS"
            ),
            (
                '{"id":"3","command":"help","params":{"nested":[{"value":1,"value":2}]}}',
                "3",
                "INVALID_PARAMETERS"
            )
        ]

        self.assert_invalid_requests(cases)

    def test_escaped_duplicate_keys(self):
        cases = [
            (
                r'{"id":"1","\u0069d":"2","command":"help","params":{}}',
                None,
                "INVALID_PARAMETERS"
            ),
            (
                r'{"id":"1","command":"help","params":{"name":"A","n\u0061me":"B"}}',
                "1",
                "INVALID_PARAMETERS"
            )
        ]

        self.assert_invalid_requests(cases)

    def test_identical_keys_in_distinct_objects_are_allowed(self):
        request = self.request(
            "1",
            "versionCreate",
            {
                "resourceId": "resource:1",
                "files": [
                    {
                        "path": "model.ifc",
                        "contentType": "application/octet-stream",
                        "role": "MODEL"
                    },
                    {
                        "path": "metadata.json",
                        "contentType": "application/json",
                        "role": "METADATA"
                    }
                ]
            }
        )

        responses = self.execute([request])

        self.assertEqual(
            len(responses),
            1
        )

        # A valid request reaches session validation.
        # Repeated keys in separate objects are not duplicates.

        self.assert_error(
            responses[0],
            "1",
            "NO_MODEL_LOADED"
        )

    # Command resolution

    def test_unknown_commands(self):
        commands = [
            "unknownCommand",
            "versionDelete",
            "versionUpdate",
            "resourceMove",
            "sceneMove",
            "quit"
        ]

        self.assert_invalid_requests([
            (
                self.request("1", command),
                "1",
                "UNKNOWN_COMMAND"
            )
            for command in commands
        ])

    def test_command_names_are_case_sensitive(self):
        commands = [
            "HELP",
            "Help",
            "getcapabilities",
            "GetCapabilities",
            "scenegetall",
            "SceneGetAll",
            "EXIT"
        ]

        self.assert_invalid_requests([
            (
                self.request("1", command),
                "1",
                "UNKNOWN_COMMAND"
            )
            for command in commands
        ])

    def test_command_names_are_not_trimmed(self):
        commands = [
            " help",
            "help ",
            " help ",
            "\thelp",
            "help\n",
            " "
        ]

        self.assert_invalid_requests([
            (
                self.request("1", command),
                "1",
                "UNKNOWN_COMMAND"
            )
            for command in commands
        ])

    # Request validation precedence

    def test_validation_order(self):
        cases = [
            (
                '{"id":42,"command":"unknown","params":{}}',
                None,
                "INVALID_PARAMETERS"
            ),
            (
                self.request(
                    "1",
                    "unknown",
                    {"unexpected": True}
                ),
                "1",
                "UNKNOWN_COMMAND"
            ),
            (
                self.request(
                    "2",
                    "sceneGet",
                    {"id": 42}
                ),
                "2",
                "INVALID_PARAMETERS"
            ),
            (
                self.request(
                    "3",
                    "sceneGet",
                    {"id": "scene:1"}
                ),
                "3",
                "NO_MODEL_LOADED"
            ),
            (
                self.request(
                    "4",
                    "versionCreate",
                    {
                        "resourceId": "resource:1",
                        "files": [
                            {
                                "path": "model.ifc",
                                "contentType": "application/octet-stream",
                                "unknown": True
                            }
                        ]
                    }
                ),
                "4",
                "INVALID_PARAMETERS"
            )
        ]

        self.assert_invalid_requests(cases)

    # Correlation identifiers

    def test_correlation_ids_are_preserved(self):
        identifiers = [
            "1",
            "request-42",
            "scene:1",
            "urn:example:request",
            "000001",
            " identifier ",
            "identifier with spaces",
            "identifier/with/slashes"
        ]

        responses = self.execute([
            self.request(identifier, "help")
            for identifier in identifiers
        ])

        self.assertEqual(
            len(responses),
            len(identifiers)
        )

        for identifier, response in zip(identifiers, responses):
            self.assert_success(
                response,
                identifier
            )

    def test_correlation_ids_are_not_session_ids(self):
        responses = self.execute([
            self.request(
                "scene:1",
                "sceneGet",
                {"id": "scene:999"}
            ),
            self.request(
                "resource:1",
                "help"
            )
        ])

        self.assertEqual(
            len(responses),
            2
        )

        self.assert_error(
            responses[0],
            "scene:1",
            "NO_MODEL_LOADED"
        )

        self.assert_success(
            responses[1],
            "resource:1"
        )

    def test_correlation_ids_can_be_reused(self):
        responses = self.execute([
            self.request("same-id", "help"),
            self.request("same-id", "unknownCommand"),
            self.request("same-id", "getCapabilities"),
            self.request("same-id", "exit")
        ])

        self.assertEqual(
            len(responses),
            4
        )

        self.assert_success(
            responses[0],
            "same-id"
        )

        self.assert_error(
            responses[1],
            "same-id",
            "UNKNOWN_COMMAND"
        )

        self.assert_success(
            responses[2],
            "same-id"
        )

        self.assert_success(
            responses[3],
            "same-id"
        )

    # UTF-8 and JSON escaping

    def test_utf8_correlation_ids(self):
        identifiers = [
            "référence-française",
            "日本語",
            "中文",
            "العربية",
            "Δοκιμή",
            "Тест",
            "é-東京-α"
        ]

        responses = self.execute([
            self.request(identifier, "help")
            for identifier in identifiers
        ])

        self.assertEqual(
            len(responses),
            len(identifiers)
        )

        for identifier, response in zip(identifiers, responses):
            self.assert_success(
                response,
                identifier
            )

    def test_escaped_correlation_ids_remain_single_line(self):
        identifiers = [
            'quoted-"identifier"',
            "backslash-\\-identifier",
            "line\nbreak",
            "carriage\rreturn",
            "tab\tcharacter",
            "null\0character"
        ]

        responses = self.execute([
            self.request(identifier, "help")
            for identifier in identifiers
        ])

        self.assertEqual(
            len(responses),
            len(identifiers)
        )

        for identifier, response in zip(identifiers, responses):
            self.assert_success(
                response,
                identifier
            )

    # JSONL framing

    def test_empty_and_whitespace_lines_are_ignored(self):
        responses = self.execute([
            "",
            " ",
            "\t",
            " \t ",
            self.request("1", "help"),
            "",
            "\r",
            self.request("2", "getCapabilities"),
            "  ",
            self.request("3", "exit")
        ])

        self.assertEqual(
            len(responses),
            3
        )

        for index, response in enumerate(responses, start=1):
            self.assert_success(
                response,
                str(index)
            )

    def test_empty_input_produces_no_output(self):
        self.assertEqual(
            self.execute_bytes(b""),
            []
        )

        self.assertEqual(
            self.execute_bytes(b" \t\n\r\n\n"),
            []
        )

    def test_crlf_input(self):
        payload = (
            b'{"id":"1","command":"help","params":{}}\r\n'
            b'\r\n'
            b'{"id":"2","command":"exit","params":{}}\r\n'
        )

        responses = self.execute_bytes(payload)

        self.assertEqual(
            len(responses),
            2
        )

        self.assert_success(
            responses[0],
            "1"
        )

        self.assert_success(
            responses[1],
            "2"
        )

    def test_surrounding_json_whitespace(self):
        request = (
            " \t " +
            self.request("1", "help") +
            " \t "
        )

        responses = self.execute([request])

        self.assertEqual(
            len(responses),
            1
        )

        self.assert_success(
            responses[0],
            "1"
        )

    def test_multiple_json_objects_on_one_line_are_rejected(self):
        line = (
            self.request("1", "help") +
            " " +
            self.request("2", "help")
        )

        responses = self.execute([line])

        self.assertEqual(
            len(responses),
            1
        )

        self.assert_error(
            responses[0],
            None,
            "INVALID_JSON"
        )

    def test_multiline_json_requests_are_rejected(self):
        lines = [
            "{",
            '"id":"1",',
            '"command":"help",',
            '"params":{}',
            "}",
            self.request("recovery", "help")
        ]

        responses = self.execute(lines)

        self.assertEqual(
            len(responses),
            len(lines)
        )

        for response in responses[:-1]:
            self.assert_error(
                response,
                None,
                "INVALID_JSON"
            )

        self.assert_success(
            responses[-1],
            "recovery"
        )

    # Sequential execution and recovery

    def test_error_recovery(self):
        responses = self.execute([
            "{invalid",
            self.request("2", "unknownCommand"),
            self.request(
                "3",
                "help",
                {"unexpected": True}
            ),
            self.request("4", "projectGet"),
            self.request("5", "help"),
            self.request("6", "getCapabilities"),
            self.request("7", "exit")
        ])

        self.assertEqual(
            len(responses),
            7
        )

        expected_errors = [
            (None, "INVALID_JSON"),
            ("2", "UNKNOWN_COMMAND"),
            ("3", "INVALID_PARAMETERS"),
            ("4", "NO_MODEL_LOADED")
        ]

        for response, expected in zip(
            responses[:4],
            expected_errors
        ):
            request_id, code = expected

            self.assert_error(
                response,
                request_id,
                code
            )

        for index in range(4, 7):
            self.assert_success(
                responses[index],
                str(index + 1)
            )

    def test_sequential_response_order(self):
        count = 128

        requests = []

        for index in range(count):
            command = (
                "getCapabilities"
                if index % 2 == 0
                else "unknownCommand"
            )

            requests.append(
                self.request(
                    f"request-{index}",
                    command
                )
            )

        responses = self.execute(requests)

        self.assertEqual(
            len(responses),
            count
        )

        for index, response in enumerate(responses):
            request_id = f"request-{index}"

            if index % 2 == 0:
                self.assert_success(
                    response,
                    request_id
                )
            else:
                self.assert_error(
                    response,
                    request_id,
                    "UNKNOWN_COMMAND"
                )

    # Immediate response flushing

    def test_response_is_flushed_before_next_request(self):
        responses = queue.Queue()

        with subprocess.Popen(
            [self.executable],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        ) as process:

            def read_response():
                try:
                    responses.put(
                        (process.stdout.readline(), None)
                    )
                except Exception as error:
                    responses.put(
                        (None, error)
                    )

            reader = threading.Thread(
                target=read_response,
                daemon=True
            )

            try:
                request = self.request(
                    "1",
                    "help"
                ).encode("utf-8") + b"\n"

                process.stdin.write(request)
                process.stdin.flush()

                reader.start()

                # Keep stdin open and wait for the response without
                # sending another request or terminating the process.

                try:
                    line, error = responses.get(
                        timeout=self.TIMEOUT
                    )
                except queue.Empty:
                    self.fail(
                        "Response was not flushed while stdin remained open"
                    )

                if error is not None:
                    self.fail(str(error))

                self.assertTrue(
                    line,
                    "Process terminated before returning a response"
                )

                reader.join(
                    timeout=self.TIMEOUT
                )

                self.assertFalse(
                    reader.is_alive()
                )

                parsed = self.parse_responses(line)

                self.assertEqual(
                    len(parsed),
                    1
                )

                self.assert_success(
                    parsed[0],
                    "1"
                )

                self.assertIsNone(
                    process.poll(),
                    "Process must remain alive after a successful request"
                )

                exit_request = self.request(
                    "2",
                    "exit"
                ).encode("utf-8") + b"\n"

                stdout, stderr = process.communicate(
                    input=exit_request,
                    timeout=self.TIMEOUT
                )

                self.assertEqual(
                    process.returncode,
                    0,
                    stderr.decode(
                        "utf-8",
                        errors="replace"
                    )
                )

                remaining = self.parse_responses(stdout)

                self.assertEqual(
                    len(remaining),
                    1
                )

                self.assert_success(
                    remaining[0],
                    "2"
                )

            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(
                        timeout=self.TIMEOUT
                    )

                if reader.is_alive():
                    reader.join(
                        timeout=self.TIMEOUT
                    )

    # Process termination

    def test_exit_stops_request_processing(self):
        responses = self.execute([
            self.request("1", "help"),
            self.request("2", "exit"),
            self.request("3", "help"),
            self.request("4", "getCapabilities")
        ])

        self.assertEqual(
            len(responses),
            2
        )

        self.assert_success(
            responses[0],
            "1"
        )

        result = self.assert_success(
            responses[1],
            "2"
        )

        self.assertEqual(result, {})

    def test_eof_terminates_without_exit_command(self):
        responses = self.execute([
            self.request("1", "help"),
            self.request("2", "getCapabilities")
        ])

        self.assertEqual(
            len(responses),
            2
        )

        self.assert_success(
            responses[0],
            "1"
        )

        self.assert_success(
            responses[1],
            "2"
        )

    def test_last_request_without_trailing_newline(self):
        responses = self.execute(
            [
                self.request("1", "help")
            ],
            trailing_newline=False
        )

        self.assertEqual(
            len(responses),
            1
        )

        self.assert_success(
            responses[0],
            "1"
        )


if __name__ == "__main__":
    unittest.main()