import unittest
import uuid

from cli_test_utils import CliTestCase


class IdentifierTests(CliTestCase):

    # Identifier helpers

    def assert_global_id(self, identifier):
        self.assertIsInstance(identifier, str)
        self.assertTrue(identifier.startswith("urn:uuid:"))

        parsed = uuid.UUID(identifier[9:])

        self.assertEqual(parsed.version, 4)
        self.assertEqual(parsed.variant, uuid.RFC_4122)
        self.assertEqual(identifier, parsed.urn)

    def assert_session_id(self, identifier):
        self.assertIsInstance(identifier, str)
        self.assertTrue(identifier)

    def collect_entities(self):
        scenes = self.call("sceneGetAll")
        resources = self.call("resourceGetAll")

        versions = []

        for resource in resources:
            versions.extend(
                self.call(
                    "versionGetAll",
                    resourceId=resource["id"]
                )
            )

        relationships = self.call("relationshipGetAll")

        return {
            "scene": scenes,
            "resource": resources,
            "version": versions,
            "relationship": relationships
        }

    def collect_identifiers(self):
        return {
            entity_type: {
                entity["globalId"]: entity["id"]
                for entity in entities
            }
            for entity_type, entities in self.collect_entities().items()
        }

    @staticmethod
    def flatten_identifiers(identifiers):
        return {
            session_id
            for entities in identifiers.values()
            for session_id in entities.values()
        }

    # Project fixture

    def create_fixture(self):
        project = self.create_project()

        first_scene = self.create_scene(
            name="Building A"
        )

        second_scene = self.create_scene(
            name="Building B"
        )

        model = self.create_resource(
            first_scene["id"],
            name="Building model",
            resource_type="IFC"
        )

        radiation = self.create_resource(
            second_scene["id"],
            name="Radiation field",
            resource_type="RADIATION_FIELD"
        )

        self.write_file(
            "model-v1.ifc",
            b"IFC version 1"
        )

        self.write_file(
            "model-v2.ifc",
            b"IFC version 2"
        )

        self.write_file(
            "field.raw",
            b"Radiation field"
        )

        model_v1 = self.create_version(
            model["id"],
            [self.file_input("model-v1.ifc")]
        )

        model_v2 = self.create_version(
            model["id"],
            [self.file_input("model-v2.ifc")]
        )

        self.activate_version(model_v1["id"])

        radiation_v1 = self.create_version(
            radiation["id"],
            [self.file_input("field.raw")]
        )

        relationship = self.create_relationship(
            radiation_v1["id"],
            model_v1["id"]
        )

        return {
            "project": project,
            "first_scene": first_scene,
            "second_scene": second_scene,
            "model": model,
            "radiation": radiation,
            "model_v1": model_v1,
            "model_v2": model_v2,
            "radiation_v1": radiation_v1,
            "relationship": relationship
        }

    # Persistent identifier format and uniqueness

    def test_project_identifiers_are_distinct_uuid_v4(self):
        project = self.create_project()

        self.assert_global_id(project["aasId"])
        self.assert_global_id(project["globalAssetId"])

        self.assertNotEqual(
            project["aasId"],
            project["globalAssetId"]
        )

        self.assertNotIn("id", project)
        self.assertNotIn("globalId", project)

    def test_all_persistent_identifiers_are_unique(self):
        fixture = self.create_fixture()

        project = fixture["project"]

        global_ids = [
            project["aasId"],
            project["globalAssetId"]
        ]

        for entity_type, entities in self.collect_entities().items():
            for entity in entities:
                with self.subTest(
                    entity_type=entity_type,
                    entity_id=entity["id"]
                ):
                    self.assert_global_id(
                        entity["globalId"]
                    )

                    global_ids.append(
                        entity["globalId"]
                    )

        self.assertEqual(
            len(global_ids),
            len(set(global_ids))
        )

    def test_session_identifiers_are_unique_across_entity_types(self):
        self.create_fixture()

        session_ids = []

        for entity_type, entities in self.collect_entities().items():
            for entity in entities:
                with self.subTest(
                    entity_type=entity_type
                ):
                    self.assert_session_id(
                        entity["id"]
                    )

                    self.assertNotEqual(
                        entity["id"],
                        entity["globalId"]
                    )

                    session_ids.append(
                        entity["id"]
                    )

        self.assertEqual(
            len(session_ids),
            len(set(session_ids))
        )

    def test_duplicate_names_do_not_share_identifiers(self):
        self.create_project()

        first_scene = self.create_scene(
            name="Building"
        )

        second_scene = self.create_scene(
            name="Building"
        )

        first_resource = self.create_resource(
            first_scene["id"],
            name="Model"
        )

        second_resource = self.create_resource(
            first_scene["id"],
            name="Model"
        )

        third_resource = self.create_resource(
            second_scene["id"],
            name="Model"
        )

        entities = [
            first_scene,
            second_scene,
            first_resource,
            second_resource,
            third_resource
        ]

        self.assertEqual(
            len({entity["id"] for entity in entities}),
            len(entities)
        )

        self.assertEqual(
            len({entity["globalId"] for entity in entities}),
            len(entities)
        )

    # Identifier stability during mutations

    def test_identifiers_remain_stable_after_metadata_updates(self):
        fixture = self.create_fixture()

        previous = self.collect_identifiers()

        project = self.call(
            "projectUpdate",
            name="Updated project",
            description="Updated description"
        )

        self.assertEqual(
            project["aasId"],
            fixture["project"]["aasId"]
        )

        self.assertEqual(
            project["globalAssetId"],
            fixture["project"]["globalAssetId"]
        )

        self.call(
            "sceneUpdate",
            id=fixture["first_scene"]["id"],
            name="Renamed building"
        )

        self.call(
            "resourceUpdate",
            id=fixture["model"]["id"],
            name="Renamed model"
        )

        self.call(
            "relationshipUpdate",
            id=fixture["relationship"]["id"],
            type="http://www.w3.org/ns/prov#wasDerivedFrom"
        )

        self.assertEqual(
            self.collect_identifiers(),
            previous
        )

        self.assert_valid_project()

    def test_identifiers_remain_stable_after_version_activation(self):
        fixture = self.create_fixture()

        previous = self.collect_identifiers()

        for version in [
            fixture["model_v2"],
            fixture["model_v1"],
            fixture["radiation_v1"]
        ]:
            with self.subTest(
                version_id=version["id"]
            ):
                self.activate_version(
                    version["id"]
                )

                self.assertEqual(
                    self.collect_identifiers(),
                    previous
                )

        self.assert_valid_project()

    def test_existing_identifiers_remain_stable_after_insertions(self):
        fixture = self.create_fixture()

        previous = self.collect_identifiers()

        scene = self.create_scene()

        resource = self.create_resource(
            scene["id"]
        )

        self.write_file(
            "additional.ifc",
            b"Additional model"
        )

        version = self.create_version(
            resource["id"],
            [self.file_input("additional.ifc")]
        )

        self.create_relationship(
            version["id"],
            fixture["model_v1"]["id"]
        )

        current = self.collect_identifiers()

        for entity_type, entities in previous.items():
            for global_id, session_id in entities.items():
                with self.subTest(
                    entity_type=entity_type,
                    global_id=global_id
                ):
                    self.assertEqual(
                        current[entity_type][global_id],
                        session_id
                    )

            self.assertEqual(
                len(current[entity_type]),
                len(entities) + 1
            )

        self.assert_valid_project()

    def test_save_does_not_change_identifiers(self):
        fixture = self.create_fixture()

        previous = self.collect_identifiers()

        saved = self.save_project()

        self.assertEqual(
            self.collect_identifiers(),
            previous
        )

        self.assertEqual(
            saved["aasId"],
            fixture["project"]["aasId"]
        )

        self.assertEqual(
            saved["globalAssetId"],
            fixture["project"]["globalAssetId"]
        )

        destination = self.root / "renamed.aas.json"

        renamed = self.save_project(
            path=destination
        )

        self.assertEqual(
            self.collect_identifiers(),
            previous
        )

        self.assertEqual(
            renamed["aasId"],
            saved["aasId"]
        )

        self.assertEqual(
            renamed["globalAssetId"],
            saved["globalAssetId"]
        )

    # Identifier deletion and non-reuse

    def test_deleted_scene_identifiers_are_not_reused(self):
        self.create_project()

        retained = self.create_scene(
            name="Retained scene"
        )

        issued_session_ids = set()
        issued_global_ids = set()

        for _ in range(5):
            scene = self.create_scene(
                name="Temporary scene"
            )

            self.assertNotIn(
                scene["id"],
                issued_session_ids
            )

            self.assertNotIn(
                scene["globalId"],
                issued_global_ids
            )

            issued_session_ids.add(
                scene["id"]
            )

            issued_global_ids.add(
                scene["globalId"]
            )

            self.call(
                "sceneDelete",
                id=scene["id"]
            )

            self.expect_error(
                "sceneGet",
                "ENTITY_NOT_FOUND",
                id=scene["id"]
            )

        self.assertEqual(
            self.call("sceneGet", id=retained["id"]),
            retained
        )

    def test_deleted_resource_identifiers_are_not_reused(self):
        self.create_project()

        scene = self.create_scene()

        retained = self.create_resource(
            scene["id"],
            name="Retained resource"
        )

        issued_session_ids = set()
        issued_global_ids = set()

        for _ in range(5):
            resource = self.create_resource(
                scene["id"],
                name="Temporary resource"
            )

            self.assertNotIn(
                resource["id"],
                issued_session_ids
            )

            self.assertNotIn(
                resource["globalId"],
                issued_global_ids
            )

            issued_session_ids.add(
                resource["id"]
            )

            issued_global_ids.add(
                resource["globalId"]
            )

            self.call(
                "resourceDelete",
                id=resource["id"]
            )

            self.expect_error(
                "resourceGet",
                "ENTITY_NOT_FOUND",
                id=resource["id"]
            )

        self.assertEqual(
            self.call("resourceGet", id=retained["id"]),
            retained
        )

    def test_deleted_relationship_identifiers_are_not_reused(self):
        fixture = self.create_fixture()

        relationship = fixture["relationship"]

        previous = self.collect_identifiers()

        issued_session_ids = {
            relationship["id"]
        }

        issued_global_ids = {
            relationship["globalId"]
        }

        for _ in range(5):
            self.call(
                "relationshipDelete",
                id=relationship["id"]
            )

            self.expect_error(
                "relationshipGet",
                "ENTITY_NOT_FOUND",
                id=relationship["id"]
            )

            relationship = self.create_relationship(
                fixture["radiation_v1"]["id"],
                fixture["model_v1"]["id"]
            )

            self.assertNotIn(
                relationship["id"],
                issued_session_ids
            )

            self.assertNotIn(
                relationship["globalId"],
                issued_global_ids
            )

            issued_session_ids.add(
                relationship["id"]
            )

            issued_global_ids.add(
                relationship["globalId"]
            )

        current = self.collect_identifiers()

        for entity_type in [
            "scene",
            "resource",
            "version"
        ]:
            self.assertEqual(
                current[entity_type],
                previous[entity_type]
            )

        self.assert_valid_project()

    # Identifier invalidation during session replacement

    def test_reload_preserves_global_ids_and_invalidates_session_ids(self):
        fixture = self.create_fixture()

        self.save_project()

        previous = self.collect_identifiers()

        previous_session_ids = (
            self.flatten_identifiers(previous)
        )

        commands = {
            "scene": "sceneGet",
            "resource": "resourceGet",
            "version": "versionGet",
            "relationship": "relationshipGet"
        }

        for _ in range(3):
            loaded = self.load_project()

            current = self.collect_identifiers()

            current_session_ids = (
                self.flatten_identifiers(current)
            )

            self.assertTrue(
                current_session_ids.isdisjoint(
                    previous_session_ids
                )
            )

            self.assertEqual(
                loaded["aasId"],
                fixture["project"]["aasId"]
            )

            self.assertEqual(
                loaded["globalAssetId"],
                fixture["project"]["globalAssetId"]
            )

            for entity_type in commands:
                self.assertEqual(
                    set(current[entity_type]),
                    set(previous[entity_type])
                )

                for global_id, old_id in previous[entity_type].items():
                    with self.subTest(
                        entity_type=entity_type,
                        global_id=global_id
                    ):
                        self.expect_error(
                            commands[entity_type],
                            "ENTITY_NOT_FOUND",
                            id=old_id
                        )

                        restored = self.call(
                            commands[entity_type],
                            id=current[entity_type][global_id]
                        )

                        self.assertEqual(
                            restored["globalId"],
                            global_id
                        )

            previous_session_ids.update(
                current_session_ids
            )

            previous = current

        self.assert_valid_project()

    def test_create_does_not_reuse_previous_session_ids(self):
        original = self.create_fixture()

        previous = self.collect_identifiers()

        previous_session_ids = (
            self.flatten_identifiers(previous)
        )

        destination = self.root / "replacement.aas.json"

        replacement = self.create_project(
            path=destination,
            discard_changes=True
        )

        self.assertNotEqual(
            replacement["aasId"],
            original["project"]["aasId"]
        )

        self.assertNotEqual(
            replacement["globalAssetId"],
            original["project"]["globalAssetId"]
        )

        scene = self.create_scene()

        first_resource = self.create_resource(
            scene["id"],
            name="First resource"
        )

        second_resource = self.create_resource(
            scene["id"],
            name="Second resource"
        )

        self.write_file(
            "replacement-v1.ifc",
            b"Replacement model 1"
        )

        self.write_file(
            "replacement-v2.ifc",
            b"Replacement model 2"
        )

        first_version = self.create_version(
            first_resource["id"],
            [self.file_input("replacement-v1.ifc")]
        )

        self.activate_version(
            first_version["id"]
        )

        second_version = self.create_version(
            second_resource["id"],
            [self.file_input("replacement-v2.ifc")]
        )

        self.create_relationship(
            second_version["id"],
            first_version["id"]
        )

        current = self.collect_identifiers()

        current_session_ids = (
            self.flatten_identifiers(current)
        )

        self.assertTrue(
            current_session_ids.isdisjoint(
                previous_session_ids
            )
        )

        previous_global_ids = {
            global_id
            for entities in previous.values()
            for global_id in entities
        }

        current_global_ids = {
            global_id
            for entities in current.values()
            for global_id in entities
        }

        self.assertTrue(
            current_global_ids.isdisjoint(
                previous_global_ids
            )
        )

        self.assert_valid_project()

    def test_persistent_identifiers_survive_process_restart(self):
        fixture = self.create_fixture()

        previous = self.collect_identifiers()

        self.save_project()

        self.restart_session()

        loaded = self.load_project()

        current = self.collect_identifiers()

        self.assertEqual(
            loaded["aasId"],
            fixture["project"]["aasId"]
        )

        self.assertEqual(
            loaded["globalAssetId"],
            fixture["project"]["globalAssetId"]
        )

        for entity_type in previous:
            with self.subTest(
                entity_type=entity_type
            ):
                self.assertEqual(
                    set(current[entity_type]),
                    set(previous[entity_type])
                )

        # Session identifiers are only guaranteed to be unique
        # within a single process lifetime.

        self.assert_valid_project()

    # Identifier resolution

    def test_existing_identifiers_reject_incompatible_entity_types(self):
        fixture = self.create_fixture()

        entities = {
            "scene": fixture["first_scene"],
            "resource": fixture["model"],
            "version": fixture["model_v1"],
            "relationship": fixture["relationship"]
        }

        commands = {
            "scene": "sceneGet",
            "resource": "resourceGet",
            "version": "versionGet",
            "relationship": "relationshipGet"
        }

        previous = self.collect_identifiers()

        for expected_type, command in commands.items():
            for actual_type, entity in entities.items():
                if expected_type == actual_type:
                    continue

                with self.subTest(
                    expected_type=expected_type,
                    actual_type=actual_type
                ):
                    self.expect_error(
                        command,
                        "INVALID_ENTITY_TYPE",
                        id=entity["id"]
                    )

        self.assertEqual(
            self.collect_identifiers(),
            previous
        )

    def test_unknown_identifiers_are_rejected(self):
        self.create_fixture()

        commands = [
            "sceneGet",
            "resourceGet",
            "versionGet",
            "relationshipGet"
        ]

        identifiers = [
            "unknown-identifier",
            "urn:uuid:" + str(uuid.uuid4()),
            "scene:999999999",
            "resource:999999999",
            "version:999999999",
            "relationship:999999999"
        ]

        previous = self.collect_identifiers()

        for command in commands:
            for identifier in identifiers:
                with self.subTest(
                    command=command,
                    identifier=identifier
                ):
                    self.expect_error(
                        command,
                        "ENTITY_NOT_FOUND",
                        id=identifier
                    )

        self.assertEqual(
            self.collect_identifiers(),
            previous
        )

    def test_persistent_identifiers_are_not_session_identifiers(self):
        self.create_fixture()

        commands = {
            "scene": "sceneGet",
            "resource": "resourceGet",
            "version": "versionGet",
            "relationship": "relationshipGet"
        }

        for entity_type, entities in self.collect_entities().items():
            for entity in entities:
                with self.subTest(
                    entity_type=entity_type,
                    global_id=entity["globalId"]
                ):
                    self.expect_error(
                        commands[entity_type],
                        "ENTITY_NOT_FOUND",
                        id=entity["globalId"]
                    )

    # Identifier immutability

    def test_persistent_identifiers_cannot_be_supplied_by_client(self):
        fixture = self.create_fixture()

        global_id = "urn:uuid:" + str(uuid.uuid4())

        commands = [
            (
                "create",
                {
                    "path": str(self.root / "other.aas.json"),
                    "name": "Other project",
                    "discardChanges": True,
                    "aasId": global_id
                }
            ),
            (
                "create",
                {
                    "path": str(self.root / "other.aas.json"),
                    "name": "Other project",
                    "discardChanges": True,
                    "globalAssetId": global_id
                }
            ),
            (
                "sceneCreate",
                {
                    "name": "New scene",
                    "globalId": global_id
                }
            ),
            (
                "resourceCreate",
                {
                    "sceneId": fixture["first_scene"]["id"],
                    "name": "New resource",
                    "type": "IFC",
                    "globalId": global_id
                }
            ),
            (
                "versionCreate",
                {
                    "resourceId": fixture["model"]["id"],
                    "files": [
                        self.file_input("model-v1.ifc")
                    ],
                    "globalId": global_id
                }
            ),
            (
                "relationshipCreate",
                {
                    "sourceId": fixture["radiation_v1"]["id"],
                    "targetId": fixture["model_v1"]["id"],
                    "type": "http://www.w3.org/ns/prov#wasDerivedFrom",
                    "globalId": global_id
                }
            )
        ]

        previous_project = self.call("projectGet")
        previous_identifiers = self.collect_identifiers()

        for command, params in commands:
            with self.subTest(command=command):
                self.expect_error(
                    command,
                    "INVALID_PARAMETERS",
                    **params
                )

        self.assert_project_unchanged(
            previous_project
        )

        self.assertEqual(
            self.collect_identifiers(),
            previous_identifiers
        )

    def test_persistent_identifiers_cannot_be_updated(self):
        fixture = self.create_fixture()

        global_id = "urn:uuid:" + str(uuid.uuid4())

        commands = [
            (
                "projectUpdate",
                {
                    "name": "Updated project",
                    "aasId": global_id
                }
            ),
            (
                "projectUpdate",
                {
                    "name": "Updated project",
                    "globalAssetId": global_id
                }
            ),
            (
                "sceneUpdate",
                {
                    "id": fixture["first_scene"]["id"],
                    "name": "Updated scene",
                    "globalId": global_id
                }
            ),
            (
                "resourceUpdate",
                {
                    "id": fixture["model"]["id"],
                    "name": "Updated resource",
                    "globalId": global_id
                }
            ),
            (
                "relationshipUpdate",
                {
                    "id": fixture["relationship"]["id"],
                    "type": "http://www.w3.org/ns/prov#wasDerivedFrom",
                    "globalId": global_id
                }
            )
        ]

        self.save_project()

        previous_project = self.call("projectGet")
        previous_entities = self.collect_entities()

        for command, params in commands:
            with self.subTest(command=command):
                self.expect_error(
                    command,
                    "INVALID_PARAMETERS",
                    **params
                )

        self.assert_project_unchanged(
            previous_project
        )

        self.assertEqual(
            self.collect_entities(),
            previous_entities
        )

        self.assert_valid_project()


if __name__ == "__main__":
    unittest.main()