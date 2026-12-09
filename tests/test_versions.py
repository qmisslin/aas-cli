import unittest

from cli_test_utils import CliTestCase


class VersionTests(CliTestCase):

    VERSION_FIELDS = {
        "id",
        "globalId",
        "resourceId",
        "number",
        "description",
        "createdAt",
        "createdBy",
        "active",
        "sealed",
        "files"
    }

    FILE_FIELDS = {
        "path",
        "contentType",
        "role",
        "size",
        "sha256"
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

    # Version helpers

    def register_version(
        self,
        path,
        content=b"IFC model",
        resource_id=None,
        description="",
        created_by=None
    ):
        self.write_file(
            path,
            content
        )

        return self.create_version(
            self.resource_id if resource_id is None else resource_id,
            [
                self.file_input(
                    path,
                    role="MODEL"
                )
            ],
            description=description,
            created_by=created_by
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

    def get_resource(self):
        return self.call(
            "resourceGet",
            id=self.resource_id
        )

    def assert_version_state(
        self,
        original,
        active,
        sealed
    ):
        current = self.call(
            "versionGet",
            id=original["id"]
        )

        expected = {
            **original,
            "active": active,
            "sealed": sealed
        }

        self.assertEqual(
            current,
            expected
        )

        return current

    def assert_active_version(self, version_id):
        resource = self.get_resource()

        self.assertEqual(
            resource["activeVersionId"],
            version_id
        )

        active_versions = [
            version
            for version in self.get_versions()
            if version["active"]
        ]

        if version_id is None:
            self.assertEqual(
                active_versions,
                []
            )
        else:
            self.assertEqual(
                len(active_versions),
                1
            )

            self.assertEqual(
                active_versions[0]["id"],
                version_id
            )

            self.assertTrue(
                active_versions[0]["sealed"]
            )

    # Version creation and retrieval

    def test_version_creation_result_structure(self):
        content = b"Initial IFC model"

        version = self.register_version(
            "model-v1.ifc",
            content=content,
            description="Initial geometry model",
            created_by="Integration test"
        )

        self.assertEqual(
            set(version),
            self.VERSION_FIELDS
        )

        self.assertEqual(
            version["resourceId"],
            self.resource_id
        )

        self.assertIs(
            type(version["number"]),
            int
        )

        self.assertEqual(
            version["number"],
            1
        )

        self.assertEqual(
            version["description"],
            "Initial geometry model"
        )

        self.assertEqual(
            version["createdBy"],
            "Integration test"
        )

        self.assertIs(
            version["active"],
            False
        )

        self.assertIs(
            version["sealed"],
            False
        )

        self.assertRegex(
            version["createdAt"],
            r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$"
        )

        self.assertEqual(
            len(version["files"]),
            1
        )

        file = version["files"][0]

        self.assertEqual(
            set(file),
            self.FILE_FIELDS
        )

        self.assertEqual(
            file["path"],
            "model-v1.ifc"
        )

        self.assertEqual(
            file["contentType"],
            "application/octet-stream"
        )

        self.assertEqual(
            file["role"],
            "MODEL"
        )

        self.assertIs(
            type(file["size"]),
            int
        )

        self.assertEqual(
            file["size"],
            len(content)
        )

        self.assertRegex(
            file["sha256"],
            r"^[a-f0-9]{64}$"
        )

        self.assertEqual(
            self.call(
                "versionGet",
                id=version["id"]
            ),
            version
        )

        self.assertEqual(
            self.get_versions(),
            [version]
        )

        resource = self.get_resource()

        self.assertEqual(
            resource["versionIds"],
            [version["id"]]
        )

        self.assert_active_version(None)

        self.assert_valid_project()

    def test_version_creation_defaults_and_nullable_fields(self):
        self.write_file(
            "model.ifc",
            b"IFC model"
        )

        cases = [
            {},
            {
                "description": "",
                "createdBy": None
            }
        ]

        for params in cases:
            with self.subTest(params=params):
                version = self.call(
                    "versionCreate",
                    resourceId=self.resource_id,
                    files=[
                        {
                            "path": "model.ifc",
                            "contentType": "application/octet-stream"
                        }
                    ],
                    **params
                )

                self.assertEqual(
                    version["description"],
                    ""
                )

                self.assertIsNone(
                    version["createdBy"]
                )

                self.assertIsNone(
                    version["files"][0]["role"]
                )

                self.assertFalse(
                    version["active"]
                )

                self.assertFalse(
                    version["sealed"]
                )

        self.assert_valid_project()

    def test_version_metadata_preserves_unicode_and_whitespace(self):
        description = (
            "  Version géométrique — 東京\n"
            "Radiological assessment: α, β, γ  "
        )

        created_by = "  Équipe de simulation — Δοκιμή  "

        version = self.register_version(
            "model.ifc",
            description=description,
            created_by=created_by
        )

        self.assertEqual(
            version["description"],
            description
        )

        self.assertEqual(
            version["createdBy"],
            created_by
        )

        self.save_project()

        self.load_project()

        resource = self.call("resourceGetAll")[0]

        restored = self.get_versions(
            resource["id"]
        )[0]

        self.assertEqual(
            restored["description"],
            description
        )

        self.assertEqual(
            restored["createdBy"],
            created_by
        )

        self.assert_valid_project()

    # Version numbering

    def test_version_numbers_are_sequential_and_resource_local(self):
        second_resource = self.create_resource(
            self.scene["id"],
            name="Additional model"
        )

        first_versions = []
        second_versions = []

        for number in range(1, 13):
            first = self.register_version(
                f"first/model-v{number}.ifc",
                content=f"First resource version {number}"
            )

            first_versions.append(first)

            self.assertEqual(
                first["number"],
                number
            )

            if number <= 3:
                second = self.register_version(
                    f"second/model-v{number}.ifc",
                    content=f"Second resource version {number}",
                    resource_id=second_resource["id"]
                )

                second_versions.append(second)

                self.assertEqual(
                    second["number"],
                    number
                )

        # Numerical ordering must remain correct beyond version 9.

        self.assertEqual(
            self.get_versions(),
            first_versions
        )

        self.assertEqual(
            self.get_versions(second_resource["id"]),
            second_versions
        )

        self.assertEqual(
            self.get_resource()["versionIds"],
            [
                version["id"]
                for version in first_versions
            ]
        )

        self.assertEqual(
            self.call(
                "resourceGet",
                id=second_resource["id"]
            )["versionIds"],
            [
                version["id"]
                for version in second_versions
            ]
        )

        self.assert_active_version(None)

        self.assert_valid_project()

    def test_version_numbering_continues_after_reload(self):
        first = self.register_version(
            "model-v1.ifc"
        )

        second = self.register_version(
            "model-v2.ifc"
        )

        self.save_project()

        self.load_project()

        restored_resource = self.call(
            "resourceGetAll"
        )[0]

        self.resource_id = restored_resource["id"]

        third = self.register_version(
            "model-v3.ifc"
        )

        versions = self.get_versions()

        self.assertEqual(
            [
                version["number"]
                for version in versions
            ],
            [1, 2, 3]
        )

        self.assertEqual(
            [
                version["globalId"]
                for version in versions
            ],
            [
                first["globalId"],
                second["globalId"],
                third["globalId"]
            ]
        )

        self.assert_valid_project()

    # Multi-file versions

    def test_multifile_version_preserves_input_order_and_metadata(self):
        resource = self.create_resource(
            self.scene["id"],
            name="Radiation field",
            resource_type="RADIATION_FIELD"
        )

        inputs = [
            self.file_input(
                "radiation/field.mhd",
                content_type="text/plain",
                role="HEADER"
            ),
            self.file_input(
                "radiation/field.raw",
                content_type="application/octet-stream",
                role="VOLUME"
            ),
            self.file_input(
                "radiation/metadata.json",
                content_type="application/json",
                role=None
            )
        ]

        contents = [
            b"Radiation field header",
            b"\x00\x01\x02\x03\xff",
            b'{"simulation":"test"}'
        ]

        for file, content in zip(inputs, contents):
            self.write_file(
                file["path"],
                content
            )

        version = self.create_version(
            resource["id"],
            inputs
        )

        self.assertEqual(
            len(version["files"]),
            len(inputs)
        )

        for expected, actual, content in zip(
            inputs,
            version["files"],
            contents
        ):
            with self.subTest(path=expected["path"]):
                self.assertEqual(
                    set(actual),
                    self.FILE_FIELDS
                )

                for field in [
                    "path",
                    "contentType",
                    "role"
                ]:
                    self.assertEqual(
                        actual[field],
                        expected[field]
                    )

                self.assertEqual(
                    actual["size"],
                    len(content)
                )

        self.assertEqual(
            version["number"],
            1
        )

        activated = self.activate_version(
            version["id"]
        )

        self.assertEqual(
            activated,
            {
                **version,
                "active": True,
                "sealed": True
            }
        )

        self.assertEqual(
            self.call(
                "resourceGet",
                id=resource["id"]
            )["activeVersionId"],
            version["id"]
        )

        self.assert_valid_project()

    # Creation parameter validation

    def test_invalid_version_creation_parameters(self):
        self.write_file(
            "model.ifc",
            b"IFC model"
        )

        previous_project = self.save_project()

        previous_resource = self.get_resource()

        valid_parameters = {
            "resourceId": self.resource_id,
            "files": [
                self.file_input("model.ifc")
            ]
        }

        invalid_parameters = [
            {},
            {"resourceId": self.resource_id},
            {"files": valid_parameters["files"]}
        ]

        invalid_overrides = [
            {"resourceId": ""},
            {"resourceId": None},
            {"resourceId": 42},
            {"files": []},
            {"files": None},
            {"files": {}},
            {"files": "model.ifc"},
            {"files": [None]},
            {"files": ["model.ifc"]},
            {"description": None},
            {"description": 42},
            {"createdBy": ""},
            {"createdBy": 42},
            {"createdBy": True},
            {"createdBy": []},
            {"createdBy": {}},
            {"unknown": True}
        ]

        invalid_parameters.extend(
            {
                **valid_parameters,
                **overrides
            }
            for overrides in invalid_overrides
        )

        for params in invalid_parameters:
            with self.subTest(params=params):
                self.expect_error(
                    "versionCreate",
                    "INVALID_PARAMETERS",
                    **params
                )

        self.assertEqual(
            self.get_versions(),
            []
        )

        self.assertEqual(
            self.get_resource(),
            previous_resource
        )

        self.assert_project_unchanged(
            previous_project
        )

        self.assert_valid_project()

    def test_version_operations_require_existing_resource(self):
        self.write_file(
            "model.ifc",
            b"IFC model"
        )

        previous_project = self.save_project()

        cases = [
            (
                "unknown-resource",
                "ENTITY_NOT_FOUND"
            ),
            (
                self.scene["id"],
                "INVALID_ENTITY_TYPE"
            )
        ]

        for resource_id, code in cases:
            with self.subTest(resource_id=resource_id):
                self.expect_error(
                    "versionCreate",
                    code,
                    resourceId=resource_id,
                    files=[
                        self.file_input("model.ifc")
                    ]
                )

                self.expect_error(
                    "versionGetAll",
                    code,
                    resourceId=resource_id
                )

        self.assertEqual(
            self.get_versions(),
            []
        )

        self.assert_project_unchanged(
            previous_project
        )

    # Creation atomicity

    def test_failed_multifile_creation_does_not_consume_version_number(self):
        first = self.register_version(
            "model-v1.ifc"
        )

        first = self.activate_version(
            first["id"]
        )

        self.write_file(
            "model-v2.ifc",
            b"Second IFC model"
        )

        previous_project = self.save_project()

        previous_resource = self.get_resource()

        previous_versions = self.get_versions()

        self.expect_error(
            "versionCreate",
            "FILE_NOT_FOUND",
            resourceId=self.resource_id,
            files=[
                self.file_input("model-v2.ifc"),
                self.file_input("missing.json")
            ]
        )

        self.assertEqual(
            self.get_versions(),
            previous_versions
        )

        self.assertEqual(
            self.get_resource(),
            previous_resource
        )

        self.assert_project_unchanged(
            previous_project
        )

        self.assert_active_version(
            first["id"]
        )

        self.write_file(
            "missing.json",
            b'{"metadata":"available"}'
        )

        second = self.create_version(
            self.resource_id,
            [
                self.file_input("model-v2.ifc"),
                self.file_input(
                    "missing.json",
                    content_type="application/json"
                )
            ]
        )

        self.assertEqual(
            second["number"],
            2
        )

        self.assertEqual(
            self.get_versions(),
            [
                first,
                second
            ]
        )

        self.assert_active_version(
            first["id"]
        )

        self.assert_valid_project()

    # Version lifecycle

    def test_creating_new_version_preserves_existing_active_version(self):
        first = self.register_version(
            "model-v1.ifc"
        )

        first = self.activate_version(
            first["id"]
        )

        second = self.register_version(
            "model-v2.ifc"
        )

        third = self.register_version(
            "model-v3.ifc"
        )

        self.assertEqual(
            self.get_versions(),
            [
                first,
                second,
                third
            ]
        )

        self.assert_active_version(
            first["id"]
        )

        for version in [second, third]:
            self.assertFalse(
                version["active"]
            )

            self.assertFalse(
                version["sealed"]
            )

        self.assert_valid_project()

    def test_activation_and_reactivation_preserve_historical_versions(self):
        first = self.register_version(
            "model-v1.ifc",
            description="Initial model"
        )

        second = self.register_version(
            "model-v2.ifc",
            description="Updated model"
        )

        third = self.register_version(
            "model-v3.ifc",
            description="Latest model"
        )

        versions = [
            first,
            second,
            third
        ]

        sealed_ids = set()

        # Activating a version seals it permanently.
        # Reactivation must not alter numbering or file metadata.

        for selected in [
            first,
            second,
            third,
            first,
            third,
            second
        ]:
            with self.subTest(
                selected=selected["number"]
            ):
                activated = self.activate_version(
                    selected["id"]
                )

                sealed_ids.add(
                    selected["id"]
                )

                self.assertEqual(
                    activated,
                    {
                        **selected,
                        "active": True,
                        "sealed": True
                    }
                )

                self.assert_active_version(
                    selected["id"]
                )

                for original in versions:
                    self.assert_version_state(
                        original,
                        active=(
                            original["id"] ==
                            selected["id"]
                        ),
                        sealed=(
                            original["id"] in
                            sealed_ids
                        )
                    )

                self.assertEqual(
                    self.get_resource()["versionIds"],
                    [
                        version["id"]
                        for version in versions
                    ]
                )

        self.assertEqual(
            len(self.get_versions()),
            3
        )

        self.assert_valid_project()

    def test_activating_newer_version_does_not_seal_skipped_versions(self):
        first = self.register_version(
            "model-v1.ifc"
        )

        second = self.register_version(
            "model-v2.ifc"
        )

        third = self.register_version(
            "model-v3.ifc"
        )

        self.activate_version(
            third["id"]
        )

        self.assert_version_state(
            first,
            active=False,
            sealed=False
        )

        self.assert_version_state(
            second,
            active=False,
            sealed=False
        )

        self.assert_version_state(
            third,
            active=True,
            sealed=True
        )

        self.activate_version(
            first["id"]
        )

        self.assert_version_state(
            first,
            active=True,
            sealed=True
        )

        self.assert_version_state(
            second,
            active=False,
            sealed=False
        )

        self.assert_version_state(
            third,
            active=False,
            sealed=True
        )

        self.assert_valid_project()

    def test_activation_is_independent_between_resources(self):
        second_resource = self.create_resource(
            self.scene["id"],
            name="Additional model"
        )

        first = self.register_version(
            "first/model-v1.ifc"
        )

        second = self.register_version(
            "second/model-v1.ifc",
            resource_id=second_resource["id"]
        )

        first_active = self.activate_version(
            first["id"]
        )

        second_active = self.activate_version(
            second["id"]
        )

        self.assertEqual(
            self.call(
                "versionGet",
                id=first["id"]
            ),
            first_active
        )

        self.assertEqual(
            self.call(
                "versionGet",
                id=second["id"]
            ),
            second_active
        )

        self.assertEqual(
            self.get_resource()["activeVersionId"],
            first["id"]
        )

        self.assertEqual(
            self.call(
                "resourceGet",
                id=second_resource["id"]
            )["activeVersionId"],
            second["id"]
        )

        self.assert_valid_project()

    # Activation atomicity

    def test_failed_activation_preserves_previous_active_version(self):
        first = self.register_version(
            "model-v1.ifc"
        )

        first = self.activate_version(
            first["id"]
        )

        second = self.register_version(
            "model-v2.ifc",
            content=b"Second IFC model"
        )

        previous_project = self.save_project()

        previous_resource = self.get_resource()

        previous_versions = self.get_versions()

        path = self.root / "model-v2.ifc"

        path.write_bytes(
            b"Corrupted content"
        )

        self.expect_error(
            "versionActivate",
            "FILE_INTEGRITY_ERROR",
            id=second["id"]
        )

        self.assertEqual(
            self.get_versions(),
            previous_versions
        )

        self.assertEqual(
            self.get_resource(),
            previous_resource
        )

        self.assert_project_unchanged(
            previous_project
        )

        self.assert_version_state(
            second,
            active=False,
            sealed=False
        )

        self.assert_active_version(
            first["id"]
        )

        # Structural validation does not read external files.

        self.assert_valid_project()

        path.write_bytes(
            b"Second IFC model"
        )

        self.activate_version(
            second["id"]
        )

        self.assert_version_state(
            first,
            active=False,
            sealed=True
        )

        self.assert_version_state(
            second,
            active=True,
            sealed=True
        )

        self.assert_valid_project()

    def test_active_version_is_verified_on_reactivation(self):
        version = self.register_version(
            "model.ifc"
        )

        version = self.activate_version(
            version["id"]
        )

        previous_project = self.save_project()

        previous_resource = self.get_resource()

        path = self.root / "model.ifc"

        path.unlink()

        self.expect_error(
            "versionActivate",
            "FILE_INTEGRITY_ERROR",
            id=version["id"]
        )

        self.assertEqual(
            self.call(
                "versionGet",
                id=version["id"]
            ),
            version
        )

        self.assertEqual(
            self.get_resource(),
            previous_resource
        )

        self.assert_project_unchanged(
            previous_project
        )

        self.assert_active_version(
            version["id"]
        )

        self.write_file(
            "model.ifc",
            b"IFC model"
        )

        self.assertEqual(
            self.activate_version(version["id"]),
            version
        )

        self.assert_project_unchanged(
            previous_project
        )

        self.assert_valid_project()

    # Version immutability

    def test_managed_version_fields_cannot_be_supplied_at_creation(self):
        self.write_file(
            "model.ifc",
            b"IFC model"
        )

        previous_project = self.save_project()

        previous_resource = self.get_resource()

        immutable_fields = {
            "number": 42,
            "createdAt": "2000-01-01T00:00:00Z",
            "updatedAt": "2000-01-01T00:00:00Z",
            "active": True,
            "sealed": True
        }

        for field, value in immutable_fields.items():
            with self.subTest(field=field):
                self.expect_error(
                    "versionCreate",
                    "INVALID_PARAMETERS",
                    resourceId=self.resource_id,
                    files=[
                        self.file_input("model.ifc")
                    ],
                    **{field: value}
                )

        self.assertEqual(
            self.get_versions(),
            []
        )

        self.assertEqual(
            self.get_resource(),
            previous_resource
        )

        self.assert_project_unchanged(
            previous_project
        )

    def test_version_activation_rejects_metadata_modification(self):
        version = self.register_version(
            "model.ifc"
        )

        previous_project = self.save_project()

        previous_resource = self.get_resource()

        immutable_fields = {
            "resourceId": "resource:999",
            "number": 42,
            "description": "Modified description",
            "createdBy": "Modified author",
            "createdAt": "2000-01-01T00:00:00Z",
            "files": [],
            "active": False,
            "sealed": False
        }

        for field, value in immutable_fields.items():
            with self.subTest(field=field):
                self.expect_error(
                    "versionActivate",
                    "INVALID_PARAMETERS",
                    id=version["id"],
                    **{field: value}
                )

        self.assertEqual(
            self.get_versions(),
            [version]
        )

        self.assertEqual(
            self.get_resource(),
            previous_resource
        )

        self.assert_project_unchanged(
            previous_project
        )

        self.assert_valid_project()

    # Persistence of version lifecycle

    def test_version_lifecycle_is_preserved_after_reload(self):
        first = self.register_version(
            "model-v1.ifc"
        )

        second = self.register_version(
            "model-v2.ifc"
        )

        third = self.register_version(
            "model-v3.ifc"
        )

        self.activate_version(
            first["id"]
        )

        self.activate_version(
            second["id"]
        )

        previous_versions = self.get_versions()

        self.save_project()

        self.restart_session()

        self.load_project()

        restored_resource = self.call(
            "resourceGetAll"
        )[0]

        self.resource_id = restored_resource["id"]

        restored_versions = self.get_versions()

        self.assertEqual(
            len(restored_versions),
            3
        )

        for previous, restored in zip(
            previous_versions,
            restored_versions
        ):
            with self.subTest(number=previous["number"]):
                expected = {
                    **previous,
                    "id": restored["id"],
                    "resourceId": self.resource_id
                }

                self.assertEqual(
                    restored,
                    expected
                )

        restored_first = restored_versions[0]
        restored_second = restored_versions[1]
        restored_third = restored_versions[2]

        self.assertFalse(
            restored_first["active"]
        )

        self.assertTrue(
            restored_first["sealed"]
        )

        self.assertTrue(
            restored_second["active"]
        )

        self.assertTrue(
            restored_second["sealed"]
        )

        self.assertFalse(
            restored_third["active"]
        )

        self.assertFalse(
            restored_third["sealed"]
        )

        self.assert_active_version(
            restored_second["id"]
        )

        self.activate_version(
            restored_first["id"]
        )

        self.assert_active_version(
            restored_first["id"]
        )

        self.assert_version_state(
            restored_second,
            active=False,
            sealed=True
        )

        self.assert_version_state(
            restored_third,
            active=False,
            sealed=False
        )

        self.assert_valid_project()


if __name__ == "__main__":
    unittest.main()