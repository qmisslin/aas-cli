import unittest

from cli_test_utils import CliTestCase


class SessionTests(CliTestCase):

    # Session requirements

    def test_commands_require_loaded_project(self):
        file_input = self.file_input(
            "model.ifc"
        )

        commands = {
            "save": {
                "path": str(self.manifest)
            },
            "validate": {},
            "projectGet": {},
            "projectUpdate": {
                "name": "Updated project"
            },
            "sceneGetAll": {},
            "sceneGet": {
                "id": "scene:1"
            },
            "sceneCreate": {
                "name": "Scene"
            },
            "sceneUpdate": {
                "id": "scene:1",
                "name": "Updated scene"
            },
            "sceneDelete": {
                "id": "scene:1"
            },
            "resourceGetAll": {},
            "resourceGet": {
                "id": "resource:1"
            },
            "resourceCreate": {
                "sceneId": "scene:1",
                "name": "Model",
                "type": "IFC"
            },
            "resourceUpdate": {
                "id": "resource:1",
                "name": "Updated model"
            },
            "resourceDelete": {
                "id": "resource:1"
            },
            "resourceVerify": {
                "id": "resource:1"
            },
            "resourceVerifyAll": {},
            "versionGetAll": {
                "resourceId": "resource:1"
            },
            "versionGet": {
                "id": "version:1"
            },
            "versionCreate": {
                "resourceId": "resource:1",
                "files": [file_input]
            },
            "versionActivate": {
                "id": "version:1"
            },
            "relationshipGetAll": {},
            "relationshipGet": {
                "id": "relationship:1"
            },
            "relationshipCreate": {
                "sourceId": "version:1",
                "targetId": "version:2",
                "type": "urn:aas-cli:relation:dependsOn"
            },
            "relationshipUpdate": {
                "id": "relationship:1",
                "targetId": "version:2"
            },
            "relationshipDelete": {
                "id": "relationship:1"
            },
            "provenanceGetAncestors": {
                "id": "version:1"
            },
            "provenanceGetDescendants": {
                "id": "version:1"
            },
            "provenanceGetOutdated": {}
        }

        self.assertEqual(
            len(commands),
            28
        )

        for command, params in commands.items():
            with self.subTest(command=command):
                self.expect_error(
                    command,
                    "NO_MODEL_LOADED",
                    **params
                )

        self.assertTrue(
            self.cli.is_running()
        )

        self.assertFalse(
            self.manifest.exists()
        )

        project = self.create_project()

        self.assertTrue(
            project["dirty"]
        )

    # Initial session state

    def test_create_initializes_unsaved_session(self):
        project = self.create_project(
            name="Ignalina NPP",
            description="Decommissioning project"
        )

        self.assertTrue(
            project["dirty"]
        )

        self.assertEqual(
            project["sceneIds"],
            []
        )

        self.assertFalse(
            self.manifest.exists()
        )

        self.assertEqual(
            self.call("projectGet"),
            project
        )

        self.assert_valid_project()

    def test_load_initializes_clean_session(self):
        original = self.create_project()

        self.create_scene(
            name="Building A"
        )

        saved = self.save_project()

        self.assertFalse(
            saved["dirty"]
        )

        self.restart_session()

        loaded = self.load_project()

        self.assertFalse(
            loaded["dirty"]
        )

        self.assertEqual(
            loaded["aasId"],
            original["aasId"]
        )

        self.assertEqual(
            len(loaded["sceneIds"]),
            1
        )

        self.assertEqual(
            self.call("projectGet"),
            loaded
        )

        self.assert_valid_project()

    # Dirty state transitions

    def test_dirty_state_transitions(self):
        created = self.create_project()

        self.assertTrue(
            created["dirty"]
        )

        saved = self.save_project()

        self.assertFalse(
            saved["dirty"]
        )

        updated = self.call(
            "projectUpdate",
            name="Updated project"
        )

        self.assertTrue(
            updated["dirty"]
        )

        saved_again = self.save_project()

        self.assertFalse(
            saved_again["dirty"]
        )

        self.create_scene()

        self.assertTrue(
            self.call("projectGet")["dirty"]
        )

        loaded = self.load_project(
            discard_changes=True
        )

        self.assertFalse(
            loaded["dirty"]
        )

        self.assertEqual(
            loaded["sceneIds"],
            []
        )

        self.assertEqual(
            loaded["name"],
            "Updated project"
        )

    def test_read_only_commands_preserve_dirty_state(self):
        self.create_project()

        scene = self.create_scene()

        resource = self.create_resource(
            scene["id"]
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

        self.activate_version(
            version["id"]
        )

        commands = [
            ("projectGet", {}),
            ("validate", {}),
            ("sceneGetAll", {}),
            (
                "sceneGet",
                {"id": scene["id"]}
            ),
            ("resourceGetAll", {}),
            (
                "resourceGet",
                {"id": resource["id"]}
            ),
            (
                "resourceVerify",
                {"id": resource["id"]}
            ),
            ("resourceVerifyAll", {}),
            (
                "versionGetAll",
                {"resourceId": resource["id"]}
            ),
            (
                "versionGet",
                {"id": version["id"]}
            ),
            ("relationshipGetAll", {}),
            (
                "provenanceGetAncestors",
                {"id": version["id"]}
            ),
            (
                "provenanceGetDescendants",
                {"id": version["id"]}
            ),
            ("provenanceGetOutdated", {}),
            ("help", {}),
            ("getCapabilities", {})
        ]

        for dirty in [True, False]:
            with self.subTest(dirty=dirty):
                if not dirty:
                    self.save_project()

                previous = self.call(
                    "projectGet"
                )

                self.assertIs(
                    previous["dirty"],
                    dirty
                )

                for command, params in commands:
                    with self.subTest(command=command):
                        self.call(
                            command,
                            **params
                        )

                        self.assert_project_unchanged(
                            previous
                        )

    def test_idempotent_updates_preserve_clean_session(self):
        self.create_project(
            name="Project",
            description="Description"
        )

        scene = self.create_scene(
            name="Scene",
            description="Scene description"
        )

        resource = self.create_resource(
            scene["id"],
            name="Resource",
            description="Resource description"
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

        self.activate_version(
            version["id"]
        )

        previous = self.save_project()

        commands = [
            (
                "projectUpdate",
                {
                    "name": "Project",
                    "description": "Description"
                }
            ),
            (
                "sceneUpdate",
                {
                    "id": scene["id"],
                    "name": "Scene",
                    "description": "Scene description"
                }
            ),
            (
                "resourceUpdate",
                {
                    "id": resource["id"],
                    "name": "Resource",
                    "description": "Resource description"
                }
            ),
            (
                "versionActivate",
                {
                    "id": version["id"]
                }
            )
        ]

        for command, params in commands:
            with self.subTest(command=command):
                self.call(
                    command,
                    **params
                )

                self.assert_project_unchanged(
                    previous
                )

        self.assertFalse(
            self.call("projectGet")["dirty"]
        )

    # Unsaved change protection

    def test_unsaved_changes_prevent_session_replacement(self):
        self.create_project()

        self.save_project()

        self.create_scene(
            name="Unsaved scene"
        )

        previous = self.call(
            "projectGet"
        )

        destination = (
            self.root / "other.aas.json"
        )

        commands = [
            (
                "create",
                {
                    "path": str(destination),
                    "name": "Other project"
                }
            ),
            (
                "load",
                {
                    "path": str(self.manifest)
                }
            ),
            (
                "exit",
                {}
            )
        ]

        for command, params in commands:
            with self.subTest(command=command):
                self.expect_error(
                    command,
                    "UNSAVED_CHANGES",
                    **params
                )

                self.assert_project_unchanged(
                    previous
                )

                self.assertTrue(
                    self.cli.is_running()
                )

        self.assertFalse(
            destination.exists()
        )

        self.assertEqual(
            len(self.call("sceneGetAll")),
            1
        )

    def test_explicit_false_does_not_discard_changes(self):
        self.create_project()

        self.save_project()

        self.call(
            "projectUpdate",
            name="Unsaved project name"
        )

        previous = self.call(
            "projectGet"
        )

        destination = (
            self.root / "other.aas.json"
        )

        commands = [
            (
                "create",
                {
                    "path": str(destination),
                    "name": "Other project",
                    "discardChanges": False
                }
            ),
            (
                "load",
                {
                    "path": str(self.manifest),
                    "discardChanges": False
                }
            ),
            (
                "exit",
                {
                    "discardChanges": False
                }
            )
        ]

        for command, params in commands:
            with self.subTest(command=command):
                self.expect_error(
                    command,
                    "UNSAVED_CHANGES",
                    **params
                )

                self.assert_project_unchanged(
                    previous
                )

    # Successful session replacement

    def test_create_can_replace_clean_session(self):
        original = self.create_project(
            name="Original project"
        )

        self.create_scene()

        self.save_project()

        original_bytes = (
            self.manifest.read_bytes()
        )

        destination = (
            self.root / "replacement.aas.json"
        )

        replacement = self.create_project(
            name="Replacement project",
            path=destination
        )

        self.assertNotEqual(
            replacement["aasId"],
            original["aasId"]
        )

        self.assertEqual(
            replacement["name"],
            "Replacement project"
        )

        self.assertEqual(
            replacement["sceneIds"],
            []
        )

        self.assertTrue(
            replacement["dirty"]
        )

        self.assertFalse(
            destination.exists()
        )

        self.assertEqual(
            self.manifest.read_bytes(),
            original_bytes
        )

    def test_create_can_discard_unsaved_session(self):
        original = self.create_project(
            name="Original project"
        )

        self.create_scene(
            name="Unsaved scene"
        )

        destination = (
            self.root / "replacement.aas.json"
        )

        replacement = self.create_project(
            name="Replacement project",
            path=destination,
            discard_changes=True
        )

        self.assertNotEqual(
            replacement["aasId"],
            original["aasId"]
        )

        self.assertEqual(
            self.call("sceneGetAll"),
            []
        )

        self.assertTrue(
            replacement["dirty"]
        )

        self.assertFalse(
            self.manifest.exists()
        )

        self.assertFalse(
            destination.exists()
        )

        self.assert_valid_project()

    def test_load_can_discard_unsaved_changes(self):
        self.create_project(
            name="Saved project"
        )

        self.create_scene(
            name="Saved scene"
        )

        saved = self.save_project()

        original_bytes = (
            self.manifest.read_bytes()
        )

        self.call(
            "projectUpdate",
            name="Unsaved name"
        )

        self.create_scene(
            name="Unsaved scene"
        )

        loaded = self.load_project(
            discard_changes=True
        )

        self.assertFalse(
            loaded["dirty"]
        )

        self.assertEqual(
            loaded["aasId"],
            saved["aasId"]
        )

        self.assertEqual(
            loaded["name"],
            "Saved project"
        )

        scenes = self.call(
            "sceneGetAll"
        )

        self.assertEqual(
            len(scenes),
            1
        )

        self.assertEqual(
            scenes[0]["name"],
            "Saved scene"
        )

        self.assertEqual(
            self.manifest.read_bytes(),
            original_bytes
        )

    # Failed session replacement

    def test_failed_load_preserves_existing_session(self):
        missing = (
            self.root / "missing.aas.json"
        )

        corrupted = self.write_file(
            "corrupted.aas.json",
            b"{invalid json"
        )

        for dirty in [False, True]:
            with self.subTest(dirty=dirty):
                if not self.cli.is_running():
                    self.restart_session()

                self.create_project(
                    path=self.root / f"project-{dirty}.aas.json",
                    discard_changes=True
                )

                scene = self.create_scene()

                if not dirty:
                    self.save_project(
                        path=self.root / f"project-{dirty}.aas.json"
                    )

                previous = self.call(
                    "projectGet"
                )

                self.assertIs(
                    previous["dirty"],
                    dirty
                )

                cases = [
                    (
                        missing,
                        "FILE_NOT_FOUND"
                    ),
                    (
                        corrupted,
                        "AAS_PARSE_ERROR"
                    )
                ]

                for path, code in cases:
                    with self.subTest(path=path):
                        self.expect_error(
                            "load",
                            code,
                            path=str(path),
                            discardChanges=True
                        )

                        self.assert_project_unchanged(
                            previous
                        )

                        self.assertEqual(
                            self.call(
                                "sceneGet",
                                id=scene["id"]
                            ),
                            scene
                        )

                        self.assert_valid_project()

    def test_failed_create_preserves_existing_session(self):
        self.create_project()

        scene = self.create_scene()

        previous = self.call(
            "projectGet"
        )

        occupied = self.write_file(
            "occupied.aas.json",
            b"Existing file"
        )

        cases = [
            (
                occupied,
                "FILE_ALREADY_EXISTS"
            ),
            (
                self.root / "missing-directory" / "project.aas.json",
                "DIRECTORY_NOT_FOUND"
            )
        ]

        for path, code in cases:
            with self.subTest(path=path):
                self.expect_error(
                    "create",
                    code,
                    path=str(path),
                    name="Replacement project",
                    discardChanges=True
                )

                self.assert_project_unchanged(
                    previous
                )

                self.assertEqual(
                    self.call(
                        "sceneGet",
                        id=scene["id"]
                    ),
                    scene
                )

        self.assertEqual(
            occupied.read_bytes(),
            b"Existing file"
        )

        self.assert_valid_project()

    def test_failed_initial_load_leaves_session_unloaded(self):
        self.expect_error(
            "load",
            "FILE_NOT_FOUND",
            path=str(self.manifest)
        )

        self.expect_error(
            "projectGet",
            "NO_MODEL_LOADED"
        )

        self.assertTrue(
            self.cli.is_running()
        )

        project = self.create_project()

        self.assertTrue(
            project["dirty"]
        )

    # Explicit process termination

    def test_exit_accepts_clean_session(self):
        self.create_project()

        self.create_scene()

        self.save_project()

        original_bytes = (
            self.manifest.read_bytes()
        )

        self.assertEqual(
            self.call("exit"),
            {}
        )

        self.assertEqual(
            self.cli.wait(),
            0
        )

        self.assertEqual(
            self.manifest.read_bytes(),
            original_bytes
        )

    def test_exit_can_discard_unsaved_new_project(self):
        self.create_project()

        self.create_scene()

        self.assert_clean_exit(
            discard_changes=True
        )

        self.assertFalse(
            self.manifest.exists()
        )

    def test_exit_can_discard_unsaved_existing_project(self):
        self.create_project()

        self.create_scene(
            name="Saved scene"
        )

        self.save_project()

        original_bytes = (
            self.manifest.read_bytes()
        )

        self.create_scene(
            name="Unsaved scene"
        )

        self.assert_clean_exit(
            discard_changes=True
        )

        self.assertEqual(
            self.manifest.read_bytes(),
            original_bytes
        )

    # EOF termination

    def test_eof_does_not_save_new_project(self):
        self.create_project()

        self.create_scene()

        self.assertTrue(
            self.call("projectGet")["dirty"]
        )

        self.cli.close_stdin()

        self.assertEqual(
            self.cli.wait(),
            0
        )

        self.assertFalse(
            self.manifest.exists()
        )

    def test_eof_does_not_save_existing_project(self):
        self.create_project(
            name="Saved project"
        )

        self.save_project()

        original_bytes = (
            self.manifest.read_bytes()
        )

        self.call(
            "projectUpdate",
            name="Unsaved project"
        )

        self.create_scene(
            name="Unsaved scene"
        )

        self.cli.close_stdin()

        self.assertEqual(
            self.cli.wait(),
            0
        )

        self.assertEqual(
            self.manifest.read_bytes(),
            original_bytes
        )

        self.restart_session()

        loaded = self.load_project()

        self.assertEqual(
            loaded["name"],
            "Saved project"
        )

        self.assertEqual(
            loaded["sceneIds"],
            []
        )

        self.assertFalse(
            loaded["dirty"]
        )

    # Process isolation

    def test_independent_processes_have_independent_sessions(self):
        first = self.create_project(
            name="First project"
        )

        second_session = self.new_session()

        response = second_session.request(
            "projectGet"
        )

        self.assertFalse(
            response["ok"]
        )

        self.assertEqual(
            response["error"]["code"],
            "NO_MODEL_LOADED"
        )

        destination = (
            self.root / "second.aas.json"
        )

        response = second_session.request(
            "create",
            {
                "path": str(destination),
                "name": "Second project"
            }
        )

        self.assertTrue(
            response["ok"],
            response
        )

        second = response["result"]

        self.assertNotEqual(
            first["aasId"],
            second["aasId"]
        )

        self.assertEqual(
            second["name"],
            "Second project"
        )

        self.assert_project_unchanged(
            first
        )


if __name__ == "__main__":
    unittest.main()