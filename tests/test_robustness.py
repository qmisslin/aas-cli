import copy
import json
import os
import stat
import unittest

from cli_test_utils import CliTestCase


class RobustnessTests(CliTestCase):

    DEPENDS_ON = "urn:aas-cli:relation:dependsOn"

    def setUp(self):
        super().setUp()

        self.create_project(
            name="Robustness project"
        )

        self.scene = self.create_scene(
            name="Reactor building"
        )

        self.geometry = self.create_resource(
            self.scene["id"],
            name="Geometry",
            resource_type="IFC"
        )

        self.radiation = self.create_resource(
            self.scene["id"],
            name="Radiation field",
            resource_type="RADIATION_FIELD"
        )

        self.write_file(
            "geometry.ifc",
            b"Geometry model"
        )

        self.write_file(
            "radiation.raw",
            bytes(range(256))
        )

        self.geometry_version = self.create_version(
            self.geometry["id"],
            [self.file_input("geometry.ifc")]
        )

        self.geometry_version = self.activate_version(
            self.geometry_version["id"]
        )

        self.radiation_version = self.create_version(
            self.radiation["id"],
            [self.file_input("radiation.raw")]
        )

        self.relationship = self.create_relationship(
            self.radiation_version["id"],
            self.geometry_version["id"],
            self.DEPENDS_ON
        )

        self.saved_project = self.save_project()
        self.document = self.read_manifest()

    # State preservation helpers

    def snapshot(self):
        resources = self.call("resourceGetAll")

        return {
            "project": self.call("projectGet"),
            "scenes": self.call("sceneGetAll"),
            "resources": resources,
            "versions": {
                resource["id"]: self.call(
                    "versionGetAll",
                    resourceId=resource["id"]
                )
                for resource in resources
            },
            "relationships": self.call("relationshipGetAll"),
            "ancestors": self.call(
                "provenanceGetAncestors",
                id=self.radiation_version["id"]
            ),
            "descendants": self.call(
                "provenanceGetDescendants",
                id=self.geometry_version["id"]
            ),
            "outdated": self.call("provenanceGetOutdated")
        }

    def assert_rejected_operation(self, command, code, **params):
        previous = self.snapshot()
        original_bytes = self.manifest.read_bytes()

        error = self.expect_error(
            command,
            code,
            **params
        )

        self.assertEqual(
            self.snapshot(),
            previous
        )

        self.assertEqual(
            self.manifest.read_bytes(),
            original_bytes
        )

        self.assertTrue(
            self.cli.is_running()
        )

        return error

    def assert_rejected_document(
        self,
        content,
        code,
        filename="invalid.aas.json"
    ):
        path = self.write_file(
            filename,
            content
        )

        previous = self.snapshot()

        original_bytes = self.manifest.read_bytes()
        candidate_bytes = path.read_bytes()

        error = self.expect_error(
            "load",
            code,
            path=str(path),
            discardChanges=True
        )

        self.assertEqual(
            self.snapshot(),
            previous
        )

        self.assertEqual(
            self.manifest.read_bytes(),
            original_bytes
        )

        self.assertEqual(
            path.read_bytes(),
            candidate_bytes
        )

        self.assertTrue(
            self.cli.is_running()
        )

        return error

    def assert_rejected_native_document(self, document, code):
        content = json.dumps(
            document,
            ensure_ascii=False
        ).encode("utf-8")

        return self.assert_rejected_document(
            content,
            code
        )

    # Malformed manifest parsing

    def test_malformed_manifest_json_is_rejected(self):
        valid_content = self.manifest.read_bytes()

        invalid_documents = [
            b"",
            b" \t\r\n",
            b"{",
            b"{invalid}",
            b'{"submodels":',
            b'{"submodels":[],}',
            b'{"submodels":[] /* comment */}',
            b'{"value":NaN}',
            b'{"value":Infinity}',
            b'{"value":"\\q"}',
            b'{"value":"\\uD800"}',
            valid_content[:len(valid_content) // 2],
            valid_content + b"{}",
            valid_content + b"unexpected trailing content"
        ]

        for content in invalid_documents:
            with self.subTest(content=content[:100]):
                self.assert_rejected_document(
                    content,
                    "AAS_PARSE_ERROR"
                )

        self.assert_valid_project()

    def test_non_object_manifest_roots_are_rejected(self):
        invalid_documents = [
            b"null",
            b"true",
            b"false",
            b"42",
            b"3.14",
            b'"AAS project"',
            b"[]",
            b"[{}]"
        ]

        for content in invalid_documents:
            with self.subTest(content=content):
                self.assert_rejected_document(
                    content,
                    "AAS_PARSE_ERROR"
                )

    def test_invalid_manifest_utf8_is_rejected(self):
        invalid_documents = [
            b'{"value":"\xff"}',
            b'{"value":"\xc3"}',
            b'{"value":"\xc0\xaf"}',
            b'{"value":"\xed\xa0\x80"}'
        ]

        for content in invalid_documents:
            with self.subTest(content=content):
                self.assert_rejected_document(
                    content,
                    "AAS_PARSE_ERROR"
                )

    def test_duplicate_manifest_json_keys_are_rejected(self):
        valid_content = json.dumps(
            self.document,
            ensure_ascii=False,
            separators=(",", ":")
        ).encode("utf-8")

        root_duplicate = (
            b'{"submodels":[],' +
            valid_content[1:]
        )

        nested_duplicate = valid_content.replace(
            b'"assetKind":"Instance"',
            b'"assetKind":"Instance","assetKind":"Instance"',
            1
        )

        escaped_duplicate = valid_content.replace(
            b'"assetKind":"Instance"',
            b'"assetKind":"Instance","\\u0061ssetKind":"Instance"',
            1
        )

        cases = [
            (
                root_duplicate,
                "submodels"
            ),
            (
                nested_duplicate,
                "assetKind"
            ),
            (
                escaped_duplicate,
                "assetKind"
            )
        ]

        for content, field in cases:
            with self.subTest(field=field):
                self.assertNotEqual(
                    content,
                    valid_content
                )

                error = self.assert_rejected_document(
                    content,
                    "AAS_PARSE_ERROR"
                )

                self.assertEqual(
                    error["details"]["field"],
                    field
                )

        self.assert_valid_project()

    # Valid JSON incompatible with native AAS

    def test_invalid_native_json_field_types_are_rejected(self):
        cases = [
            ("assetAdministrationShells", {}),
            ("assetAdministrationShells", "invalid"),
            ("assetAdministrationShells", [42]),
            ("submodels", {}),
            ("submodels", "invalid"),
            ("submodels", [False])
        ]

        for field, value in cases:
            with self.subTest(field=field, value=value):
                document = copy.deepcopy(
                    self.document
                )

                document[field] = value

                self.assert_rejected_native_document(
                    document,
                    "AAS_PARSE_ERROR"
                )

    def test_invalid_native_enum_values_are_rejected(self):
        document = copy.deepcopy(
            self.document
        )

        document[
            "assetAdministrationShells"
        ][0]["assetInformation"]["assetKind"] = "InvalidAssetKind"

        self.assert_rejected_native_document(
            document,
            "AAS_PARSE_ERROR"
        )

    def test_invalid_native_model_type_is_rejected(self):
        document = copy.deepcopy(
            self.document
        )

        document["submodels"][0]["modelType"] = (
            "UnsupportedSubmodelType"
        )

        self.assert_rejected_native_document(
            document,
            "AAS_PARSE_ERROR"
        )

    def test_native_property_values_cannot_use_json_type_coercion(self):
        for value in [42, True, [], {}]:
            with self.subTest(value=value):
                document = copy.deepcopy(
                    self.document
                )

                information = next(
                    submodel
                    for submodel in document["submodels"]
                    if submodel["idShort"] == "ProjectInformation"
                )

                name_property = next(
                    element
                    for element in information["submodelElements"]
                    if element["idShort"] == "Name"
                )

                name_property["value"] = value

                self.assert_rejected_native_document(
                    document,
                    "AAS_PARSE_ERROR"
                )

    def test_unsupported_native_fields_are_not_silently_discarded(self):
        documents = []

        root_extension = copy.deepcopy(
            self.document
        )

        root_extension["unsupportedFutureField"] = {
            "importantData": "Must not be discarded"
        }

        documents.append(root_extension)

        nested_extension = copy.deepcopy(
            self.document
        )

        nested_extension[
            "assetAdministrationShells"
        ][0]["unsupportedFutureField"] = "Must not be discarded"

        documents.append(nested_extension)

        for document in documents:
            with self.subTest(document=document):
                path = self.root / "unsupported.aas.json"

                self.write_manifest(
                    document,
                    path=path
                )

                previous = self.snapshot()
                candidate_bytes = path.read_bytes()
                original_bytes = self.manifest.read_bytes()

                response = self.cli.request(
                    "load",
                    {
                        "path": str(path),
                        "discardChanges": True
                    }
                )

                self.assertIs(
                    response["ok"],
                    False,
                    response
                )

                # Depending on the SDK, unsupported fields can be
                # rejected during deserialization or preservation checks.

                self.assertIn(
                    response["error"]["code"],
                    {
                        "AAS_PARSE_ERROR",
                        "UNSUPPORTED_METAMODEL"
                    }
                )

                self.assertEqual(
                    self.snapshot(),
                    previous
                )

                self.assertEqual(
                    path.read_bytes(),
                    candidate_bytes
                )

                self.assertEqual(
                    self.manifest.read_bytes(),
                    original_bytes
                )

        self.assert_valid_project()

    # Unsupported document formats

    def test_xml_and_aasx_extensions_are_rejected(self):
        cases = [
            (
                "project.xml",
                b"<?xml version='1.0'?><environment/>"
            ),
            (
                "project.XML",
                b"<environment/>"
            ),
            (
                "project.aasx",
                b"PK\x03\x04"
            ),
            (
                "project.AASX",
                b"PK\x03\x04"
            )
        ]

        for filename, content in cases:
            with self.subTest(filename=filename):
                self.assert_rejected_document(
                    content,
                    "UNSUPPORTED_FORMAT",
                    filename=filename
                )

    def test_unsupported_formats_are_detected_by_content(self):
        cases = [
            b"<?xml version='1.0'?><environment/>",
            b" \t\r\n<environment/>",
            b"\xef\xbb\xbf<environment/>",
            b"PK\x03\x04",
            b"PK\x05\x06",
            b"PK\x07\x08"
        ]

        for content in cases:
            with self.subTest(content=content):
                self.assert_rejected_document(
                    content,
                    "UNSUPPORTED_FORMAT",
                    filename="disguised.aas.json"
                )

        self.assert_valid_project()

    # Supported JSON encoding variations

    def test_utf8_bom_and_surrounding_whitespace_are_accepted(self):
        original = self.manifest.read_bytes()

        destination = self.write_file(
            "encoded.aas.json",
            b"\xef\xbb\xbf \t\r\n" +
            original +
            b"\r\n\t "
        )

        loaded = self.load_project(
            path=destination
        )

        self.assertEqual(
            loaded["aasId"],
            self.saved_project["aasId"]
        )

        self.assertEqual(
            loaded["globalAssetId"],
            self.saved_project["globalAssetId"]
        )

        self.assertEqual(
            loaded["name"],
            self.saved_project["name"]
        )

        self.assertFalse(
            loaded["dirty"]
        )

        self.assertEqual(
            len(self.call("sceneGetAll")),
            1
        )

        self.assertEqual(
            len(self.call("resourceGetAll")),
            2
        )

        self.assertEqual(
            len(self.call("relationshipGetAll")),
            1
        )

        self.assert_valid_project()

        self.save_project(
            path=destination
        )

        self.assertFalse(
            destination.read_bytes().startswith(
                b"\xef\xbb\xbf"
            )
        )

        self.assertEqual(
            self.read_manifest(path=destination),
            self.document
        )

    # Filesystem input errors

    def test_load_rejects_non_regular_manifest_paths(self):
        directory = self.root / "directory.aas.json"

        directory.mkdir()

        self.assert_rejected_operation(
            "load",
            "INVALID_FILE_PATH",
            path=str(directory),
            discardChanges=True
        )

    def test_load_rejects_symbolic_link_to_valid_manifest(self):
        destination = self.root / "linked.aas.json"

        try:
            destination.symlink_to(
                self.manifest
            )
        except (OSError, NotImplementedError) as error:
            self.skipTest(
                f"Symbolic links unavailable: {error}"
            )

        self.assert_rejected_operation(
            "load",
            "INVALID_FILE_PATH",
            path=str(destination),
            discardChanges=True
        )

        self.assertTrue(
            destination.is_symlink()
        )

    def test_unreadable_manifest_preserves_current_session(self):
        if os.name == "nt":
            self.skipTest(
                "POSIX file permission test"
            )

        destination = self.write_file(
            "unreadable.aas.json",
            self.manifest.read_bytes()
        )

        original_mode = stat.S_IMODE(
            destination.stat().st_mode
        )

        try:
            destination.chmod(0)

            try:
                with destination.open("rb"):
                    pass
            except PermissionError:
                pass
            else:
                self.skipTest(
                    "Current user can read permission-restricted files"
                )

            self.assert_rejected_operation(
                "load",
                "FILE_READ_ERROR",
                path=str(destination),
                discardChanges=True
            )

        finally:
            destination.chmod(
                original_mode
            )

        self.assert_valid_project()

    def test_manifest_paths_with_null_bytes_are_rejected(self):
        commands = [
            (
                "create",
                {
                    "path": str(self.root / "invalid") + "\0.json",
                    "name": "Invalid project",
                    "discardChanges": True
                }
            ),
            (
                "load",
                {
                    "path": str(self.manifest) + "\0",
                    "discardChanges": True
                }
            ),
            (
                "save",
                {
                    "path": str(self.manifest) + "\0",
                    "overwrite": True
                }
            )
        ]

        for command, params in commands:
            with self.subTest(command=command):
                self.assert_rejected_operation(
                    command,
                    "INVALID_FILE_PATH",
                    **params
                )

    # Large but valid inputs

    def test_large_metadata_survives_transport_and_persistence(self):
        # Exercise JSONL framing, UTF-8 conversion and native
        # serialization with a payload larger than typical pipe buffers.

        description = (
            "Radiological assessment — Évaluation — 東京\n"
            "Simulation results and provenance metadata.\n"
        ) * 4096

        updated = self.call(
            "projectUpdate",
            description=description
        )

        self.assertEqual(
            updated["description"],
            description
        )

        self.assertEqual(
            self.call("projectGet")["description"],
            description
        )

        self.save_project()

        self.restart_session()

        loaded = self.load_project()

        self.assertEqual(
            loaded["description"],
            description
        )

        self.assert_valid_project()

    # Invalid operations on immutable data

    def test_unsupported_destructive_commands_have_no_side_effects(self):
        commands = [
            (
                "versionDelete",
                {
                    "id": self.geometry_version["id"]
                }
            ),
            (
                "versionUpdate",
                {
                    "id": self.geometry_version["id"],
                    "description": "Modified history"
                }
            ),
            (
                "versionDeactivate",
                {
                    "id": self.geometry_version["id"]
                }
            ),
            (
                "versionUnseal",
                {
                    "id": self.geometry_version["id"]
                }
            ),
            (
                "resourceMove",
                {
                    "id": self.geometry["id"]
                }
            ),
            (
                "projectDelete",
                {}
            )
        ]

        previous = self.snapshot()

        for command, params in commands:
            with self.subTest(command=command):
                self.expect_error(
                    command,
                    "UNKNOWN_COMMAND",
                    **params
                )

        self.assertEqual(
            self.snapshot(),
            previous
        )

        self.assertTrue(
            self.call("resourceVerifyAll")["valid"]
        )

        self.assert_valid_project()

    # Error recovery across multiple subsystems

    def test_mixed_failures_preserve_model_and_indexes(self):
        corrupted = self.write_file(
            "corrupted.aas.json",
            b"{invalid JSON"
        )

        occupied = self.write_file(
            "occupied.aas.json",
            b"Protected existing content"
        )

        # Keep a pending mutation in memory while exercising failures.

        self.call(
            "projectUpdate",
            name="Unsaved project name"
        )

        failures = [
            (
                "unknownCommand",
                "UNKNOWN_COMMAND",
                {}
            ),
            (
                "sceneUpdate",
                "INVALID_PARAMETERS",
                {
                    "id": self.scene["id"],
                    "name": None
                }
            ),
            (
                "resourceGet",
                "INVALID_ENTITY_TYPE",
                {
                    "id": self.scene["id"]
                }
            ),
            (
                "versionGet",
                "ENTITY_NOT_FOUND",
                {
                    "id": "unknown-version"
                }
            ),
            (
                "sceneDelete",
                "SCENE_NOT_EMPTY",
                {
                    "id": self.scene["id"]
                }
            ),
            (
                "resourceDelete",
                "RESOURCE_HAS_VERSIONS",
                {
                    "id": self.geometry["id"]
                }
            ),
            (
                "versionCreate",
                "FILE_NOT_FOUND",
                {
                    "resourceId": self.geometry["id"],
                    "files": [
                        self.file_input("missing.ifc")
                    ]
                }
            ),
            (
                "relationshipCreate",
                "DUPLICATE_RELATION",
                {
                    "sourceId": self.radiation_version["id"],
                    "targetId": self.geometry_version["id"],
                    "type": self.DEPENDS_ON
                }
            ),
            (
                "relationshipUpdate",
                "INVALID_RELATION",
                {
                    "id": self.relationship["id"],
                    "targetId": self.radiation_version["id"]
                }
            ),
            (
                "load",
                "AAS_PARSE_ERROR",
                {
                    "path": str(corrupted),
                    "discardChanges": True
                }
            ),
            (
                "save",
                "FILE_ALREADY_EXISTS",
                {
                    "path": str(occupied)
                }
            ),
            (
                "exit",
                "UNSAVED_CHANGES",
                {}
            )
        ]

        previous = self.snapshot()

        for _ in range(3):
            for command, code, params in failures:
                with self.subTest(command=command, code=code):
                    self.expect_error(
                        command,
                        code,
                        **params
                    )

                    self.assertEqual(
                        self.snapshot(),
                        previous
                    )

                    self.assertTrue(
                        self.cli.is_running()
                    )

        self.assertTrue(
            self.call("projectGet")["dirty"]
        )

        self.assertEqual(
            occupied.read_bytes(),
            b"Protected existing content"
        )

        self.assertEqual(
            corrupted.read_bytes(),
            b"{invalid JSON"
        )

        self.assertTrue(
            self.call("resourceVerifyAll")["valid"]
        )

        self.assert_valid_project()

        # Successful mutations must still work after repeated failures.

        self.call(
            "relationshipUpdate",
            id=self.relationship["id"],
            type="http://www.w3.org/ns/prov#wasDerivedFrom"
        )

        activated = self.activate_version(
            self.radiation_version["id"]
        )

        self.assertTrue(
            activated["sealed"]
        )

        saved = self.save_project()

        self.assertFalse(
            saved["dirty"]
        )

        self.restart_session()

        loaded = self.load_project()

        self.assertEqual(
            loaded["name"],
            "Unsaved project name"
        )

        self.assertEqual(
            len(self.call("relationshipGetAll")),
            1
        )

        self.assertFalse(
            self.call("relationshipGetAll")[0]["editable"]
        )

        self.assertTrue(
            self.call("resourceVerifyAll")["valid"]
        )

        self.assert_valid_project()

    def test_repeated_failed_loads_do_not_prevent_valid_load(self):
        previous = self.snapshot()

        invalid_documents = [
            b"{invalid",
            b"[]",
            b'{"submodels":42}',
            b"<environment/>",
            b"PK\x03\x04"
        ]

        for index, content in enumerate(invalid_documents):
            path = self.write_file(
                f"invalid-{index}.aas.json",
                content
            )

            response = self.cli.request(
                "load",
                {
                    "path": str(path),
                    "discardChanges": True
                }
            )

            self.assertIs(
                response["ok"],
                False
            )

            self.assertEqual(
                self.snapshot(),
                previous
            )

        loaded = self.load_project()

        self.assertEqual(
            loaded["aasId"],
            self.saved_project["aasId"]
        )

        self.assertFalse(
            loaded["dirty"]
        )

        self.expect_error(
            "sceneGet",
            "ENTITY_NOT_FOUND",
            id=self.scene["id"]
        )

        self.assertEqual(
            len(self.call("sceneGetAll")),
            1
        )

        self.assertEqual(
            len(self.call("resourceGetAll")),
            2
        )

        self.assertEqual(
            len(self.call("relationshipGetAll")),
            1
        )

        self.assert_valid_project()


if __name__ == "__main__":
    unittest.main()