import hashlib
import os
import unittest

from cli_test_utils import CliTestCase


class FileTests(CliTestCase):

    VERIFICATION_FIELDS = {
        "path",
        "status",
        "expectedSize",
        "actualSize",
        "expectedSha256",
        "actualSha256"
    }

    def setUp(self):
        super().setUp()

        self.create_project()

        self.scene = self.create_scene(
            name="Building A"
        )

        self.resource = self.create_resource(
            self.scene["id"],
            name="Building model",
            resource_type="IFC"
        )

        self.resource_id = self.resource["id"]

    # File helpers

    @staticmethod
    def sha256(content):
        return hashlib.sha256(content).hexdigest()

    def register_file(
        self,
        path,
        content,
        content_type="application/octet-stream",
        role=None,
        resource_id=None
    ):
        self.write_file(path, content)

        return self.create_version(
            self.resource_id if resource_id is None else resource_id,
            [
                self.file_input(
                    path,
                    content_type=content_type,
                    role=role
                )
            ]
        )

    def get_versions(self, resource_id=None):
        return self.call(
            "versionGetAll",
            resourceId=(
                self.resource_id
                if resource_id is None
                else resource_id
            )
        )

    def verify_version(self, version):
        result = self.call(
            "resourceVerify",
            id=version["resourceId"],
            versionId=version["id"]
        )

        self.assertEqual(
            set(result),
            {"resourceId", "valid", "versions"}
        )

        self.assertEqual(
            result["resourceId"],
            version["resourceId"]
        )

        self.assertEqual(
            len(result["versions"]),
            1
        )

        verification = result["versions"][0]

        self.assertEqual(
            set(verification),
            {"versionId", "valid", "files"}
        )

        self.assertEqual(
            verification["versionId"],
            version["id"]
        )

        self.assertEqual(
            result["valid"],
            verification["valid"]
        )

        self.assertEqual(
            len(verification["files"]),
            len(version["files"])
        )

        self.assertEqual(
            verification["valid"],
            all(
                file["status"] == "VALID"
                for file in verification["files"]
            )
        )

        return verification

    def assert_file_verification(
        self,
        verification,
        registered,
        status,
        actual_size=None,
        actual_sha256=None
    ):
        self.assertEqual(
            set(verification),
            self.VERIFICATION_FIELDS
        )

        self.assertEqual(
            verification,
            {
                "path": registered["path"],
                "status": status,
                "expectedSize": registered["size"],
                "actualSize": actual_size,
                "expectedSha256": registered["sha256"],
                "actualSha256": actual_sha256
            }
        )

    def assert_rejected_file_inputs(
        self,
        files,
        code
    ):
        previous_project = self.call("projectGet")

        previous_resource = self.call(
            "resourceGet",
            id=self.resource_id
        )

        previous_versions = self.get_versions()

        self.expect_error(
            "versionCreate",
            code,
            resourceId=self.resource_id,
            files=files
        )

        self.assert_project_unchanged(
            previous_project
        )

        self.assertEqual(
            self.call(
                "resourceGet",
                id=self.resource_id
            ),
            previous_resource
        )

        self.assertEqual(
            self.get_versions(),
            previous_versions
        )

    def create_symlink(self, link, target, directory=False):
        try:
            link.symlink_to(
                target,
                target_is_directory=directory
            )
        except (OSError, NotImplementedError) as error:
            self.skipTest(
                f"Symbolic links unavailable: {error}"
            )

    def create_hardlink(self, link, target):
        try:
            os.link(target, link)
        except (OSError, NotImplementedError) as error:
            self.skipTest(
                f"Hard links unavailable: {error}"
            )

    # File metadata and SHA-256 calculation

    def test_sha256_matches_independent_calculation(self):
        cases = [
            ("empty.bin", b""),
            ("ascii.txt", b"abc"),
            ("binary.bin", bytes(range(256))),
            (
                "unicode.txt",
                "Évaluation radiologique — 東京".encode("utf-8")
            ),
            ("null-bytes.bin", b"\x00" * 4096)
        ]

        for path, content in cases:
            with self.subTest(path=path):
                version = self.register_file(
                    path,
                    content
                )

                registered = version["files"][0]

                self.assertEqual(
                    registered["size"],
                    len(content)
                )

                self.assertEqual(
                    registered["sha256"],
                    self.sha256(content)
                )

                self.assertRegex(
                    registered["sha256"],
                    r"^[a-f0-9]{64}$"
                )

                verification = self.verify_version(
                    version
                )

                self.assertTrue(
                    verification["valid"]
                )

                self.assert_file_verification(
                    verification["files"][0],
                    registered,
                    "VALID",
                    actual_size=len(content),
                    actual_sha256=self.sha256(content)
                )

        self.assert_valid_project()

    def test_sha256_across_multiple_read_blocks(self):
        block_size = 1024 * 1024

        cases = [
            block_size - 1,
            block_size,
            block_size + 1,
            16 * block_size + 137
        ]

        pattern = bytes(range(256))

        for size in cases:
            with self.subTest(size=size):
                path = f"binary-{size}.raw"

                content = (
                    pattern * (
                        size // len(pattern) + 1
                    )
                )[:size]

                version = self.register_file(
                    path,
                    content
                )

                registered = version["files"][0]

                self.assertEqual(
                    registered["size"],
                    size
                )

                self.assertEqual(
                    registered["sha256"],
                    self.sha256(content)
                )

                verification = self.verify_version(
                    version
                )

                self.assert_file_verification(
                    verification["files"][0],
                    registered,
                    "VALID",
                    actual_size=size,
                    actual_sha256=self.sha256(content)
                )

    def test_declared_content_type_and_role_are_preserved(self):
        content = b"Opaque external content"

        path = self.write_file(
            "artifact.ifc",
            content
        )

        version = self.create_version(
            self.resource_id,
            [
                self.file_input(
                    "artifact.ifc",
                    content_type="application/json",
                    role="CUSTOM_ARTIFACT"
                )
            ]
        )

        # The CLI must not interpret the extension or the content.

        self.assertEqual(
            version["files"][0],
            {
                "path": "artifact.ifc",
                "contentType": "application/json",
                "role": "CUSTOM_ARTIFACT",
                "size": len(content),
                "sha256": self.sha256(content)
            }
        )

        self.assertEqual(
            path.read_bytes(),
            content
        )

        self.assertTrue(
            self.verify_version(version)["valid"]
        )

    # File input validation

    def test_invalid_file_input_fields_are_rejected(self):
        self.write_file("model.ifc", b"IFC model")

        self.save_project()

        valid_input = self.file_input(
            "model.ifc"
        )

        invalid_inputs = [
            {},
            {"path": "model.ifc"},
            {"contentType": "application/octet-stream"}
        ]

        invalid_overrides = [
            {"path": ""},
            {"path": None},
            {"path": 42},
            {"path": True},
            {"path": []},
            {"path": {}},
            {"contentType": ""},
            {"contentType": None},
            {"contentType": 42},
            {"contentType": True},
            {"contentType": []},
            {"contentType": {}},
            {"role": ""},
            {"role": 42},
            {"role": True},
            {"role": []},
            {"role": {}},
            {"size": 42},
            {"sha256": "a" * 64},
            {"unknown": True}
        ]

        invalid_inputs.extend(
            {
                **valid_input,
                **overrides
            }
            for overrides in invalid_overrides
        )

        for file in invalid_inputs:
            with self.subTest(file=file):
                self.assert_rejected_file_inputs(
                    [file],
                    "INVALID_PARAMETERS"
                )

        self.assert_valid_project()

    def test_invalid_mime_types_are_rejected(self):
        self.write_file(
            "model.ifc",
            b"IFC model"
        )

        self.save_project()

        invalid_types = [
            "invalid",
            "application/",
            "/json",
            "application json",
            "application/json\n"
        ]

        for content_type in invalid_types:
            with self.subTest(content_type=content_type):
                self.assert_rejected_file_inputs(
                    [
                        self.file_input(
                            "model.ifc",
                            content_type=content_type
                        )
                    ],
                    "INVALID_PARAMETERS"
                )

    # Relative path resolution

    def test_paths_are_relative_to_manifest_directory(self):
        project_directory = self.root / "nested-project"

        project_directory.mkdir()

        manifest = (
            project_directory / "project.aas.json"
        )

        root_file = self.write_file(
            "model.ifc",
            b"Incorrect root-level content"
        )

        expected_content = b"Actual project resource"

        project_file = self.write_file(
            "nested-project/model.ifc",
            expected_content
        )

        self.create_project(
            path=manifest,
            discard_changes=True
        )

        scene = self.create_scene()

        resource = self.create_resource(
            scene["id"]
        )

        version = self.create_version(
            resource["id"],
            [
                self.file_input("model.ifc")
            ]
        )

        self.assertEqual(
            version["files"][0]["path"],
            "model.ifc"
        )

        self.assertEqual(
            version["files"][0]["size"],
            len(expected_content)
        )

        self.assertEqual(
            version["files"][0]["sha256"],
            self.sha256(expected_content)
        )

        self.assertTrue(
            self.verify_version(version)["valid"]
        )

        self.assertEqual(
            root_file.read_bytes(),
            b"Incorrect root-level content"
        )

        self.assertEqual(
            project_file.read_bytes(),
            expected_content
        )

        self.assert_valid_project()

    def test_relative_paths_preserve_unicode_and_special_characters(self):
        paths = [
            "resources/building-a/model.ifc",
            "resources/Building A/model.ifc",
            "resources/Évaluation/東京.raw",
            "resources/model #1 (final).ifc",
            "resources/100% complete.json",
            "resources/literal%20space.ifc",
            "resources/.hidden.bin"
        ]

        expected_files = []

        for path in paths:
            content = path.encode("utf-8")

            self.write_file(path, content)

            expected_files.append(
                {
                    "path": path,
                    "contentType": "application/octet-stream",
                    "role": None,
                    "size": len(content),
                    "sha256": self.sha256(content)
                }
            )

        version = self.create_version(
            self.resource_id,
            [
                self.file_input(path)
                for path in paths
            ]
        )

        self.assertEqual(
            version["files"],
            expected_files
        )

        self.save_project()

        self.load_project()

        resource = self.call("resourceGetAll")[0]

        restored = self.get_versions(
            resource["id"]
        )[0]

        self.assertEqual(
            restored["files"],
            expected_files
        )

        self.assertTrue(
            self.verify_version(restored)["valid"]
        )

        self.assert_valid_project()

    def test_invalid_relative_paths_are_rejected(self):
        self.write_file(
            "model.ifc",
            b"IFC model"
        )

        self.save_project()

        invalid_paths = [
            "/model.ifc",
            str(self.root / "model.ifc"),
            "C:/resources/model.ifc",
            "C:\\resources\\model.ifc",
            "C:model.ifc",
            "//server/share/model.ifc",
            "\\\\server\\share\\model.ifc",
            "https://example.com/model.ifc",
            "file:///tmp/model.ifc",
            "s3://bucket/model.ifc",
            "../model.ifc",
            "resources/../model.ifc",
            "resources/../../model.ifc",
            "./model.ifc",
            "resources/./model.ifc",
            ".",
            "..",
            "resources//model.ifc",
            "resources/model.ifc/",
            "resources\\model.ifc",
            "model\n.ifc",
            "model\r.ifc",
            "model\t.ifc",
            "model\0.ifc",
            "model\x1f.ifc",
            "model\x7f.ifc",
            "model:stream.ifc",
            "model?.ifc",
            "model*.ifc",
            'model".ifc',
            "model<.ifc",
            "model>.ifc",
            "model|.ifc",
            "model.ifc.",
            "model.ifc ",
            "resources/CON",
            "resources/NUL.txt",
            "resources/COM1.bin",
            "resources/LPT1.bin"
        ]

        for path in invalid_paths:
            with self.subTest(path=path):
                self.assert_rejected_file_inputs(
                    [
                        self.file_input(path)
                    ],
                    "INVALID_FILE_PATH"
                )

        self.assert_valid_project()

    def test_directory_and_non_directory_components_are_rejected(self):
        directory = self.root / "resources"

        directory.mkdir()

        self.write_file(
            "regular-file",
            b"Not a directory"
        )

        cases = [
            "resources",
            "regular-file/model.ifc"
        ]

        for path in cases:
            with self.subTest(path=path):
                self.assert_rejected_file_inputs(
                    [
                        self.file_input(path)
                    ],
                    "INVALID_FILE_PATH"
                )

    def test_missing_files_are_rejected_during_creation(self):
        self.save_project()

        paths = [
            "missing.ifc",
            "missing-directory/model.ifc"
        ]

        for path in paths:
            with self.subTest(path=path):
                self.assert_rejected_file_inputs(
                    [
                        self.file_input(path)
                    ],
                    "FILE_NOT_FOUND"
                )

    def test_manifest_cannot_be_registered_as_resource_file(self):
        # The planned manifest must be rejected even before it exists.

        self.assertFalse(
            self.manifest.exists()
        )

        self.assert_rejected_file_inputs(
            [
                self.file_input(
                    self.manifest.name,
                    content_type="application/json"
                )
            ],
            "INVALID_FILE_PATH"
        )

        self.save_project()

        original_bytes = self.manifest.read_bytes()

        self.assert_rejected_file_inputs(
            [
                self.file_input(
                    self.manifest.name,
                    content_type="application/json"
                )
            ],
            "INVALID_FILE_PATH"
        )

        self.assertEqual(
            self.manifest.read_bytes(),
            original_bytes
        )

    # Symbolic links and physical aliases

    def test_symbolic_link_to_file_is_rejected(self):
        target = self.write_file(
            "model.ifc",
            b"IFC model"
        )

        link = self.root / "linked-model.ifc"

        self.create_symlink(
            link,
            target
        )

        self.assert_rejected_file_inputs(
            [
                self.file_input("linked-model.ifc")
            ],
            "INVALID_FILE_PATH"
        )

        self.assertTrue(
            link.is_symlink()
        )

        self.assertEqual(
            target.read_bytes(),
            b"IFC model"
        )

    def test_symbolic_link_in_intermediate_directory_is_rejected(self):
        target = self.write_file(
            "resources/model.ifc",
            b"IFC model"
        )

        link = self.root / "linked-resources"

        self.create_symlink(
            link,
            target.parent,
            directory=True
        )

        self.assert_rejected_file_inputs(
            [
                self.file_input(
                    "linked-resources/model.ifc"
                )
            ],
            "INVALID_FILE_PATH"
        )

        self.assertEqual(
            target.read_bytes(),
            b"IFC model"
        )

    def test_dangling_symbolic_link_is_rejected(self):
        link = self.root / "dangling.ifc"

        self.create_symlink(
            link,
            self.root / "missing.ifc"
        )

        self.assertTrue(link.is_symlink())
        self.assertFalse(link.exists())

        self.assert_rejected_file_inputs(
            [
                self.file_input("dangling.ifc")
            ],
            "INVALID_FILE_PATH"
        )

    def test_symbolic_link_cannot_escape_project_directory(self):
        project_directory = self.root / "isolated-project"

        project_directory.mkdir()

        outside_file = self.write_file(
            "outside/model.ifc",
            b"External model"
        )

        self.create_project(
            path=project_directory / "project.aas.json",
            discard_changes=True
        )

        scene = self.create_scene()

        resource = self.create_resource(
            scene["id"]
        )

        self.resource_id = resource["id"]

        link = project_directory / "external"

        self.create_symlink(
            link,
            outside_file.parent,
            directory=True
        )

        self.assert_rejected_file_inputs(
            [
                self.file_input("external/model.ifc")
            ],
            "INVALID_FILE_PATH"
        )

        self.assertEqual(
            outside_file.read_bytes(),
            b"External model"
        )

    def test_duplicate_paths_in_same_version_are_rejected(self):
        self.write_file(
            "model.ifc",
            b"IFC model"
        )

        self.save_project()

        self.assert_rejected_file_inputs(
            [
                self.file_input(
                    "model.ifc",
                    role="MODEL"
                ),
                self.file_input(
                    "model.ifc",
                    role="SECONDARY"
                )
            ],
            "INVALID_PARAMETERS"
        )

    def test_hardlink_aliases_in_same_version_are_rejected(self):
        target = self.write_file(
            "model.ifc",
            b"IFC model"
        )

        alias = self.root / "alias.ifc"

        self.create_hardlink(
            alias,
            target
        )

        self.assertTrue(
            os.path.samefile(target, alias)
        )

        self.assert_rejected_file_inputs(
            [
                self.file_input("model.ifc"),
                self.file_input("alias.ifc")
            ],
            "INVALID_PARAMETERS"
        )

    def test_hardlink_alias_to_manifest_is_rejected(self):
        self.save_project()

        alias = self.root / "manifest-alias.json"

        self.create_hardlink(
            alias,
            self.manifest
        )

        self.assert_rejected_file_inputs(
            [
                self.file_input(
                    "manifest-alias.json",
                    content_type="application/json"
                )
            ],
            "INVALID_FILE_PATH"
        )

    # File version conflicts

    def test_same_path_can_be_reused_when_content_is_identical(self):
        content = b"Shared immutable content"

        first = self.register_file(
            "shared.ifc",
            content,
            role="MODEL"
        )

        self.activate_version(
            first["id"]
        )

        second = self.create_version(
            self.resource_id,
            [
                self.file_input(
                    "shared.ifc",
                    role="REFERENCE"
                )
            ]
        )

        second_resource = self.create_resource(
            self.scene["id"],
            name="Another resource"
        )

        third = self.create_version(
            second_resource["id"],
            [
                self.file_input(
                    "shared.ifc"
                )
            ]
        )

        for version in [first, second, third]:
            self.assertEqual(
                version["files"][0]["size"],
                len(content)
            )

            self.assertEqual(
                version["files"][0]["sha256"],
                self.sha256(content)
            )

        self.assertNotEqual(
            first["files"][0]["role"],
            second["files"][0]["role"]
        )

        self.assertTrue(
            self.call("resourceVerifyAll")["valid"]
        )

        self.assert_valid_project()

    def test_distinct_paths_may_contain_identical_content(self):
        content = b"Identical binary content"

        self.write_file("first.bin", content)
        self.write_file("second.bin", content)

        version = self.create_version(
            self.resource_id,
            [
                self.file_input("first.bin"),
                self.file_input("second.bin")
            ]
        )

        files = version["files"]

        self.assertEqual(
            len(files),
            2
        )

        self.assertNotEqual(
            files[0]["path"],
            files[1]["path"]
        )

        self.assertEqual(
            files[0]["sha256"],
            files[1]["sha256"]
        )

        self.assertTrue(
            self.verify_version(version)["valid"]
        )

    def test_modified_content_at_registered_path_is_rejected(self):
        original = b"ABCD"

        version = self.register_file(
            "model.ifc",
            original
        )

        self.activate_version(
            version["id"]
        )

        self.save_project()

        path = self.root / "model.ifc"

        modified_contents = [
            b"WXYZ",
            b"Longer modified content",
            b""
        ]

        for content in modified_contents:
            with self.subTest(content=content):
                path.write_bytes(content)

                self.assert_rejected_file_inputs(
                    [
                        self.file_input("model.ifc")
                    ],
                    "FILE_VERSION_CONFLICT"
                )

                # The CLI must not restore or overwrite the file.

                self.assertEqual(
                    path.read_bytes(),
                    content
                )

        path.write_bytes(original)

        second = self.create_version(
            self.resource_id,
            [
                self.file_input("model.ifc")
            ]
        )

        self.assertEqual(
            second["number"],
            2
        )

        self.assert_valid_project()

    def test_path_conflicts_include_inactive_versions_and_other_scenes(self):
        original = b"Historical model"

        first = self.register_file(
            "historical.ifc",
            original
        )

        self.activate_version(
            first["id"]
        )

        second = self.register_file(
            "current.ifc",
            b"Current model"
        )

        self.activate_version(
            second["id"]
        )

        other_scene = self.create_scene(
            name="Building B"
        )

        other_resource = self.create_resource(
            other_scene["id"],
            name="Independent resource"
        )

        self.resource_id = other_resource["id"]

        self.save_project()

        self.write_file(
            "historical.ifc",
            b"Incompatible historical content"
        )

        self.assert_rejected_file_inputs(
            [
                self.file_input("historical.ifc")
            ],
            "FILE_VERSION_CONFLICT"
        )

        self.assert_valid_project()

    def test_hardlink_alias_detects_cross_version_content_conflict(self):
        original = b"Original model"

        version = self.register_file(
            "model.ifc",
            original
        )

        self.activate_version(
            version["id"]
        )

        target = self.root / "model.ifc"
        alias = self.root / "alias.ifc"

        self.create_hardlink(
            alias,
            target
        )

        self.save_project()

        alias.write_bytes(
            b"Incompatible model"
        )

        self.assert_rejected_file_inputs(
            [
                self.file_input("alias.ifc")
            ],
            "FILE_VERSION_CONFLICT"
        )

        target.write_bytes(original)

        self.assertTrue(
            self.call("resourceVerifyAll")["valid"]
        )

    # File verification statuses

    def test_file_verification_reports_exact_integrity_status(self):
        original = b"ABCD"

        version = self.register_file(
            "model.ifc",
            original
        )

        registered = version["files"][0]

        self.activate_version(
            version["id"]
        )

        previous_project = self.save_project()

        previous_version = self.call(
            "versionGet",
            id=version["id"]
        )

        path = self.root / "model.ifc"

        cases = [
            (
                original,
                "VALID",
                len(original),
                self.sha256(original)
            ),
            (
                b"WXYZ",
                "HASH_MISMATCH",
                4,
                self.sha256(b"WXYZ")
            ),
            (
                b"ABCDE",
                "SIZE_MISMATCH",
                5,
                None
            ),
            (
                b"",
                "SIZE_MISMATCH",
                0,
                None
            ),
            (
                None,
                "MISSING",
                None,
                None
            ),
            (
                original,
                "VALID",
                len(original),
                self.sha256(original)
            )
        ]

        for content, status, size, digest in cases:
            with self.subTest(status=status, content=content):
                if content is None:
                    path.unlink()
                else:
                    path.write_bytes(content)

                verification = self.verify_version(
                    version
                )

                self.assertEqual(
                    verification["valid"],
                    status == "VALID"
                )

                self.assert_file_verification(
                    verification["files"][0],
                    registered,
                    status,
                    actual_size=size,
                    actual_sha256=digest
                )

                self.assert_project_unchanged(
                    previous_project
                )

                self.assertEqual(
                    self.call(
                        "versionGet",
                        id=version["id"]
                    ),
                    previous_version
                )

                self.assert_valid_project()

    def test_verification_rejects_file_replaced_by_directory(self):
        version = self.register_file(
            "model.ifc",
            b"IFC model"
        )

        previous_project = self.save_project()

        path = self.root / "model.ifc"

        path.unlink()
        path.mkdir()

        verification = self.verify_version(
            version
        )

        self.assertFalse(
            verification["valid"]
        )

        self.assert_file_verification(
            verification["files"][0],
            version["files"][0],
            "INVALID_PATH"
        )

        self.assert_project_unchanged(
            previous_project
        )

    def test_verification_rejects_file_replaced_by_symbolic_link(self):
        content = b"IFC model"

        version = self.register_file(
            "model.ifc",
            content
        )

        previous_project = self.save_project()

        replacement = self.write_file(
            "replacement.ifc",
            content
        )

        path = self.root / "model.ifc"

        path.unlink()

        self.create_symlink(
            path,
            replacement
        )

        # Even identical content must not make a symbolic link valid.

        verification = self.verify_version(
            version
        )

        self.assertFalse(
            verification["valid"]
        )

        self.assert_file_verification(
            verification["files"][0],
            version["files"][0],
            "INVALID_PATH"
        )

        self.assert_project_unchanged(
            previous_project
        )

    def test_unreadable_file_is_reported_without_protocol_failure(self):
        if os.name == "nt":
            self.skipTest(
                "POSIX file permission test"
            )

        version = self.register_file(
            "model.ifc",
            b"IFC model"
        )

        previous_project = self.save_project()

        path = self.root / "model.ifc"

        previous_mode = path.stat().st_mode & 0o777

        try:
            path.chmod(0)

            # Privileged users may still be able to read the file.

            try:
                with path.open("rb"):
                    pass
            except PermissionError:
                pass
            else:
                self.skipTest(
                    "Current user can read permission-restricted files"
                )

            verification = self.verify_version(
                version
            )

            self.assertFalse(
                verification["valid"]
            )

            self.assert_file_verification(
                verification["files"][0],
                version["files"][0],
                "UNREADABLE"
            )

            self.assert_project_unchanged(
                previous_project
            )

        finally:
            path.chmod(previous_mode)

        self.assertTrue(
            self.verify_version(version)["valid"]
        )

    def test_unreadable_file_cannot_be_registered(self):
        if os.name == "nt":
            self.skipTest(
                "POSIX file permission test"
            )

        path = self.write_file(
            "unreadable.ifc",
            b"IFC model"
        )

        previous_mode = path.stat().st_mode & 0o777

        try:
            path.chmod(0)

            try:
                with path.open("rb"):
                    pass
            except PermissionError:
                pass
            else:
                self.skipTest(
                    "Current user can read permission-restricted files"
                )

            self.assert_rejected_file_inputs(
                [
                    self.file_input("unreadable.ifc")
                ],
                "FILE_READ_ERROR"
            )

        finally:
            path.chmod(previous_mode)

    # Multi-file verification

    def test_multifile_verification_reports_all_files(self):
        inputs = [
            ("valid.bin", b"ABCD"),
            ("missing.bin", b"EFGH"),
            ("size-mismatch.bin", b"IJKL"),
            ("hash-mismatch.bin", b"MNOP"),
            ("last-valid.bin", b"QRST")
        ]

        for path, content in inputs:
            self.write_file(path, content)

        version = self.create_version(
            self.resource_id,
            [
                self.file_input(path)
                for path, _ in inputs
            ]
        )

        previous_project = self.save_project()

        (self.root / "missing.bin").unlink()

        self.write_file(
            "size-mismatch.bin",
            b"Longer content"
        )

        self.write_file(
            "hash-mismatch.bin",
            b"WXYZ"
        )

        verification = self.verify_version(
            version
        )

        self.assertFalse(
            verification["valid"]
        )

        expected_statuses = [
            "VALID",
            "MISSING",
            "SIZE_MISMATCH",
            "HASH_MISMATCH",
            "VALID"
        ]

        self.assertEqual(
            [
                file["status"]
                for file in verification["files"]
            ],
            expected_statuses
        )

        self.assertEqual(
            [
                file["path"]
                for file in verification["files"]
            ],
            [
                file["path"]
                for file in version["files"]
            ]
        )

        self.assert_project_unchanged(
            previous_project
        )

        self.assert_valid_project()

    # Resource and project verification aggregation

    def test_resource_verification_includes_all_historical_versions(self):
        first = self.register_file(
            "model-v1.ifc",
            b"Initial model"
        )

        self.activate_version(
            first["id"]
        )

        second = self.register_file(
            "model-v2.ifc",
            b"Current model"
        )

        self.activate_version(
            second["id"]
        )

        third = self.register_file(
            "model-v3.ifc",
            b"Unsealed model"
        )

        previous_project = self.save_project()

        (self.root / "model-v1.ifc").unlink()

        result = self.call(
            "resourceVerify",
            id=self.resource_id
        )

        self.assertFalse(
            result["valid"]
        )

        self.assertEqual(
            [
                version["versionId"]
                for version in result["versions"]
            ],
            [
                first["id"],
                second["id"],
                third["id"]
            ]
        )

        self.assertEqual(
            [
                version["valid"]
                for version in result["versions"]
            ],
            [
                False,
                True,
                True
            ]
        )

        self.assertEqual(
            result["versions"][0]["files"][0]["status"],
            "MISSING"
        )

        active_only = self.call(
            "resourceVerify",
            id=self.resource_id,
            versionId=second["id"]
        )

        self.assertTrue(
            active_only["valid"]
        )

        self.assertEqual(
            len(active_only["versions"]),
            1
        )

        self.assert_project_unchanged(
            previous_project
        )

    def test_verify_all_aggregates_results_and_respects_scene_filter(self):
        first = self.register_file(
            "model-a.ifc",
            b"Model A"
        )

        second_scene = self.create_scene(
            name="Building B"
        )

        second_resource = self.create_resource(
            second_scene["id"],
            name="Building B model"
        )

        third_resource = self.create_resource(
            second_scene["id"],
            name="Empty resource"
        )

        empty_scene = self.create_scene(
            name="Empty building"
        )

        second = self.register_file(
            "model-b.ifc",
            b"Model B",
            resource_id=second_resource["id"]
        )

        previous_project = self.save_project()

        (self.root / "model-a.ifc").unlink()

        result = self.call(
            "resourceVerifyAll"
        )

        self.assertFalse(
            result["valid"]
        )

        self.assertEqual(
            len(result["resources"]),
            3
        )

        by_resource = {
            resource["resourceId"]: resource
            for resource in result["resources"]
        }

        self.assertFalse(
            by_resource[self.resource_id]["valid"]
        )

        self.assertTrue(
            by_resource[second_resource["id"]]["valid"]
        )

        self.assertEqual(
            by_resource[third_resource["id"]],
            {
                "resourceId": third_resource["id"],
                "valid": True,
                "versions": []
            }
        )

        ordered_ids = [
            resource["id"]
            for resource in self.call("resourceGetAll")
        ]

        self.assertEqual(
            [
                resource["resourceId"]
                for resource in result["resources"]
            ],
            ordered_ids
        )

        first_scene_result = self.call(
            "resourceVerifyAll",
            sceneId=self.scene["id"]
        )

        self.assertEqual(
            first_scene_result,
            {
                "valid": False,
                "resources": [
                    by_resource[self.resource_id]
                ]
            }
        )

        second_scene_result = self.call(
            "resourceVerifyAll",
            sceneId=second_scene["id"]
        )

        self.assertTrue(
            second_scene_result["valid"]
        )

        expected_ids = {
            second_resource["id"],
            third_resource["id"]
        }

        self.assertEqual(
            {
                resource["resourceId"]
                for resource in second_scene_result["resources"]
            },
            expected_ids
        )

        self.assertEqual(
            self.call(
                "resourceVerifyAll",
                sceneId=empty_scene["id"]
            ),
            {
                "valid": True,
                "resources": []
            }
        )

        self.assertEqual(
            by_resource[self.resource_id]["versions"][0]["versionId"],
            first["id"]
        )

        self.assertEqual(
            by_resource[second_resource["id"]]["versions"][0]["versionId"],
            second["id"]
        )

        self.assert_project_unchanged(
            previous_project
        )

    # Physical independence from manifest persistence

    def test_missing_external_files_do_not_prevent_manifest_loading(self):
        version = self.register_file(
            "model.ifc",
            b"IFC model"
        )

        self.activate_version(
            version["id"]
        )

        saved = self.save_project()

        (self.root / "model.ifc").unlink()

        self.restart_session()

        loaded = self.load_project()

        self.assertEqual(
            loaded["aasId"],
            saved["aasId"]
        )

        self.assertFalse(
            loaded["dirty"]
        )

        resource = self.call("resourceGetAll")[0]

        restored = self.get_versions(
            resource["id"]
        )[0]

        self.assertEqual(
            restored["files"],
            version["files"]
        )

        self.assertTrue(
            restored["active"]
        )

        self.assertTrue(
            restored["sealed"]
        )

        self.assert_valid_project()

        verification = self.verify_version(
            restored
        )

        self.assert_file_verification(
            verification["files"][0],
            restored["files"][0],
            "MISSING"
        )

        self.assertFalse(
            verification["valid"]
        )

        # Saving validates the manifest, not external file integrity.

        self.assertFalse(
            self.save_project()["dirty"]
        )

    def test_file_registration_does_not_copy_or_modify_external_files(self):
        content = bytes(range(256)) * 16

        path = self.write_file(
            "resources/model.raw",
            content
        )

        previous_paths = set(
            self.root.rglob("*")
        )

        previous_stat = path.stat()

        version = self.create_version(
            self.resource_id,
            [
                self.file_input("resources/model.raw")
            ]
        )

        self.activate_version(
            version["id"]
        )

        self.verify_version(version)

        self.assertEqual(
            set(self.root.rglob("*")),
            previous_paths
        )

        self.assertEqual(
            path.read_bytes(),
            content
        )

        self.assertEqual(
            path.stat().st_mtime_ns,
            previous_stat.st_mtime_ns
        )

        self.save_project()

        self.assertEqual(
            set(self.root.rglob("*")),
            previous_paths | {self.manifest}
        )

        self.assertEqual(
            path.read_bytes(),
            content
        )

        self.assertEqual(
            path.stat().st_mtime_ns,
            previous_stat.st_mtime_ns
        )


if __name__ == "__main__":
    unittest.main()