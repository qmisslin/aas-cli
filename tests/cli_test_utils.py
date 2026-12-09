import json
import os
import queue
import subprocess
import tempfile
import threading
import unittest

from pathlib import Path


class CliSession:

    TIMEOUT = 10

    def __init__(self, executable):
        self.executable = str(
            Path(executable).resolve()
        )

        self.request_id = 0

        self.responses = queue.Queue()

        self.stderr = tempfile.TemporaryFile(
            mode="w+b"
        )

        self.closed = False

        try:
            self.process = subprocess.Popen(
                [self.executable],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=self.stderr,
                bufsize=0
            )
        except Exception:
            self.stderr.close()
            raise

        self.reader = threading.Thread(
            target=self._read_responses,
            daemon=True
        )

        self.reader.start()

    # Response transport

    def _read_responses(self):
        try:
            while True:
                line = self.process.stdout.readline()

                if not line:
                    break

                self.responses.put(line)
        except Exception as error:
            self.responses.put(error)
        finally:
            self.responses.put(None)

    def get_stderr(self):
        if self.stderr.closed:
            return ""

        self.stderr.seek(0)

        return self.stderr.read().decode(
            "utf-8",
            errors="replace"
        )

    def is_running(self):
        return self.process.poll() is None

    # Request execution

    def request(self, command, params=None):
        if self.closed:
            raise RuntimeError(
                "CLI session is closed"
            )

        if not self.is_running():
            raise RuntimeError(
                "CLI process is not running"
            )

        self.request_id += 1

        identifier = str(self.request_id)

        request = {
            "id": identifier,
            "command": command,
            "params": {} if params is None else params
        }

        payload = (
            json.dumps(
                request,
                ensure_ascii=False
            ) + "\n"
        ).encode("utf-8")

        try:
            self.process.stdin.write(payload)
            self.process.stdin.flush()
        except (BrokenPipeError, OSError) as error:
            raise RuntimeError(
                f"Cannot send command {command}: {error}"
            ) from error

        try:
            response = self.responses.get(
                timeout=self.TIMEOUT
            )
        except queue.Empty as error:
            raise RuntimeError(
                f"No response received for command {command}"
            ) from error

        if response is None:
            raise RuntimeError(
                f"CLI process terminated during command {command}\n"
                f"{self.get_stderr()}"
            )

        if isinstance(response, Exception):
            raise RuntimeError(
                f"Cannot read response for command {command}"
            ) from response

        if not response.endswith(b"\n"):
            raise AssertionError(
                "JSONL response must end with a newline"
            )

        try:
            document = json.loads(
                response.decode("utf-8")
            )
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise AssertionError(
                f"Invalid JSONL response: {response!r}"
            ) from error

        self._validate_response(
            document,
            identifier
        )

        return document

    # Response envelope validation

    @staticmethod
    def _validate_response(response, identifier):
        if not isinstance(response, dict):
            raise AssertionError(
                f"Expected response object: {response!r}"
            )

        if response.get("id") != identifier:
            raise AssertionError(
                f"Unexpected response identifier: {response!r}"
            )

        if not isinstance(response.get("ok"), bool):
            raise AssertionError(
                f"Invalid response status: {response!r}"
            )

        if response["ok"]:
            if set(response) != {"id", "ok", "result"}:
                raise AssertionError(
                    f"Invalid success response: {response!r}"
                )

            return

        if set(response) != {"id", "ok", "error"}:
            raise AssertionError(
                f"Invalid error response: {response!r}"
            )

        error = response["error"]

        if not isinstance(error, dict):
            raise AssertionError(
                f"Invalid error object: {error!r}"
            )

        if set(error) != {"code", "message", "details"}:
            raise AssertionError(
                f"Invalid error structure: {error!r}"
            )

        if (
            not isinstance(error["code"], str) or
            not error["code"]
        ):
            raise AssertionError(
                f"Invalid error code: {error!r}"
            )

        if (
            not isinstance(error["message"], str) or
            not error["message"].strip()
        ):
            raise AssertionError(
                f"Invalid error message: {error!r}"
            )

        if not isinstance(error["details"], dict):
            raise AssertionError(
                f"Invalid error details: {error!r}"
            )

    # Process lifecycle

    def close_stdin(self):
        if (
            self.process.stdin is not None and
            not self.process.stdin.closed
        ):
            self.process.stdin.close()

    def wait(self, timeout=None):
        return self.process.wait(
            timeout=self.TIMEOUT if timeout is None else timeout
        )

    def close(self):
        if self.closed:
            return

        self.closed = True

        try:
            try:
                self.close_stdin()
            except (BrokenPipeError, OSError):
                pass

            try:
                self.wait()
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        finally:
            self.reader.join(
                timeout=self.TIMEOUT
            )

            if self.process.stdout is not None:
                self.process.stdout.close()

            self.stderr.close()

    def __enter__(self):
        return self

    def __exit__(
        self,
        exception_type,
        exception_value,
        traceback
    ):
        self.close()


class CliTestCase(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        executable = os.environ.get(
            "AAS_CLI_EXECUTABLE"
        )

        if not executable:
            raise RuntimeError(
                "AAS_CLI_EXECUTABLE is not defined"
            )

        cls.executable = Path(
            executable
        ).resolve()

        if not cls.executable.is_file():
            raise RuntimeError(
                f"CLI executable not found: {cls.executable}"
            )

    def setUp(self):
        super().setUp()

        self.temporary_directory = (
            tempfile.TemporaryDirectory(
                prefix="aas-cli-test-"
            )
        )

        self.addCleanup(
            self.temporary_directory.cleanup
        )

        self.root = Path(
            self.temporary_directory.name
        ).resolve()

        self.manifest = (
            self.root / "project.aas.json"
        )

        self.cli = self.new_session()

    # Session helpers

    def new_session(self):
        session = CliSession(
            self.executable
        )

        self.addCleanup(
            session.close
        )

        return session

    def restart_session(self):
        self.cli.close()

        self.cli = self.new_session()

        return self.cli

    # Command assertions

    def call(self, command, **params):
        response = self.cli.request(
            command,
            params
        )

        self.assertIs(
            response["ok"],
            True,
            f"{command}: {response}"
        )

        return response["result"]

    def expect_error(self, command, code, **params):
        response = self.cli.request(
            command,
            params
        )

        self.assertIs(
            response["ok"],
            False,
            f"{command}: {response}"
        )

        self.assertEqual(
            response["error"]["code"],
            code,
            f"{command}: {response}"
        )

        return response["error"]

    def assert_project_unchanged(self, previous):
        self.assertEqual(
            self.call("projectGet"),
            previous
        )

    def assert_valid_project(self):
        self.assertEqual(
            self.call("validate"),
            {
                "valid": True,
                "issues": []
            }
        )

    def assert_clean_exit(self, discard_changes=False):
        result = self.call(
            "exit",
            discardChanges=discard_changes
        )

        self.assertEqual(
            result,
            {}
        )

        self.assertEqual(
            self.cli.wait(),
            0
        )

    # Project helpers

    def create_project(
        self,
        name="Test project",
        description="",
        path=None,
        discard_changes=False
    ):
        return self.call(
            "create",
            path=str(
                self.manifest if path is None else path
            ),
            name=name,
            description=description,
            discardChanges=discard_changes
        )

    def save_project(
        self,
        path=None,
        overwrite=False
    ):
        return self.call(
            "save",
            path=str(
                self.manifest if path is None else path
            ),
            overwrite=overwrite
        )

    def load_project(
        self,
        path=None,
        discard_changes=False
    ):
        return self.call(
            "load",
            path=str(
                self.manifest if path is None else path
            ),
            discardChanges=discard_changes
        )

    # Scene helpers

    def create_scene(
        self,
        name="Test scene",
        description=""
    ):
        return self.call(
            "sceneCreate",
            name=name,
            description=description
        )

    # Resource helpers

    def create_resource(
        self,
        scene_id,
        name="Test resource",
        resource_type="IFC",
        description=""
    ):
        return self.call(
            "resourceCreate",
            sceneId=scene_id,
            name=name,
            type=resource_type,
            description=description
        )

    # External file helpers

    def write_file(
        self,
        relative_path,
        content=b"Test file"
    ):
        path = self.root / relative_path

        path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        if isinstance(content, str):
            content = content.encode(
                "utf-8"
            )

        path.write_bytes(content)

        return path

    @staticmethod
    def file_input(
        path,
        content_type="application/octet-stream",
        role=None
    ):
        return {
            "path": str(path),
            "contentType": content_type,
            "role": role
        }

    # Version helpers

    def create_version(
        self,
        resource_id,
        files,
        description="",
        created_by=None
    ):
        return self.call(
            "versionCreate",
            resourceId=resource_id,
            files=files,
            description=description,
            createdBy=created_by
        )

    def activate_version(self, version_id):
        return self.call(
            "versionActivate",
            id=version_id
        )

    # Relationship helpers

    def create_relationship(
        self,
        source_id,
        target_id,
        relationship_type="urn:aas-cli:relation:dependsOn"
    ):
        return self.call(
            "relationshipCreate",
            sourceId=source_id,
            targetId=target_id,
            type=relationship_type
        )

    # Native manifest helpers

    def read_manifest(self, path=None):
        manifest = (
            self.manifest if path is None else Path(path)
        )

        return json.loads(
            manifest.read_text(
                encoding="utf-8"
            )
        )

    def write_manifest(self, document, path=None):
        manifest = (
            self.manifest if path is None else Path(path)
        )

        manifest.write_text(
            json.dumps(
                document,
                ensure_ascii=False,
                indent=2
            ) + "\n",
            encoding="utf-8"
        )

        return manifest