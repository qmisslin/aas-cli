import time
import unittest

from datetime import datetime, timezone

from cli_test_utils import CliTestCase


class ProjectTests(CliTestCase):

    PROJECT_FIELDS = {
        "aasId",
        "globalAssetId",
        "name",
        "description",
        "createdAt",
        "updatedAt",
        "sceneIds",
        "path",
        "dirty"
    }

    # Timestamp helpers

    def parse_timestamp(self, value):
        self.assertIsInstance(value, str)

        self.assertRegex(
            value,
            r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$"
        )

        return datetime.strptime(
            value,
            "%Y-%m-%dT%H:%M:%SZ"
        ).replace(
            tzinfo=timezone.utc
        )

    def assert_timestamp_order(self, entity):
        created_at = self.parse_timestamp(
            entity["createdAt"]
        )

        updated_at = self.parse_timestamp(
            entity["updatedAt"]
        )

        self.assertLessEqual(
            created_at,
            updated_at
        )

    def wait_for_next_timestamp(self, previous):
        previous_timestamp = self.parse_timestamp(
            previous
        ).timestamp()

        deadline = time.monotonic() + 5

        # Persisted timestamps have one-second precision.

        while int(time.time()) <= previous_timestamp:
            if time.monotonic() >= deadline:
                self.fail(
                    "System clock did not advance beyond the previous timestamp"
                )

            time.sleep(0.02)

    def assert_timestamp_advanced(self, previous, current):
        self.assertEqual(
            current["createdAt"],
            previous["createdAt"]
        )

        self.assertGreater(
            self.parse_timestamp(current["updatedAt"]),
            self.parse_timestamp(previous["updatedAt"])
        )

        self.assert_timestamp_order(current)

    # Project metadata

    def test_project_result_structure(self):
        project = self.create_project(
            name="Ignalina NPP",
            description="Nuclear decommissioning project"
        )

        self.assertEqual(
            set(project),
            self.PROJECT_FIELDS
        )

        self.assertEqual(
            project["name"],
            "Ignalina NPP"
        )

        self.assertEqual(
            project["description"],
            "Nuclear decommissioning project"
        )

        self.assertEqual(
            project["path"],
            self.manifest.as_posix()
        )

        self.assertEqual(
            project["sceneIds"],
            []
        )

        self.assertIs(
            project["dirty"],
            True
        )

        self.assert_timestamp_order(project)

        self.assertEqual(
            project["createdAt"],
            project["updatedAt"]
        )

        self.assertEqual(
            self.call("projectGet"),
            project
        )

    def test_default_project_description(self):
        project = self.call(
            "create",
            path=str(self.manifest),
            name="Project without description"
        )

        self.assertEqual(
            project["description"],
            ""
        )

        self.assert_valid_project()

    def test_project_creation_timestamps(self):
        before = datetime.now(
            timezone.utc
        ).replace(
            microsecond=0
        )

        project = self.create_project()

        after = datetime.now(
            timezone.utc
        ).replace(
            microsecond=0
        )

        created_at = self.parse_timestamp(
            project["createdAt"]
        )

        updated_at = self.parse_timestamp(
            project["updatedAt"]
        )

        self.assertLessEqual(
            before,
            created_at
        )

        self.assertLessEqual(
            created_at,
            after
        )

        self.assertEqual(
            created_at,
            updated_at
        )

    # Partial metadata updates

    def test_project_partial_updates_preserve_other_fields(self):
        self.create_project(
            name="Original project",
            description="Original description"
        )

        self.create_scene(
            name="Building A"
        )

        previous = self.save_project()

        updates = [
            {"name": "Renamed project"},
            {"description": "Updated description"},
            {"description": ""},
            {
                "name": "Final project name",
                "description": "Final description"
            }
        ]

        for params in updates:
            with self.subTest(params=params):
                current = self.call(
                    "projectUpdate",
                    **params
                )

                expected = {
                    **previous,
                    **params,
                    "updatedAt": current["updatedAt"],
                    "dirty": True
                }

                self.assertEqual(
                    current,
                    expected
                )

                self.assertGreaterEqual(
                    self.parse_timestamp(current["updatedAt"]),
                    self.parse_timestamp(previous["updatedAt"])
                )

                self.assertEqual(
                    self.call("projectGet"),
                    current
                )

                previous = current

        self.assert_valid_project()

    def test_project_metadata_preserves_unicode_and_whitespace(self):
        name = "  Centrale nucléaire — 日本語  "

        description = (
            "Decommissioning project\n"
            "Radiological assessment: α, β, γ\n"
            'Document: "technical report"'
        )

        project = self.create_project(
            name=name,
            description=description
        )

        self.assertEqual(
            project["name"],
            name
        )

        self.assertEqual(
            project["description"],
            description
        )

        updated_name = "Projet de démantèlement — Δοκιμή"
        updated_description = "Évaluation radiologique\n\tRésultats"

        updated = self.call(
            "projectUpdate",
            name=updated_name,
            description=updated_description
        )

        self.assertEqual(
            updated["name"],
            updated_name
        )

        self.assertEqual(
            updated["description"],
            updated_description
        )

        self.save_project()

        loaded = self.load_project()

        self.assertEqual(
            loaded["name"],
            updated_name
        )

        self.assertEqual(
            loaded["description"],
            updated_description
        )

        self.assert_valid_project()

    # Metadata validation

    def test_invalid_project_updates_leave_project_unchanged(self):
        self.create_project(
            name="Original project",
            description="Original description"
        )

        self.create_scene()

        previous = self.save_project()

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
                    "projectUpdate",
                    "INVALID_PARAMETERS",
                    **params
                )

                self.assert_project_unchanged(
                    previous
                )

        self.assert_valid_project()

    def test_managed_project_fields_cannot_be_updated(self):
        self.create_project()

        previous = self.save_project()

        immutable_fields = {
            "createdAt": "2000-01-01T00:00:00Z",
            "updatedAt": "2000-01-01T00:00:00Z",
            "sceneIds": [],
            "path": str(self.root / "other.aas.json"),
            "dirty": True
        }

        for field, value in immutable_fields.items():
            with self.subTest(field=field):
                self.expect_error(
                    "projectUpdate",
                    "INVALID_PARAMETERS",
                    name="Rejected update",
                    **{field: value}
                )

                self.assert_project_unchanged(
                    previous
                )

        self.assert_valid_project()

    # Project scene associations

    def test_project_scene_ids_match_existing_scenes(self):
        self.create_project()

        scenes = [
            self.create_scene(name="Building A"),
            self.create_scene(name="Building B"),
            self.create_scene(name="Building C")
        ]

        expected_ids = [
            scene["id"]
            for scene in sorted(
                scenes,
                key=lambda scene: scene["globalId"]
            )
        ]

        self.assertEqual(
            self.call("projectGet")["sceneIds"],
            expected_ids
        )

        removed_scene = scenes[1]

        self.call(
            "sceneDelete",
            id=removed_scene["id"]
        )

        expected_ids.remove(
            removed_scene["id"]
        )

        self.assertEqual(
            self.call("projectGet")["sceneIds"],
            expected_ids
        )

        self.assertEqual(
            [
                scene["id"]
                for scene in self.call("sceneGetAll")
            ],
            expected_ids
        )

        self.assert_valid_project()

    # Modification timestamps

    def test_project_metadata_update_advances_timestamp(self):
        previous = self.create_project(
            name="Original project"
        )

        self.wait_for_next_timestamp(
            previous["updatedAt"]
        )

        current = self.call(
            "projectUpdate",
            name="Updated project"
        )

        self.assert_timestamp_advanced(
            previous,
            current
        )

    def test_project_update_does_not_change_child_timestamps(self):
        self.create_project()

        scene = self.create_scene()

        resource = self.create_resource(
            scene["id"]
        )

        previous_project = self.save_project()

        previous_scene = self.call(
            "sceneGet",
            id=scene["id"]
        )

        previous_resource = self.call(
            "resourceGet",
            id=resource["id"]
        )

        self.wait_for_next_timestamp(
            previous_project["updatedAt"]
        )

        updated = self.call(
            "projectUpdate",
            description="Updated project metadata"
        )

        self.assert_timestamp_advanced(
            previous_project,
            updated
        )

        self.assertEqual(
            self.call("sceneGet", id=scene["id"]),
            previous_scene
        )

        self.assertEqual(
            self.call("resourceGet", id=resource["id"]),
            previous_resource
        )

    def test_scene_update_propagates_timestamp_to_project(self):
        self.create_project()

        first_scene = self.create_scene(
            name="Building A"
        )

        second_scene = self.create_scene(
            name="Building B"
        )

        resource = self.create_resource(
            first_scene["id"]
        )

        previous_project = self.save_project()

        previous_scene = self.call(
            "sceneGet",
            id=first_scene["id"]
        )

        unaffected_scene = self.call(
            "sceneGet",
            id=second_scene["id"]
        )

        unaffected_resource = self.call(
            "resourceGet",
            id=resource["id"]
        )

        self.wait_for_next_timestamp(
            previous_project["updatedAt"]
        )

        updated_scene = self.call(
            "sceneUpdate",
            id=first_scene["id"],
            name="Renamed building"
        )

        updated_project = self.call(
            "projectGet"
        )

        self.assert_timestamp_advanced(
            previous_scene,
            updated_scene
        )

        self.assert_timestamp_advanced(
            previous_project,
            updated_project
        )

        self.assertEqual(
            updated_scene["updatedAt"],
            updated_project["updatedAt"]
        )

        self.assertEqual(
            self.call("sceneGet", id=second_scene["id"]),
            unaffected_scene
        )

        self.assertEqual(
            self.call("resourceGet", id=resource["id"]),
            unaffected_resource
        )

    def test_resource_mutations_propagate_timestamps(self):
        self.create_project()

        first_scene = self.create_scene(
            name="Building A"
        )

        second_scene = self.create_scene(
            name="Building B"
        )

        resource = self.create_resource(
            first_scene["id"],
            name="Building model"
        )

        sibling_resource = self.create_resource(
            first_scene["id"],
            name="Additional resource"
        )

        self.write_file(
            "model.ifc",
            b"IFC model"
        )

        self.save_project()

        unaffected_scene = self.call(
            "sceneGet",
            id=second_scene["id"]
        )

        unaffected_resource = self.call(
            "resourceGet",
            id=sibling_resource["id"]
        )

        def update_resource():
            return self.call(
                "resourceUpdate",
                id=resource["id"],
                name="Updated building model"
            )

        def create_version():
            return self.create_version(
                resource["id"],
                [self.file_input("model.ifc")]
            )

        def activate_version():
            versions = self.call(
                "versionGetAll",
                resourceId=resource["id"]
            )

            return self.activate_version(
                versions[-1]["id"]
            )

        mutations = [
            update_resource,
            create_version,
            activate_version
        ]

        for mutation in mutations:
            with self.subTest(mutation=mutation.__name__):
                previous_project = self.call(
                    "projectGet"
                )

                previous_scene = self.call(
                    "sceneGet",
                    id=first_scene["id"]
                )

                previous_resource = self.call(
                    "resourceGet",
                    id=resource["id"]
                )

                self.wait_for_next_timestamp(
                    max(
                        previous_project["updatedAt"],
                        previous_scene["updatedAt"],
                        previous_resource["updatedAt"]
                    )
                )

                mutation()

                current_project = self.call(
                    "projectGet"
                )

                current_scene = self.call(
                    "sceneGet",
                    id=first_scene["id"]
                )

                current_resource = self.call(
                    "resourceGet",
                    id=resource["id"]
                )

                self.assert_timestamp_advanced(
                    previous_project,
                    current_project
                )

                self.assert_timestamp_advanced(
                    previous_scene,
                    current_scene
                )

                self.assert_timestamp_advanced(
                    previous_resource,
                    current_resource
                )

                self.assertEqual(
                    current_project["updatedAt"],
                    current_scene["updatedAt"]
                )

                self.assertEqual(
                    current_scene["updatedAt"],
                    current_resource["updatedAt"]
                )

                self.assertEqual(
                    self.call(
                        "sceneGet",
                        id=second_scene["id"]
                    ),
                    unaffected_scene
                )

                self.assertEqual(
                    self.call(
                        "resourceGet",
                        id=sibling_resource["id"]
                    ),
                    unaffected_resource
                )

                self.assertTrue(
                    current_project["dirty"]
                )

        self.assert_valid_project()

    def test_relationship_mutations_only_update_source_hierarchy(self):
        self.create_project()

        source_scene = self.create_scene(
            name="Simulation scene"
        )

        target_scene = self.create_scene(
            name="Geometry scene"
        )

        source_resource = self.create_resource(
            source_scene["id"],
            name="Simulation result",
            resource_type="RADIATION_FIELD"
        )

        target_resource = self.create_resource(
            target_scene["id"],
            name="Geometry model",
            resource_type="IFC"
        )

        self.write_file(
            "field.raw",
            b"Radiation field"
        )

        self.write_file(
            "model.ifc",
            b"IFC model"
        )

        target_version = self.create_version(
            target_resource["id"],
            [self.file_input("model.ifc")]
        )

        self.activate_version(
            target_version["id"]
        )

        source_version = self.create_version(
            source_resource["id"],
            [self.file_input("field.raw")]
        )

        self.save_project()

        unaffected_scene = self.call(
            "sceneGet",
            id=target_scene["id"]
        )

        unaffected_resource = self.call(
            "resourceGet",
            id=target_resource["id"]
        )

        unaffected_version = self.call(
            "versionGet",
            id=target_version["id"]
        )

        relationship_id = None

        def create_relationship():
            nonlocal relationship_id

            relationship = self.create_relationship(
                source_version["id"],
                target_version["id"]
            )

            relationship_id = relationship["id"]

        def update_relationship():
            self.call(
                "relationshipUpdate",
                id=relationship_id,
                type="http://www.w3.org/ns/prov#wasDerivedFrom"
            )

        def delete_relationship():
            self.call(
                "relationshipDelete",
                id=relationship_id
            )

        mutations = [
            create_relationship,
            update_relationship,
            delete_relationship
        ]

        for mutation in mutations:
            with self.subTest(mutation=mutation.__name__):
                previous_project = self.call(
                    "projectGet"
                )

                previous_scene = self.call(
                    "sceneGet",
                    id=source_scene["id"]
                )

                previous_resource = self.call(
                    "resourceGet",
                    id=source_resource["id"]
                )

                self.wait_for_next_timestamp(
                    max(
                        previous_project["updatedAt"],
                        previous_scene["updatedAt"],
                        previous_resource["updatedAt"]
                    )
                )

                mutation()

                current_project = self.call(
                    "projectGet"
                )

                current_scene = self.call(
                    "sceneGet",
                    id=source_scene["id"]
                )

                current_resource = self.call(
                    "resourceGet",
                    id=source_resource["id"]
                )

                self.assert_timestamp_advanced(
                    previous_project,
                    current_project
                )

                self.assert_timestamp_advanced(
                    previous_scene,
                    current_scene
                )

                self.assert_timestamp_advanced(
                    previous_resource,
                    current_resource
                )

                self.assertEqual(
                    current_project["updatedAt"],
                    current_scene["updatedAt"]
                )

                self.assertEqual(
                    current_scene["updatedAt"],
                    current_resource["updatedAt"]
                )

                self.assertEqual(
                    self.call(
                        "sceneGet",
                        id=target_scene["id"]
                    ),
                    unaffected_scene
                )

                self.assertEqual(
                    self.call(
                        "resourceGet",
                        id=target_resource["id"]
                    ),
                    unaffected_resource
                )

                self.assertEqual(
                    self.call(
                        "versionGet",
                        id=target_version["id"]
                    ),
                    unaffected_version
                )

                self.assertEqual(
                    self.call(
                        "versionGet",
                        id=source_version["id"]
                    ),
                    source_version
                )

        self.assert_valid_project()

    def test_save_and_load_preserve_project_timestamps(self):
        self.create_project()

        self.create_scene()

        previous = self.call(
            "projectGet"
        )

        self.wait_for_next_timestamp(
            previous["updatedAt"]
        )

        saved = self.save_project()

        self.assertEqual(
            saved["createdAt"],
            previous["createdAt"]
        )

        self.assertEqual(
            saved["updatedAt"],
            previous["updatedAt"]
        )

        self.wait_for_next_timestamp(
            saved["updatedAt"]
        )

        loaded = self.load_project()

        self.assertEqual(
            loaded["createdAt"],
            saved["createdAt"]
        )

        self.assertEqual(
            loaded["updatedAt"],
            saved["updatedAt"]
        )

        self.assertFalse(
            loaded["dirty"]
        )

        self.assert_valid_project()


if __name__ == "__main__":
    unittest.main()