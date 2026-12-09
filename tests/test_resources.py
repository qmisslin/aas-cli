import unittest

from cli_test_utils import CliTestCase


class ResourceTests(CliTestCase):

    RESOURCE_FIELDS = {
        "id",
        "globalId",
        "sceneId",
        "name",
        "description",
        "type",
        "createdAt",
        "updatedAt",
        "activeVersionId",
        "versionIds"
    }

    def setUp(self):
        super().setUp()

        self.create_project()

        self.scene = self.create_scene(
            name="Building A"
        )

        self.scene_id = self.scene["id"]

    # Resource creation and retrieval

    def test_empty_resource_lists(self):
        self.assertEqual(
            self.call("resourceGetAll"),
            []
        )

        self.assertEqual(
            self.call(
                "resourceGetAll",
                sceneId=self.scene_id
            ),
            []
        )

    def test_resource_creation_result_structure(self):
        resource = self.create_resource(
            self.scene_id,
            name="Building model",
            resource_type="IFC",
            description="Main reactor building model"
        )

        self.assertEqual(
            set(resource),
            self.RESOURCE_FIELDS
        )

        self.assertEqual(
            resource["sceneId"],
            self.scene_id
        )

        self.assertEqual(
            resource["name"],
            "Building model"
        )

        self.assertEqual(
            resource["description"],
            "Main reactor building model"
        )

        self.assertEqual(
            resource["type"],
            "IFC"
        )

        self.assertIsNone(
            resource["activeVersionId"]
        )

        self.assertEqual(
            resource["versionIds"],
            []
        )

        self.assertEqual(
            resource["createdAt"],
            resource["updatedAt"]
        )

        self.assertEqual(
            self.call(
                "resourceGet",
                id=resource["id"]
            ),
            resource
        )

        self.assertEqual(
            self.call("resourceGetAll"),
            [resource]
        )

        self.assert_valid_project()

    def test_resource_creation_defaults(self):
        resource = self.call(
            "resourceCreate",
            sceneId=self.scene_id,
            name="Geometry model",
            type="GDML"
        )

        self.assertEqual(
            resource["description"],
            ""
        )

        self.assertIsNone(
            resource["activeVersionId"]
        )

        self.assertEqual(
            resource["versionIds"],
            []
        )

        self.assertEqual(
            self.call(
                "versionGetAll",
                resourceId=resource["id"]
            ),
            []
        )

    # Extensible resource types

    def test_standard_and_custom_resource_types(self):
        resource_types = [
            "IFC",
            "GDML",
            "RADIATION_FIELD",
            "RECORD",
            "DOCUMENT",
            "SIMULATION_REPORT",
            "DOSE_ASSESSMENT",
            "OPERATOR_CONFIGURATION",
            "CUSTOM_TYPE",
            "CUSTOM_123",
            "A",
            "A0",
            "A_B_C",
            "A_"
        ]

        expected_types = {}

        for resource_type in resource_types:
            with self.subTest(
                resource_type=resource_type
            ):
                resource = self.create_resource(
                    self.scene_id,
                    name=f"Resource {resource_type}",
                    resource_type=resource_type
                )

                self.assertEqual(
                    resource["type"],
                    resource_type
                )

                expected_types[
                    resource["globalId"]
                ] = resource_type

        self.save_project()

        self.load_project()

        actual_types = {
            resource["globalId"]: resource["type"]
            for resource in self.call("resourceGetAll")
        }

        self.assertEqual(
            actual_types,
            expected_types
        )

        self.assert_valid_project()

    def test_resource_type_is_independent_of_file_format(self):
        resource = self.create_resource(
            self.scene_id,
            name="Custom simulation artifact",
            resource_type="CUSTOM_SIMULATION_RESULT"
        )

        self.write_file(
            "artifact.ifc",
            b"Opaque external artifact"
        )

        self.create_version(
            resource["id"],
            [
                self.file_input(
                    "artifact.ifc",
                    content_type="application/octet-stream"
                )
            ]
        )

        current = self.call(
            "resourceGet",
            id=resource["id"]
        )

        self.assertEqual(
            current["type"],
            "CUSTOM_SIMULATION_RESULT"
        )

        self.assert_valid_project()

    def test_invalid_resource_types_are_rejected(self):
        self.create_resource(
            self.scene_id,
            name="Existing resource"
        )

        previous_project = self.save_project()

        previous_resources = self.call(
            "resourceGetAll"
        )

        invalid_types = [
            "",
            "ifc",
            "Ifc",
            "RADIATION-FIELD",
            "RADIATION FIELD",
            "RADIATION.FIELD",
            "RADIATION/FIELD",
            "_IFC",
            "1IFC",
            " IFC",
            "IFC ",
            "IFC\n",
            "IFC\t",
            "ÉVALUATION",
            "日本語",
            None,
            42,
            True,
            [],
            {}
        ]

        for resource_type in invalid_types:
            with self.subTest(
                resource_type=resource_type
            ):
                self.expect_error(
                    "resourceCreate",
                    "INVALID_PARAMETERS",
                    sceneId=self.scene_id,
                    name="Invalid resource",
                    type=resource_type
                )

        self.assert_project_unchanged(
            previous_project
        )

        self.assertEqual(
            self.call("resourceGetAll"),
            previous_resources
        )

        self.assert_valid_project()

    # Creation parameter validation

    def test_invalid_resource_creation_preserves_project(self):
        previous_project = self.save_project()

        valid_parameters = {
            "sceneId": self.scene_id,
            "name": "Building model",
            "type": "IFC"
        }

        invalid_parameters = []

        for field in valid_parameters:
            parameters = valid_parameters.copy()

            del parameters[field]

            invalid_parameters.append(parameters)

        invalid_overrides = [
            {"sceneId": ""},
            {"sceneId": None},
            {"sceneId": 42},
            {"name": ""},
            {"name": None},
            {"name": 42},
            {"name": True},
            {"name": []},
            {"name": {}},
            {"description": None},
            {"description": 42},
            {"description": True},
            {"description": []},
            {"description": {}},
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
                    "resourceCreate",
                    "INVALID_PARAMETERS",
                    **params
                )

        self.assertEqual(
            self.call("resourceGetAll"),
            []
        )

        self.assertEqual(
            self.call(
                "sceneGet",
                id=self.scene_id
            ),
            self.scene
        )

        self.assert_project_unchanged(
            previous_project
        )

        self.assert_valid_project()

    def test_resource_creation_requires_existing_scene(self):
        resource = self.create_resource(
            self.scene_id
        )

        deleted_scene = self.create_scene(
            name="Deleted scene"
        )

        self.call(
            "sceneDelete",
            id=deleted_scene["id"]
        )

        previous_project = self.save_project()

        cases = [
            (
                "unknown-scene",
                "ENTITY_NOT_FOUND"
            ),
            (
                deleted_scene["id"],
                "ENTITY_NOT_FOUND"
            ),
            (
                resource["id"],
                "INVALID_ENTITY_TYPE"
            )
        ]

        for scene_id, code in cases:
            with self.subTest(scene_id=scene_id):
                self.expect_error(
                    "resourceCreate",
                    code,
                    sceneId=scene_id,
                    name="Invalid resource",
                    type="IFC"
                )

        self.assertEqual(
            self.call("resourceGetAll"),
            [resource]
        )

        self.assert_project_unchanged(
            previous_project
        )

    # Resource filtering and ordering

    def test_resource_lists_are_sorted_and_filtered_by_scene(self):
        second_scene = self.create_scene(
            name="Building B"
        )

        empty_scene = self.create_scene(
            name="Empty building"
        )

        first_resources = [
            self.create_resource(
                self.scene_id,
                name=name,
                resource_type=resource_type
            )
            for name, resource_type in [
                ("Building model", "IFC"),
                ("Radiation field", "RADIATION_FIELD"),
                ("Simulation geometry", "GDML")
            ]
        ]

        second_resources = [
            self.create_resource(
                second_scene["id"],
                name=name,
                resource_type=resource_type
            )
            for name, resource_type in [
                ("Building model", "IFC"),
                ("Mission record", "RECORD")
            ]
        ]

        expected_all = sorted(
            first_resources + second_resources,
            key=lambda resource: resource["globalId"]
        )

        self.assertEqual(
            self.call("resourceGetAll"),
            expected_all
        )

        cases = [
            (
                self.scene_id,
                first_resources
            ),
            (
                second_scene["id"],
                second_resources
            ),
            (
                empty_scene["id"],
                []
            )
        ]

        for scene_id, resources in cases:
            with self.subTest(scene_id=scene_id):
                expected = sorted(
                    resources,
                    key=lambda resource: resource["globalId"]
                )

                self.assertEqual(
                    self.call(
                        "resourceGetAll",
                        sceneId=scene_id
                    ),
                    expected
                )

    def test_invalid_resource_filters_are_rejected(self):
        resource = self.create_resource(
            self.scene_id
        )

        previous_project = self.save_project()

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
                "unknown-scene",
                "ENTITY_NOT_FOUND"
            ),
            (
                resource["id"],
                "INVALID_ENTITY_TYPE"
            )
        ]

        for scene_id, code in cases:
            with self.subTest(scene_id=scene_id):
                self.expect_error(
                    "resourceGetAll",
                    code,
                    sceneId=scene_id
                )

        self.assertEqual(
            self.call("resourceGetAll"),
            [resource]
        )

        self.assert_project_unchanged(
            previous_project
        )

    # Descriptive metadata

    def test_partial_resource_updates_preserve_other_fields(self):
        resource = self.create_resource(
            self.scene_id,
            name="Original model",
            description="Original description"
        )

        self.write_file(
            "model.ifc",
            b"IFC model"
        )

        version = self.create_version(
            resource["id"],
            [
                self.file_input("model.ifc")
            ]
        )

        active_version = self.activate_version(
            version["id"]
        )

        previous = self.call(
            "resourceGet",
            id=resource["id"]
        )

        updates = [
            {
                "name": "Renamed model"
            },
            {
                "description": "Updated description"
            },
            {
                "description": ""
            },
            {
                "name": "Final model name",
                "description": "Final description"
            }
        ]

        for params in updates:
            with self.subTest(params=params):
                current = self.call(
                    "resourceUpdate",
                    id=resource["id"],
                    **params
                )

                expected = {
                    **previous,
                    **params,
                    "updatedAt": current["updatedAt"]
                }

                self.assertEqual(
                    current,
                    expected
                )

                self.assertEqual(
                    self.call(
                        "resourceGet",
                        id=resource["id"]
                    ),
                    current
                )

                self.assertEqual(
                    self.call(
                        "versionGet",
                        id=version["id"]
                    ),
                    active_version
                )

                previous = current

        self.assert_valid_project()

    def test_resource_metadata_preserves_unicode_and_whitespace(self):
        name = "  Modèle géométrique — 東京  "

        description = (
            "Radiological assessment\n"
            "Radiation types: α, β, γ\n"
            'Source: "Simulation result"'
        )

        resource = self.create_resource(
            self.scene_id,
            name=name,
            description=description
        )

        self.assertEqual(
            resource["name"],
            name
        )

        self.assertEqual(
            resource["description"],
            description
        )

        updated = self.call(
            "resourceUpdate",
            id=resource["id"],
            name="Champ radiologique — Δοκιμή",
            description="Résultats de simulation\n\tÉvaluation"
        )

        self.assertEqual(
            updated["name"],
            "Champ radiologique — Δοκιμή"
        )

        self.assertEqual(
            updated["description"],
            "Résultats de simulation\n\tÉvaluation"
        )

        self.assert_valid_project()

    def test_invalid_resource_updates_leave_resource_unchanged(self):
        resource = self.create_resource(
            self.scene_id,
            name="Original resource",
            description="Original description"
        )

        previous_project = self.save_project()

        invalid_updates = [
            {},
            {"name": ""},
            {"name": None},
            {"name": 42},
            {"name": True},
            {"name": []},
            {"name": {}},
            {"description": None},
            {"description": 42},
            {"description": True},
            {"description": []},
            {"description": {}},
            {
                "name": "Valid name",
                "description": None
            },
            {
                "name": "",
                "description": "Valid description"
            }
        ]

        for params in invalid_updates:
            with self.subTest(params=params):
                self.expect_error(
                    "resourceUpdate",
                    "INVALID_PARAMETERS",
                    id=resource["id"],
                    **params
                )

        self.assertEqual(
            self.call(
                "resourceGet",
                id=resource["id"]
            ),
            resource
        )

        self.assert_project_unchanged(
            previous_project
        )

        self.assert_valid_project()

    # Resource immutability

    def test_resource_structural_fields_cannot_be_updated(self):
        second_scene = self.create_scene(
            name="Building B"
        )

        resource = self.create_resource(
            self.scene_id,
            resource_type="IFC"
        )

        self.write_file(
            "model.ifc",
            b"IFC model"
        )

        version = self.create_version(
            resource["id"],
            [
                self.file_input("model.ifc")
            ]
        )

        previous_project = self.save_project()

        previous_resource = self.call(
            "resourceGet",
            id=resource["id"]
        )

        previous_scenes = self.call(
            "sceneGetAll"
        )

        immutable_fields = {
            "type": "GDML",
            "sceneId": second_scene["id"],
            "createdAt": "2000-01-01T00:00:00Z",
            "updatedAt": "2000-01-01T00:00:00Z",
            "activeVersionId": version["id"],
            "versionIds": [],
            "files": []
        }

        for field, value in immutable_fields.items():
            with self.subTest(field=field):
                self.expect_error(
                    "resourceUpdate",
                    "INVALID_PARAMETERS",
                    id=resource["id"],
                    name="Rejected update",
                    **{field: value}
                )

        self.assertEqual(
            self.call(
                "resourceGet",
                id=resource["id"]
            ),
            previous_resource
        )

        self.assertEqual(
            self.call(
                "versionGet",
                id=version["id"]
            ),
            version
        )

        self.assertEqual(
            self.call("sceneGetAll"),
            previous_scenes
        )

        self.assert_project_unchanged(
            previous_project
        )

        self.assert_valid_project()

    # Resource deletion

    def test_empty_resource_can_be_deleted(self):
        resource = self.create_resource(
            self.scene_id
        )

        self.save_project()

        result = self.call(
            "resourceDelete",
            id=resource["id"]
        )

        self.assertEqual(
            result,
            {}
        )

        self.assertEqual(
            self.call("resourceGetAll"),
            []
        )

        scene = self.call(
            "sceneGet",
            id=self.scene_id
        )

        self.assertEqual(
            scene["resourceIds"],
            []
        )

        self.assertTrue(
            self.call("projectGet")["dirty"]
        )

        self.assert_valid_project()

    def test_resource_with_versions_cannot_be_deleted(self):
        resource = self.create_resource(
            self.scene_id
        )

        path = self.write_file(
            "model.ifc",
            b"IFC model"
        )

        version = self.create_version(
            resource["id"],
            [
                self.file_input("model.ifc")
            ]
        )

        # A resource containing an unsealed version is already
        # protected against deletion.

        for activate in [False, True]:
            with self.subTest(activate=activate):
                if activate:
                    self.activate_version(
                        version["id"]
                    )

                previous_project = self.save_project()

                previous_resource = self.call(
                    "resourceGet",
                    id=resource["id"]
                )

                previous_versions = self.call(
                    "versionGetAll",
                    resourceId=resource["id"]
                )

                self.expect_error(
                    "resourceDelete",
                    "RESOURCE_HAS_VERSIONS",
                    id=resource["id"]
                )

                self.assert_project_unchanged(
                    previous_project
                )

                self.assertEqual(
                    self.call(
                        "resourceGet",
                        id=resource["id"]
                    ),
                    previous_resource
                )

                self.assertEqual(
                    self.call(
                        "versionGetAll",
                        resourceId=resource["id"]
                    ),
                    previous_versions
                )

                self.assertEqual(
                    path.read_bytes(),
                    b"IFC model"
                )

        self.assert_valid_project()

    def test_resource_creation_and_deletion_preserve_physical_content(self):
        path = self.write_file(
            "resources/Building model/model.ifc",
            b"Unregistered IFC file"
        )

        previous_paths = set(
            self.root.rglob("*")
        )

        resource = self.create_resource(
            self.scene_id,
            name="Building model"
        )

        self.assertEqual(
            set(self.root.rglob("*")),
            previous_paths
        )

        self.call(
            "resourceDelete",
            id=resource["id"]
        )

        self.assertEqual(
            set(self.root.rglob("*")),
            previous_paths
        )

        self.assertEqual(
            path.read_bytes(),
            b"Unregistered IFC file"
        )

    def test_resource_deletion_preserves_other_resources(self):
        second_scene = self.create_scene(
            name="Building B"
        )

        removed_resource = self.create_resource(
            self.scene_id,
            name="Removed resource"
        )

        retained_resources = [
            self.create_resource(
                self.scene_id,
                name="Retained sibling resource"
            ),
            self.create_resource(
                second_scene["id"],
                name="Retained external resource"
            )
        ]

        self.call(
            "resourceDelete",
            id=removed_resource["id"]
        )

        expected = sorted(
            retained_resources,
            key=lambda resource: resource["globalId"]
        )

        self.assertEqual(
            self.call("resourceGetAll"),
            expected
        )

        self.assertEqual(
            self.call(
                "resourceGetAll",
                sceneId=self.scene_id
            ),
            [retained_resources[0]]
        )

        self.assertEqual(
            self.call(
                "resourceGetAll",
                sceneId=second_scene["id"]
            ),
            [retained_resources[1]]
        )

        self.assert_valid_project()

    # Native reference protection

    def test_native_reference_to_resource_descendant_prevents_deletion(self):
        resource = self.create_resource(
            self.scene_id
        )

        self.save_project()

        document = self.read_manifest()

        scenes_submodel = next(
            submodel
            for submodel in document["submodels"]
            if submodel["idShort"] == "Scenes"
        )

        scene_element = next(
            element
            for element in scenes_submodel["submodelElements"]
            if element["idShort"].startswith("Scene_")
        )

        resources_collection = next(
            element
            for element in scene_element["value"]
            if element["idShort"] == "Resources"
        )

        resource_element = next(
            element
            for element in resources_collection["value"]
            if element["idShort"].startswith("Resource_")
        )

        project_information = next(
            submodel
            for submodel in document["submodels"]
            if submodel["idShort"] == "ProjectInformation"
        )

        # Reference a descendant rather than the resource itself.
        # Removing the resource would invalidate this reference.

        project_information["submodelElements"].append({
            "modelType": "ReferenceElement",
            "idShort": "AdditionalResourceReference",
            "value": {
                "type": "ModelReference",
                "keys": [
                    {
                        "type": "Submodel",
                        "value": scenes_submodel["id"]
                    },
                    {
                        "type": "SubmodelElementCollection",
                        "value": scene_element["idShort"]
                    },
                    {
                        "type": "SubmodelElementCollection",
                        "value": "Resources"
                    },
                    {
                        "type": "SubmodelElementCollection",
                        "value": resource_element["idShort"]
                    },
                    {
                        "type": "SubmodelElementCollection",
                        "value": "Versions"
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

        loaded_resource = next(
            item
            for item in self.call("resourceGetAll")
            if item["globalId"] == resource["globalId"]
        )

        previous_project = self.call(
            "projectGet"
        )

        self.expect_error(
            "resourceDelete",
            "ENTITY_REFERENCED",
            id=loaded_resource["id"]
        )

        self.assertEqual(
            self.call(
                "resourceGet",
                id=loaded_resource["id"]
            ),
            loaded_resource
        )

        self.assert_project_unchanged(
            previous_project
        )

        self.assert_valid_project()

    # Resource verification contract

    def test_empty_resource_verification(self):
        resource = self.create_resource(
            self.scene_id
        )

        previous_project = self.save_project()

        expected = {
            "resourceId": resource["id"],
            "valid": True,
            "versions": []
        }

        self.assertEqual(
            self.call(
                "resourceVerify",
                id=resource["id"]
            ),
            expected
        )

        self.assertEqual(
            self.call(
                "resourceVerifyAll",
                sceneId=self.scene_id
            ),
            {
                "valid": True,
                "resources": [expected]
            }
        )

        self.assert_project_unchanged(
            previous_project
        )

    def test_resource_verification_rejects_foreign_version(self):
        first_resource = self.create_resource(
            self.scene_id,
            name="First resource"
        )

        second_resource = self.create_resource(
            self.scene_id,
            name="Second resource"
        )

        self.write_file(
            "model.ifc",
            b"IFC model"
        )

        version = self.create_version(
            second_resource["id"],
            [
                self.file_input("model.ifc")
            ]
        )

        previous_project = self.save_project()

        self.expect_error(
            "resourceVerify",
            "INVALID_PARAMETERS",
            id=first_resource["id"],
            versionId=version["id"]
        )

        self.assert_project_unchanged(
            previous_project
        )

        verification = self.call(
            "resourceVerify",
            id=second_resource["id"],
            versionId=version["id"]
        )

        self.assertTrue(
            verification["valid"]
        )

        self.assertEqual(
            len(verification["versions"]),
            1
        )

        self.assertEqual(
            verification["versions"][0]["versionId"],
            version["id"]
        )


if __name__ == "__main__":
    unittest.main()