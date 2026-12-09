import unittest

from cli_test_utils import CliTestCase


class SceneTests(CliTestCase):

    SCENE_FIELDS = {
        "id",
        "globalId",
        "name",
        "description",
        "createdAt",
        "updatedAt",
        "resourceIds"
    }

    def setUp(self):
        super().setUp()

        self.create_project()

    # Scene creation and retrieval

    def test_empty_project_contains_no_scenes(self):
        self.assertEqual(
            self.call("sceneGetAll"),
            []
        )

    def test_scene_creation_result_structure(self):
        scene = self.create_scene(
            name="Reactor building",
            description="Main reactor building"
        )

        self.assertEqual(
            set(scene),
            self.SCENE_FIELDS
        )

        self.assertEqual(
            scene["name"],
            "Reactor building"
        )

        self.assertEqual(
            scene["description"],
            "Main reactor building"
        )

        self.assertEqual(
            scene["resourceIds"],
            []
        )

        self.assertEqual(
            scene["createdAt"],
            scene["updatedAt"]
        )

        self.assertEqual(
            self.call(
                "sceneGet",
                id=scene["id"]
            ),
            scene
        )

        self.assertEqual(
            self.call("sceneGetAll"),
            [scene]
        )

        self.assert_valid_project()

    def test_scene_creation_defaults(self):
        scene = self.call(
            "sceneCreate",
            name="Empty scene"
        )

        self.assertEqual(
            scene["description"],
            ""
        )

        self.assertEqual(
            scene["resourceIds"],
            []
        )

        self.assertEqual(
            self.call(
                "resourceGetAll",
                sceneId=scene["id"]
            ),
            []
        )

    def test_scene_creation_does_not_create_physical_directories(self):
        previous_entries = set(
            self.root.iterdir()
        )

        self.create_scene(
            name="Building A"
        )

        self.create_scene(
            name="Building B / Room 42"
        )

        self.assertEqual(
            set(self.root.iterdir()),
            previous_entries
        )

        self.assertFalse(
            self.manifest.exists()
        )

    def test_scene_list_is_sorted_by_persistent_identifier(self):
        scenes = [
            self.create_scene(name=name)
            for name in [
                "Building C",
                "Building A",
                "Building E",
                "Building B",
                "Building D"
            ]
        ]

        expected = sorted(
            scenes,
            key=lambda scene: scene["globalId"]
        )

        self.assertEqual(
            self.call("sceneGetAll"),
            expected
        )

        self.assertEqual(
            self.call("sceneGetAll"),
            expected
        )

    # Creation parameter validation

    def test_invalid_scene_creation_preserves_project(self):
        self.create_scene(
            name="Existing scene"
        )

        previous_project = self.save_project()

        previous_scenes = self.call(
            "sceneGetAll"
        )

        invalid_parameters = [
            {},
            {"description": "Missing name"},
            {"name": ""},
            {"name": None},
            {"name": 42},
            {"name": True},
            {"name": []},
            {"name": {}},
            {
                "name": "Valid name",
                "description": None
            },
            {
                "name": "Valid name",
                "description": 42
            },
            {
                "name": "Valid name",
                "description": True
            },
            {
                "name": "Valid name",
                "description": []
            },
            {
                "name": "Valid name",
                "description": {}
            },
            {
                "name": "Valid name",
                "unknown": True
            }
        ]

        for params in invalid_parameters:
            with self.subTest(params=params):
                self.expect_error(
                    "sceneCreate",
                    "INVALID_PARAMETERS",
                    **params
                )

                self.assertEqual(
                    self.call("sceneGetAll"),
                    previous_scenes
                )

                self.assert_project_unchanged(
                    previous_project
                )

        self.assert_valid_project()

    # Descriptive metadata

    def test_partial_scene_updates_preserve_other_fields(self):
        scene = self.create_scene(
            name="Original scene",
            description="Original description"
        )

        resource = self.create_resource(
            scene["id"]
        )

        previous = self.call(
            "sceneGet",
            id=scene["id"]
        )

        updates = [
            {
                "name": "Renamed scene"
            },
            {
                "description": "Updated description"
            },
            {
                "description": ""
            },
            {
                "name": "Final name",
                "description": "Final description"
            }
        ]

        for params in updates:
            with self.subTest(params=params):
                current = self.call(
                    "sceneUpdate",
                    id=scene["id"],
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
                        "sceneGet",
                        id=scene["id"]
                    ),
                    current
                )

                self.assertEqual(
                    self.call(
                        "resourceGet",
                        id=resource["id"]
                    ),
                    resource
                )

                previous = current

        self.assert_valid_project()

    def test_scene_metadata_preserves_unicode_and_whitespace(self):
        name = "  Bâtiment réacteur — 東京  "

        description = (
            "Zone de démantèlement\n"
            "Radiological measurements: α, β, γ\n"
            'Location: "Room 42"'
        )

        scene = self.create_scene(
            name=name,
            description=description
        )

        self.assertEqual(
            scene["name"],
            name
        )

        self.assertEqual(
            scene["description"],
            description
        )

        updated = self.call(
            "sceneUpdate",
            id=scene["id"],
            name="Salle de contrôle — Δοκιμή",
            description="Évaluation radiologique\n\tRésultats"
        )

        self.assertEqual(
            updated["name"],
            "Salle de contrôle — Δοκιμή"
        )

        self.assertEqual(
            updated["description"],
            "Évaluation radiologique\n\tRésultats"
        )

        self.assert_valid_project()

    def test_invalid_scene_updates_leave_scene_unchanged(self):
        scene = self.create_scene(
            name="Original scene",
            description="Original description"
        )

        resource = self.create_resource(
            scene["id"]
        )

        previous_project = self.save_project()

        previous_scene = self.call(
            "sceneGet",
            id=scene["id"]
        )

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
                    "sceneUpdate",
                    "INVALID_PARAMETERS",
                    id=scene["id"],
                    **params
                )

                self.assertEqual(
                    self.call(
                        "sceneGet",
                        id=scene["id"]
                    ),
                    previous_scene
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

    def test_managed_scene_fields_cannot_be_updated(self):
        scene = self.create_scene()

        previous_project = self.save_project()

        immutable_fields = {
            "createdAt": "2000-01-01T00:00:00Z",
            "updatedAt": "2000-01-01T00:00:00Z",
            "resourceIds": ["resource:999"],
            "path": "scenes/other"
        }

        for field, value in immutable_fields.items():
            with self.subTest(field=field):
                self.expect_error(
                    "sceneUpdate",
                    "INVALID_PARAMETERS",
                    id=scene["id"],
                    name="Rejected update",
                    **{field: value}
                )

                self.assertEqual(
                    self.call(
                        "sceneGet",
                        id=scene["id"]
                    ),
                    scene
                )

                self.assert_project_unchanged(
                    previous_project
                )

        self.assert_valid_project()

    # Scene resource associations

    def test_scene_resource_ids_match_owned_resources(self):
        first_scene = self.create_scene(
            name="Building A"
        )

        second_scene = self.create_scene(
            name="Building B"
        )

        first_resources = [
            self.create_resource(
                first_scene["id"],
                name="Building model",
                resource_type="IFC"
            ),
            self.create_resource(
                first_scene["id"],
                name="Simulation geometry",
                resource_type="GDML"
            ),
            self.create_resource(
                first_scene["id"],
                name="Radiation field",
                resource_type="RADIATION_FIELD"
            )
        ]

        second_resources = [
            self.create_resource(
                second_scene["id"],
                name="Mission record",
                resource_type="RECORD"
            )
        ]

        cases = [
            (first_scene, first_resources),
            (second_scene, second_resources)
        ]

        for scene, resources in cases:
            with self.subTest(scene_id=scene["id"]):
                expected_ids = [
                    resource["id"]
                    for resource in sorted(
                        resources,
                        key=lambda resource: resource["globalId"]
                    )
                ]

                current = self.call(
                    "sceneGet",
                    id=scene["id"]
                )

                self.assertEqual(
                    current["resourceIds"],
                    expected_ids
                )

                filtered_resources = self.call(
                    "resourceGetAll",
                    sceneId=scene["id"]
                )

                self.assertEqual(
                    [
                        resource["id"]
                        for resource in filtered_resources
                    ],
                    expected_ids
                )

                for resource in filtered_resources:
                    self.assertEqual(
                        resource["sceneId"],
                        scene["id"]
                    )

        self.assert_valid_project()

    def test_resource_deletion_updates_scene_associations(self):
        scene = self.create_scene()

        resources = [
            self.create_resource(
                scene["id"],
                name=f"Resource {index}"
            )
            for index in range(3)
        ]

        remaining = sorted(
            resources,
            key=lambda resource: resource["globalId"]
        )

        for resource in resources:
            self.call(
                "resourceDelete",
                id=resource["id"]
            )

            remaining.remove(resource)

            current = self.call(
                "sceneGet",
                id=scene["id"]
            )

            self.assertEqual(
                current["resourceIds"],
                [
                    item["id"]
                    for item in remaining
                ]
            )

        self.assertEqual(
            self.call(
                "sceneGet",
                id=scene["id"]
            )["resourceIds"],
            []
        )

        self.assert_valid_project()

    def test_scene_rename_preserves_resource_files_and_relationships(self):
        source_scene = self.create_scene(
            name="Simulation scene"
        )

        target_scene = self.create_scene(
            name="Geometry scene"
        )

        source_resource = self.create_resource(
            source_scene["id"],
            resource_type="RADIATION_FIELD"
        )

        target_resource = self.create_resource(
            target_scene["id"],
            resource_type="IFC"
        )

        model_path = self.write_file(
            "scenes/geometry/model.ifc",
            b"IFC model"
        )

        field_path = self.write_file(
            "scenes/simulation/field.raw",
            b"Radiation field"
        )

        target_version = self.create_version(
            target_resource["id"],
            [
                self.file_input(
                    "scenes/geometry/model.ifc"
                )
            ]
        )

        self.activate_version(
            target_version["id"]
        )

        source_version = self.create_version(
            source_resource["id"],
            [
                self.file_input(
                    "scenes/simulation/field.raw"
                )
            ]
        )

        relationship = self.create_relationship(
            source_version["id"],
            target_version["id"]
        )

        self.activate_version(
            source_version["id"]
        )

        previous_resources = self.call(
            "resourceGetAll"
        )

        previous_versions = {
            resource["id"]: self.call(
                "versionGetAll",
                resourceId=resource["id"]
            )
            for resource in previous_resources
        }

        previous_relationships = self.call(
            "relationshipGetAll"
        )

        previous_ancestors = self.call(
            "provenanceGetAncestors",
            id=source_version["id"]
        )

        previous_paths = set(
            self.root.rglob("*")
        )

        for scene, name in [
            (source_scene, "Renamed simulation scene"),
            (target_scene, "Renamed geometry scene")
        ]:
            self.call(
                "sceneUpdate",
                id=scene["id"],
                name=name
            )

        self.assertEqual(
            self.call("resourceGetAll"),
            previous_resources
        )

        for resource_id, versions in previous_versions.items():
            self.assertEqual(
                self.call(
                    "versionGetAll",
                    resourceId=resource_id
                ),
                versions
            )

        self.assertEqual(
            self.call("relationshipGetAll"),
            previous_relationships
        )

        self.assertEqual(
            self.call(
                "provenanceGetAncestors",
                id=source_version["id"]
            ),
            previous_ancestors
        )

        self.assertEqual(
            self.call(
                "relationshipGet",
                id=relationship["id"]
            )["targetId"],
            target_version["id"]
        )

        self.assertEqual(
            set(self.root.rglob("*")),
            previous_paths
        )

        self.assertEqual(
            model_path.read_bytes(),
            b"IFC model"
        )

        self.assertEqual(
            field_path.read_bytes(),
            b"Radiation field"
        )

        self.assertTrue(
            self.call("resourceVerifyAll")["valid"]
        )

        self.assert_valid_project()

    # Scene deletion

    def test_empty_scene_can_be_deleted(self):
        scene = self.create_scene()

        self.save_project()

        result = self.call(
            "sceneDelete",
            id=scene["id"]
        )

        self.assertEqual(
            result,
            {}
        )

        self.assertEqual(
            self.call("sceneGetAll"),
            []
        )

        project = self.call(
            "projectGet"
        )

        self.assertEqual(
            project["sceneIds"],
            []
        )

        self.assertTrue(
            project["dirty"]
        )

        self.assert_valid_project()

    def test_scene_with_empty_resource_cannot_be_deleted(self):
        scene = self.create_scene()

        self.create_resource(
            scene["id"]
        )

        previous_project = self.save_project()

        previous_scenes = self.call(
            "sceneGetAll"
        )

        previous_resources = self.call(
            "resourceGetAll"
        )

        self.expect_error(
            "sceneDelete",
            "SCENE_NOT_EMPTY",
            id=scene["id"]
        )

        self.assert_project_unchanged(
            previous_project
        )

        self.assertEqual(
            self.call("sceneGetAll"),
            previous_scenes
        )

        self.assertEqual(
            self.call("resourceGetAll"),
            previous_resources
        )

        self.assert_valid_project()

    def test_scene_can_be_deleted_after_removing_all_resources(self):
        scene = self.create_scene()

        resources = [
            self.create_resource(
                scene["id"],
                name=f"Resource {index}"
            )
            for index in range(2)
        ]

        self.call(
            "resourceDelete",
            id=resources[0]["id"]
        )

        self.expect_error(
            "sceneDelete",
            "SCENE_NOT_EMPTY",
            id=scene["id"]
        )

        self.call(
            "resourceDelete",
            id=resources[1]["id"]
        )

        self.assertEqual(
            self.call(
                "sceneDelete",
                id=scene["id"]
            ),
            {}
        )

        self.assertEqual(
            self.call("sceneGetAll"),
            []
        )

        self.assertEqual(
            self.call("resourceGetAll"),
            []
        )

        self.assert_valid_project()

    def test_scene_deletion_preserves_other_scenes_and_resources(self):
        removed_scene = self.create_scene(
            name="Removed building"
        )

        retained_scene = self.create_scene(
            name="Retained building"
        )

        retained_resource = self.create_resource(
            retained_scene["id"]
        )

        path = self.write_file(
            "retained/model.ifc",
            b"Retained IFC model"
        )

        retained_version = self.create_version(
            retained_resource["id"],
            [
                self.file_input(
                    "retained/model.ifc"
                )
            ]
        )

        self.activate_version(
            retained_version["id"]
        )

        previous_scene = self.call(
            "sceneGet",
            id=retained_scene["id"]
        )

        previous_resource = self.call(
            "resourceGet",
            id=retained_resource["id"]
        )

        previous_version = self.call(
            "versionGet",
            id=retained_version["id"]
        )

        self.call(
            "sceneDelete",
            id=removed_scene["id"]
        )

        self.assertEqual(
            self.call("sceneGetAll"),
            [previous_scene]
        )

        self.assertEqual(
            self.call("resourceGetAll"),
            [previous_resource]
        )

        self.assertEqual(
            self.call(
                "versionGet",
                id=retained_version["id"]
            ),
            previous_version
        )

        self.assertEqual(
            path.read_bytes(),
            b"Retained IFC model"
        )

        self.assert_valid_project()

    def test_scene_deletion_does_not_remove_physical_content(self):
        path = self.write_file(
            "Building A/unregistered.ifc",
            b"Unregistered IFC file"
        )

        scene = self.create_scene(
            name="Building A"
        )

        self.call(
            "sceneDelete",
            id=scene["id"]
        )

        self.assertTrue(
            path.parent.is_dir()
        )

        self.assertTrue(
            path.is_file()
        )

        self.assertEqual(
            path.read_bytes(),
            b"Unregistered IFC file"
        )

    # Native reference protection

    def test_scene_referenced_by_native_element_cannot_be_deleted(self):
        scene = self.create_scene()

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

        project_information = next(
            submodel
            for submodel in document["submodels"]
            if submodel["idShort"] == "ProjectInformation"
        )

        project_information["submodelElements"].append({
            "modelType": "ReferenceElement",
            "idShort": "AdditionalSceneReference",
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

        loaded_scene = next(
            item
            for item in self.call("sceneGetAll")
            if item["globalId"] == scene["globalId"]
        )

        previous_project = self.call(
            "projectGet"
        )

        self.expect_error(
            "sceneDelete",
            "ENTITY_REFERENCED",
            id=loaded_scene["id"]
        )

        self.assertEqual(
            self.call(
                "sceneGet",
                id=loaded_scene["id"]
            ),
            loaded_scene
        )

        self.assert_project_unchanged(
            previous_project
        )

        self.assert_valid_project()


if __name__ == "__main__":
    unittest.main()