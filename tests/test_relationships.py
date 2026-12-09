import unittest

from cli_test_utils import CliTestCase


class RelationshipTests(CliTestCase):

    DEPENDS_ON = "urn:aas-cli:relation:dependsOn"
    DERIVED_FROM = "http://www.w3.org/ns/prov#wasDerivedFrom"
    REVISION_OF = "http://www.w3.org/ns/prov#wasRevisionOf"

    RELATIONSHIP_FIELDS = {
        "id",
        "globalId",
        "sourceId",
        "targetId",
        "type",
        "editable"
    }

    def setUp(self):
        super().setUp()

        self.create_project()

        self.scene = self.create_scene(
            name="Geometry scene"
        )

        self.other_scene = self.create_scene(
            name="Simulation scene"
        )

        self.geometry = self.create_resource(
            self.scene["id"],
            name="Geometry model",
            resource_type="IFC"
        )

        self.simulation = self.create_resource(
            self.other_scene["id"],
            name="Radiation field",
            resource_type="RADIATION_FIELD"
        )

        self.target = self.register_version(
            self.geometry["id"],
            "geometry-v1.ifc",
            sealed=True
        )

        self.source = self.register_version(
            self.simulation["id"],
            "field-v1.raw"
        )

        self.target_id = self.target["id"]
        self.source_id = self.source["id"]

    # Relationship helpers

    def register_version(
        self,
        resource_id,
        path,
        sealed=False
    ):
        self.write_file(
            path,
            path.encode("utf-8")
        )

        version = self.create_version(
            resource_id,
            [self.file_input(path)]
        )

        if sealed:
            version = self.activate_version(
                version["id"]
            )

        return version

    def get_relationships(self, **params):
        return self.call(
            "relationshipGetAll",
            **params
        )

    def get_relationship(self, relationship_id):
        return self.call(
            "relationshipGet",
            id=relationship_id
        )

    def create_dependency(self, relationship_type=None):
        return self.create_relationship(
            self.source_id,
            self.target_id,
            self.DEPENDS_ON
            if relationship_type is None
            else relationship_type
        )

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
            "relationships": self.get_relationships()
        }

    def assert_rejected_operation(
        self,
        command,
        code,
        **params
    ):
        previous = self.snapshot()

        error = self.expect_error(
            command,
            code,
            **params
        )

        self.assertEqual(
            self.snapshot(),
            previous
        )

        return error

    # Relationship creation and retrieval

    def test_empty_relationship_list(self):
        self.assertEqual(
            self.get_relationships(),
            []
        )

        self.assertEqual(
            self.get_relationships(
                sourceId=self.source_id
            ),
            []
        )

        self.assertEqual(
            self.get_relationships(
                targetId=self.target_id
            ),
            []
        )

    def test_relationship_creation_result_structure(self):
        relationship = self.create_dependency(
            self.DERIVED_FROM
        )

        self.assertEqual(
            set(relationship),
            self.RELATIONSHIP_FIELDS
        )

        self.assertEqual(
            relationship["sourceId"],
            self.source_id
        )

        self.assertEqual(
            relationship["targetId"],
            self.target_id
        )

        self.assertEqual(
            relationship["type"],
            self.DERIVED_FROM
        )

        self.assertIs(
            relationship["editable"],
            True
        )

        self.assertEqual(
            self.get_relationship(
                relationship["id"]
            ),
            relationship
        )

        self.assertEqual(
            self.get_relationships(),
            [relationship]
        )

        self.assertEqual(
            self.call(
                "versionGet",
                id=self.source_id
            ),
            self.source
        )

        self.assertEqual(
            self.call(
                "versionGet",
                id=self.target_id
            ),
            self.target
        )

        self.assert_valid_project()

    def test_relationships_are_allowed_between_distinct_scenes(self):
        self.assertNotEqual(
            self.geometry["sceneId"],
            self.simulation["sceneId"]
        )

        relationship = self.create_dependency()

        self.assertEqual(
            relationship["sourceId"],
            self.source_id
        )

        self.assertEqual(
            relationship["targetId"],
            self.target_id
        )

        self.assertEqual(
            self.get_relationships(
                sourceId=self.source_id,
                targetId=self.target_id
            ),
            [relationship]
        )

        self.assert_valid_project()

    def test_relationships_are_allowed_between_versions_of_same_resource(self):
        revision = self.register_version(
            self.geometry["id"],
            "geometry-v2.ifc"
        )

        relationship = self.create_relationship(
            revision["id"],
            self.target_id,
            self.REVISION_OF
        )

        self.assertEqual(
            relationship["sourceId"],
            revision["id"]
        )

        self.assertEqual(
            relationship["targetId"],
            self.target_id
        )

        self.assertEqual(
            relationship["type"],
            self.REVISION_OF
        )

        activated = self.activate_version(
            revision["id"]
        )

        self.assertTrue(
            activated["sealed"]
        )

        self.assertFalse(
            self.get_relationship(
                relationship["id"]
            )["editable"]
        )

        self.assert_valid_project()

    # Relationship semantics

    def test_absolute_uri_relationship_types_are_extensible(self):
        relationship_types = [
            self.DEPENDS_ON,
            self.DERIVED_FROM,
            self.REVISION_OF,
            "http://www.w3.org/ns/prov#wasGeneratedBy",
            "https://example.org/provenance#customRelation",
            "urn:example:custom:relation"
        ]

        relationships = []

        for relationship_type in relationship_types:
            with self.subTest(
                relationship_type=relationship_type
            ):
                relationship = self.create_dependency(
                    relationship_type
                )

                self.assertEqual(
                    relationship["type"],
                    relationship_type
                )

                relationships.append(
                    relationship
                )

        self.assertEqual(
            self.get_relationships(),
            sorted(
                relationships,
                key=lambda item: item["globalId"]
            )
        )

        self.assert_valid_project()

    def test_invalid_relationship_types_are_rejected(self):
        self.save_project()

        invalid_types = [
            "",
            None,
            42,
            True,
            [],
            {},
            "dependsOn",
            "wasDerivedFrom",
            "/provenance/relation",
            "../relation",
            "#relation",
            "1scheme:relation",
            "urn:",
            "urn:example:relation\n",
            "urn:aas-cli:profile:1:Scene",
            "urn:aas-cli:profile:1:Version"
        ]

        for relationship_type in invalid_types:
            with self.subTest(
                relationship_type=relationship_type
            ):
                self.assert_rejected_operation(
                    "relationshipCreate",
                    "INVALID_PARAMETERS",
                    sourceId=self.source_id,
                    targetId=self.target_id,
                    type=relationship_type
                )

        self.assert_valid_project()

    # Parameter validation

    def test_invalid_relationship_creation_parameters(self):
        self.save_project()

        valid_parameters = {
            "sourceId": self.source_id,
            "targetId": self.target_id,
            "type": self.DEPENDS_ON
        }

        invalid_parameters = []

        for field in valid_parameters:
            params = valid_parameters.copy()

            del params[field]

            invalid_parameters.append(params)

        invalid_overrides = [
            {"sourceId": ""},
            {"sourceId": None},
            {"sourceId": 42},
            {"sourceId": True},
            {"targetId": ""},
            {"targetId": None},
            {"targetId": 42},
            {"targetId": []},
            {"editable": True},
            {"first": self.source_id},
            {"second": self.target_id},
            {"unknown": True}
        ]

        invalid_parameters.extend(
            {
                **valid_parameters,
                **overrides
            }
            for overrides in invalid_overrides
        )

        previous = self.snapshot()

        for params in invalid_parameters:
            with self.subTest(params=params):
                self.expect_error(
                    "relationshipCreate",
                    "INVALID_PARAMETERS",
                    **params
                )

        self.assertEqual(
            self.snapshot(),
            previous
        )

        self.assert_valid_project()

    # Endpoint constraints

    def test_relationship_endpoints_must_reference_existing_versions(self):
        self.save_project()

        cases = [
            (
                "unknown-version",
                self.target_id,
                "ENTITY_NOT_FOUND"
            ),
            (
                self.source_id,
                "unknown-version",
                "ENTITY_NOT_FOUND"
            ),
            (
                self.scene["id"],
                self.target_id,
                "INVALID_ENTITY_TYPE"
            ),
            (
                self.source_id,
                self.geometry["id"],
                "INVALID_ENTITY_TYPE"
            )
        ]

        for source_id, target_id, code in cases:
            with self.subTest(
                source_id=source_id,
                target_id=target_id
            ):
                self.assert_rejected_operation(
                    "relationshipCreate",
                    code,
                    sourceId=source_id,
                    targetId=target_id,
                    type=self.DEPENDS_ON
                )

    def test_reflexive_relationships_are_rejected(self):
        self.save_project()

        for version_id in [
            self.source_id,
            self.target_id
        ]:
            with self.subTest(version_id=version_id):
                self.assert_rejected_operation(
                    "relationshipCreate",
                    "INVALID_RELATION",
                    sourceId=version_id,
                    targetId=version_id,
                    type=self.DEPENDS_ON
                )

        self.assert_valid_project()

    def test_unsealed_target_cannot_be_used_as_dependency(self):
        unsealed_target = self.register_version(
            self.geometry["id"],
            "geometry-v2.ifc"
        )

        self.save_project()

        self.assert_rejected_operation(
            "relationshipCreate",
            "DEPENDENCY_NOT_SEALED",
            sourceId=self.source_id,
            targetId=unsealed_target["id"],
            type=self.DEPENDS_ON
        )

        self.activate_version(
            unsealed_target["id"]
        )

        relationship = self.create_relationship(
            self.source_id,
            unsealed_target["id"]
        )

        self.assertEqual(
            relationship["targetId"],
            unsealed_target["id"]
        )

        self.assert_valid_project()

    def test_inactive_sealed_version_can_be_used_as_dependency(self):
        replacement = self.register_version(
            self.geometry["id"],
            "geometry-v2.ifc",
            sealed=True
        )

        previous_target = self.call(
            "versionGet",
            id=self.target_id
        )

        self.assertFalse(
            previous_target["active"]
        )

        self.assertTrue(
            previous_target["sealed"]
        )

        relationship = self.create_dependency()

        self.assertEqual(
            relationship["targetId"],
            self.target_id
        )

        self.assertNotEqual(
            relationship["targetId"],
            replacement["id"]
        )

        self.activate_version(
            self.source_id
        )

        self.assert_valid_project()

    # Relationship uniqueness

    def test_identical_relationships_are_rejected(self):
        relationship = self.create_dependency()

        self.save_project()

        self.assert_rejected_operation(
            "relationshipCreate",
            "DUPLICATE_RELATION",
            sourceId=self.source_id,
            targetId=self.target_id,
            type=self.DEPENDS_ON
        )

        self.assertEqual(
            self.get_relationships(),
            [relationship]
        )

        self.assert_valid_project()

    def test_distinct_relationship_types_between_same_versions_are_allowed(self):
        first = self.create_dependency(
            self.DEPENDS_ON
        )

        second = self.create_dependency(
            self.DERIVED_FROM
        )

        self.assertNotEqual(
            first["id"],
            second["id"]
        )

        self.assertNotEqual(
            first["globalId"],
            second["globalId"]
        )

        self.assertEqual(
            first["sourceId"],
            second["sourceId"]
        )

        self.assertEqual(
            first["targetId"],
            second["targetId"]
        )

        self.assertNotEqual(
            first["type"],
            second["type"]
        )

        self.assertEqual(
            len(
                self.get_relationships(
                    sourceId=self.source_id,
                    targetId=self.target_id
                )
            ),
            2
        )

        self.assert_valid_project()

    # Relationship filtering

    def test_relationship_filters_use_direction_and_intersection(self):
        second_target = self.register_version(
            self.geometry["id"],
            "geometry-v2.ifc",
            sealed=True
        )

        second_source = self.register_version(
            self.simulation["id"],
            "field-v2.raw"
        )

        relationships = [
            self.create_dependency(
                self.DEPENDS_ON
            ),
            self.create_dependency(
                self.DERIVED_FROM
            ),
            self.create_relationship(
                self.source_id,
                second_target["id"]
            ),
            self.create_relationship(
                second_source["id"],
                self.target_id
            )
        ]

        ordered = sorted(
            relationships,
            key=lambda item: item["globalId"]
        )

        cases = [
            {},
            {"sourceId": self.source_id},
            {"sourceId": second_source["id"]},
            {"targetId": self.target_id},
            {"targetId": second_target["id"]},
            {
                "sourceId": self.source_id,
                "targetId": self.target_id
            },
            {
                "sourceId": second_source["id"],
                "targetId": second_target["id"]
            },
            {
                "sourceId": self.target_id,
                "targetId": self.source_id
            }
        ]

        for params in cases:
            with self.subTest(params=params):
                expected = [
                    relationship
                    for relationship in ordered
                    if all(
                        relationship[field] == value
                        for field, value in params.items()
                    )
                ]

                self.assertEqual(
                    self.get_relationships(**params),
                    expected
                )

        self.assert_valid_project()

    def test_invalid_relationship_filters_are_rejected(self):
        self.create_dependency()

        self.save_project()

        cases = [
            (
                "",
                "INVALID_PARAMETERS"
            ),
            (
                None,
                "INVALID_PARAMETERS"
            ),
            (
                42,
                "INVALID_PARAMETERS"
            ),
            (
                "unknown-version",
                "ENTITY_NOT_FOUND"
            ),
            (
                self.geometry["id"],
                "INVALID_ENTITY_TYPE"
            )
        ]

        previous = self.snapshot()

        for field in ["sourceId", "targetId"]:
            for value, code in cases:
                with self.subTest(
                    field=field,
                    value=value
                ):
                    self.expect_error(
                        "relationshipGetAll",
                        code,
                        **{field: value}
                    )

        self.assertEqual(
            self.snapshot(),
            previous
        )

    # Relationship updates

    def test_partial_relationship_updates_preserve_other_fields(self):
        relationship = self.create_dependency()

        second_target = self.register_version(
            self.geometry["id"],
            "geometry-v2.ifc",
            sealed=True
        )

        previous = relationship

        updates = [
            {
                "type": self.DERIVED_FROM
            },
            {
                "targetId": second_target["id"]
            },
            {
                "targetId": self.target_id,
                "type": self.REVISION_OF
            }
        ]

        for params in updates:
            with self.subTest(params=params):
                current = self.call(
                    "relationshipUpdate",
                    id=relationship["id"],
                    **params
                )

                expected = {
                    **previous,
                    **params
                }

                self.assertEqual(
                    current,
                    expected
                )

                self.assertEqual(
                    self.get_relationship(
                        relationship["id"]
                    ),
                    current
                )

                self.assertEqual(
                    self.get_relationships(
                        sourceId=self.source_id
                    ),
                    [current]
                )

                self.assertEqual(
                    self.get_relationships(
                        targetId=current["targetId"]
                    ),
                    [current]
                )

                if (
                    previous["targetId"] !=
                    current["targetId"]
                ):
                    self.assertEqual(
                        self.get_relationships(
                            targetId=previous["targetId"]
                        ),
                        []
                    )

                previous = current

        self.assert_valid_project()

    def test_idempotent_relationship_update_preserves_clean_project(self):
        relationship = self.create_dependency()

        self.save_project()

        previous = self.snapshot()

        cases = [
            {
                "targetId": relationship["targetId"]
            },
            {
                "type": relationship["type"]
            },
            {
                "targetId": relationship["targetId"],
                "type": relationship["type"]
            }
        ]

        for params in cases:
            with self.subTest(params=params):
                updated = self.call(
                    "relationshipUpdate",
                    id=relationship["id"],
                    **params
                )

                self.assertEqual(
                    updated,
                    relationship
                )

                self.assertEqual(
                    self.snapshot(),
                    previous
                )

    def test_relationship_source_cannot_be_modified(self):
        relationship = self.create_dependency()

        another_source = self.register_version(
            self.simulation["id"],
            "field-v2.raw"
        )

        self.save_project()

        self.assert_rejected_operation(
            "relationshipUpdate",
            "INVALID_PARAMETERS",
            id=relationship["id"],
            sourceId=another_source["id"],
            type=self.DERIVED_FROM
        )

        self.assert_valid_project()

    def test_invalid_relationship_updates_are_atomic(self):
        relationship = self.create_dependency()

        self.save_project()

        invalid_updates = [
            {},
            {"targetId": ""},
            {"targetId": None},
            {"targetId": 42},
            {"targetId": True},
            {"type": ""},
            {"type": None},
            {"type": 42},
            {"type": "relative-relation"},
            {"editable": False},
            {
                "targetId": self.target_id,
                "type": None
            },
            {
                "targetId": None,
                "type": self.DERIVED_FROM
            }
        ]

        for params in invalid_updates:
            with self.subTest(params=params):
                self.assert_rejected_operation(
                    "relationshipUpdate",
                    "INVALID_PARAMETERS",
                    id=relationship["id"],
                    **params
                )

        self.assert_valid_project()

    def test_relationship_update_rejects_invalid_targets(self):
        relationship = self.create_dependency()

        unsealed = self.register_version(
            self.geometry["id"],
            "geometry-v2.ifc"
        )

        self.save_project()

        cases = [
            (
                self.source_id,
                "INVALID_RELATION"
            ),
            (
                unsealed["id"],
                "DEPENDENCY_NOT_SEALED"
            ),
            (
                self.geometry["id"],
                "INVALID_ENTITY_TYPE"
            ),
            (
                "unknown-version",
                "ENTITY_NOT_FOUND"
            )
        ]

        for target_id, code in cases:
            with self.subTest(target_id=target_id):
                self.assert_rejected_operation(
                    "relationshipUpdate",
                    code,
                    id=relationship["id"],
                    targetId=target_id,
                    type=self.DERIVED_FROM
                )

        self.assert_valid_project()

    def test_relationship_update_cannot_create_duplicate(self):
        second_target = self.register_version(
            self.geometry["id"],
            "geometry-v2.ifc",
            sealed=True
        )

        original = self.create_dependency(
            self.DEPENDS_ON
        )

        self.create_dependency(
            self.DERIVED_FROM
        )

        self.create_relationship(
            self.source_id,
            second_target["id"],
            self.DEPENDS_ON
        )

        self.create_relationship(
            self.source_id,
            second_target["id"],
            self.REVISION_OF
        )

        self.save_project()

        updates = [
            {
                "type": self.DERIVED_FROM
            },
            {
                "targetId": second_target["id"]
            },
            {
                "targetId": second_target["id"],
                "type": self.REVISION_OF
            }
        ]

        for params in updates:
            with self.subTest(params=params):
                self.assert_rejected_operation(
                    "relationshipUpdate",
                    "DUPLICATE_RELATION",
                    id=original["id"],
                    **params
                )

        self.assert_valid_project()

    # Relationship deletion

    def test_editable_relationship_can_be_deleted(self):
        relationship = self.create_dependency()

        self.save_project()

        result = self.call(
            "relationshipDelete",
            id=relationship["id"]
        )

        self.assertEqual(
            result,
            {}
        )

        self.assertEqual(
            self.get_relationships(),
            []
        )

        self.expect_error(
            "relationshipGet",
            "ENTITY_NOT_FOUND",
            id=relationship["id"]
        )

        self.assertEqual(
            self.call(
                "versionGet",
                id=self.source_id
            ),
            self.source
        )

        self.assertEqual(
            self.call(
                "versionGet",
                id=self.target_id
            ),
            self.target
        )

        self.assertTrue(
            self.call("projectGet")["dirty"]
        )

        self.assert_valid_project()

    def test_relationship_deletion_preserves_other_edges(self):
        first = self.create_dependency(
            self.DEPENDS_ON
        )

        second = self.create_dependency(
            self.DERIVED_FROM
        )

        third = self.create_dependency(
            self.REVISION_OF
        )

        self.call(
            "relationshipDelete",
            id=second["id"]
        )

        expected = sorted(
            [first, third],
            key=lambda item: item["globalId"]
        )

        self.assertEqual(
            self.get_relationships(),
            expected
        )

        self.assertEqual(
            self.get_relationships(
                sourceId=self.source_id
            ),
            expected
        )

        self.assertEqual(
            self.get_relationships(
                targetId=self.target_id
            ),
            expected
        )

        self.assert_valid_project()

    def test_relationship_deletion_preserves_external_files(self):
        relationship = self.create_dependency()

        files = {
            path: path.read_bytes()
            for path in [
                self.root / "geometry-v1.ifc",
                self.root / "field-v1.raw"
            ]
        }

        self.call(
            "relationshipDelete",
            id=relationship["id"]
        )

        for path, content in files.items():
            with self.subTest(path=path):
                self.assertTrue(
                    path.is_file()
                )

                self.assertEqual(
                    path.read_bytes(),
                    content
                )

        self.assertTrue(
            self.call("resourceVerifyAll")["valid"]
        )

    # Permanent provenance sealing

    def test_source_activation_permanently_locks_relationships(self):
        relationship = self.create_dependency()

        another_target = self.register_version(
            self.geometry["id"],
            "geometry-v2.ifc",
            sealed=True
        )

        self.activate_version(
            self.source_id
        )

        self.assertEqual(
            self.get_relationship(
                relationship["id"]
            ),
            {
                **relationship,
                "editable": False
            }
        )

        self.save_project()

        operations = [
            (
                "relationshipCreate",
                {
                    "sourceId": self.source_id,
                    "targetId": another_target["id"],
                    "type": self.DEPENDS_ON
                }
            ),
            (
                "relationshipUpdate",
                {
                    "id": relationship["id"],
                    "targetId": another_target["id"]
                }
            ),
            (
                "relationshipUpdate",
                {
                    "id": relationship["id"],
                    "type": self.DERIVED_FROM
                }
            ),
            (
                "relationshipUpdate",
                {
                    "id": relationship["id"],
                    "type": relationship["type"]
                }
            ),
            (
                "relationshipDelete",
                {
                    "id": relationship["id"]
                }
            )
        ]

        for command, params in operations:
            with self.subTest(command=command, params=params):
                self.assert_rejected_operation(
                    command,
                    "VERSION_SEALED",
                    **params
                )

        self.assert_valid_project()

    def test_inactive_source_version_remains_locked(self):
        relationship = self.create_dependency()

        self.activate_version(
            self.source_id
        )

        replacement = self.register_version(
            self.simulation["id"],
            "field-v2.raw",
            sealed=True
        )

        historical_source = self.call(
            "versionGet",
            id=self.source_id
        )

        self.assertFalse(
            historical_source["active"]
        )

        self.assertTrue(
            historical_source["sealed"]
        )

        self.assertFalse(
            self.get_relationship(
                relationship["id"]
            )["editable"]
        )

        self.save_project()

        self.assert_rejected_operation(
            "relationshipDelete",
            "VERSION_SEALED",
            id=relationship["id"]
        )

        self.assert_rejected_operation(
            "relationshipUpdate",
            "VERSION_SEALED",
            id=relationship["id"],
            type=self.DERIVED_FROM
        )

        self.assert_rejected_operation(
            "relationshipCreate",
            "VERSION_SEALED",
            sourceId=self.source_id,
            targetId=self.target_id,
            type=self.DERIVED_FROM
        )

        self.assertTrue(
            self.call(
                "versionGet",
                id=replacement["id"]
            )["active"]
        )

        self.assert_valid_project()

    def test_sealed_version_without_relationships_cannot_gain_dependencies(self):
        self.activate_version(
            self.source_id
        )

        self.save_project()

        self.assertEqual(
            self.get_relationships(),
            []
        )

        self.assert_rejected_operation(
            "relationshipCreate",
            "VERSION_SEALED",
            sourceId=self.source_id,
            targetId=self.target_id,
            type=self.DEPENDS_ON
        )

    # Cycle prevention

    def test_reverse_relationship_cannot_create_cycle(self):
        relationship = self.create_dependency()

        self.activate_version(
            self.source_id
        )

        self.save_project()

        # Both endpoints are now sealed. The source lifecycle
        # constraint rejects the reverse edge before cycle detection.

        self.assert_rejected_operation(
            "relationshipCreate",
            "VERSION_SEALED",
            sourceId=self.target_id,
            targetId=self.source_id,
            type=self.DEPENDS_ON
        )

        self.assertEqual(
            self.get_relationships(),
            [
                {
                    **relationship,
                    "editable": False
                }
            ]
        )

        self.assert_valid_project()

    def test_reverse_edge_of_transitive_dependency_is_rejected(self):
        self.create_dependency()

        self.activate_version(
            self.source_id
        )

        third = self.register_version(
            self.simulation["id"],
            "field-v2.raw"
        )

        self.create_relationship(
            third["id"],
            self.source_id
        )

        self.activate_version(
            third["id"]
        )

        self.save_project()

        # Existing dependency chain:
        # third -> source -> target
        #
        # Adding target -> third would create a cycle.

        self.assert_rejected_operation(
            "relationshipCreate",
            "VERSION_SEALED",
            sourceId=self.target_id,
            targetId=third["id"],
            type=self.DEPENDS_ON
        )

        self.assertEqual(
            len(self.get_relationships()),
            2
        )

        self.assert_valid_project()

    # Native AAS reference protection

    def test_native_reference_prevents_relationship_deletion(self):
        relationship = self.create_dependency()

        self.save_project()

        document = self.read_manifest()

        provenance = next(
            submodel
            for submodel in document["submodels"]
            if submodel["idShort"] == "Provenance"
        )

        relationships_collection = next(
            element
            for element in provenance["submodelElements"]
            if element["idShort"] == "Relationships"
        )

        native_relationship = next(
            element
            for element in relationships_collection["value"]
            if element["modelType"] == "RelationshipElement"
        )

        project_information = next(
            submodel
            for submodel in document["submodels"]
            if submodel["idShort"] == "ProjectInformation"
        )

        project_information["submodelElements"].append({
            "modelType": "ReferenceElement",
            "idShort": "AdditionalRelationshipReference",
            "value": {
                "type": "ModelReference",
                "keys": [
                    {
                        "type": "Submodel",
                        "value": provenance["id"]
                    },
                    {
                        "type": "SubmodelElementCollection",
                        "value": "Relationships"
                    },
                    {
                        "type": "RelationshipElement",
                        "value": native_relationship["idShort"]
                    }
                ]
            }
        })

        destination = self.root / "referenced.aas.json"

        self.write_manifest(
            document,
            path=destination
        )

        self.load_project(
            path=destination
        )

        restored = next(
            item
            for item in self.get_relationships()
            if item["globalId"] == relationship["globalId"]
        )

        self.assertTrue(
            restored["editable"]
        )

        self.assert_rejected_operation(
            "relationshipDelete",
            "ENTITY_REFERENCED",
            id=restored["id"]
        )

        self.assert_valid_project()

    # Relationship lifecycle persistence

    def test_relationship_editability_is_preserved_after_reload(self):
        editable_source = self.register_version(
            self.simulation["id"],
            "field-v2.raw"
        )

        sealed_relationship = self.create_dependency()

        editable_relationship = self.create_relationship(
            editable_source["id"],
            self.target_id
        )

        self.activate_version(
            self.source_id
        )

        self.save_project()

        self.restart_session()

        self.load_project()

        restored = {
            relationship["globalId"]: relationship
            for relationship in self.get_relationships()
        }

        sealed = restored[
            sealed_relationship["globalId"]
        ]

        editable = restored[
            editable_relationship["globalId"]
        ]

        self.assertFalse(
            sealed["editable"]
        )

        self.assertTrue(
            editable["editable"]
        )

        self.assert_rejected_operation(
            "relationshipDelete",
            "VERSION_SEALED",
            id=sealed["id"]
        )

        updated = self.call(
            "relationshipUpdate",
            id=editable["id"],
            type=self.DERIVED_FROM
        )

        self.assertEqual(
            updated,
            {
                **editable,
                "type": self.DERIVED_FROM
            }
        )

        self.call(
            "relationshipDelete",
            id=editable["id"]
        )

        self.assertEqual(
            self.get_relationships(),
            [sealed]
        )

        self.assert_valid_project()


if __name__ == "__main__":
    unittest.main()