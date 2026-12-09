import os
import stat
import tempfile
import unittest

from cli_test_utils import CliTestCase


class PersistenceTests(CliTestCase):

    REVISION_OF = "http://www.w3.org/ns/prov#wasRevisionOf"
    DEPENDS_ON = "urn:aas-cli:relation:dependsOn"

    # Project fixture

    def register_version(
        self,
        resource,
        path,
        content,
        description="",
        created_by=None
    ):
        self.write_file(path, content)

        return self.create_version(
            resource["id"],
            [
                self.file_input(
                    path,
                    role="MODEL"
                )
            ],
            description=description,
            created_by=created_by
        )

    def create_fixture(self):
        project = self.create_project(
            name="Ignalina NPP",
            description="Decommissioning project"
        )

        geometry_scene = self.create_scene(
            name="Reactor building"
        )

        simulation_scene = self.create_scene(
            name="Simulation scene"
        )

        empty_scene = self.create_scene(
            name="Empty scene"
        )

        geometry = self.create_resource(
            geometry_scene["id"],
            name="Geometry model",
            resource_type="IFC",
            description="Reactor building geometry"
        )

        radiation = self.create_resource(
            simulation_scene["id"],
            name="Radiation field",
            resource_type="RADIATION_FIELD"
        )

        empty_resource = self.create_resource(
            simulation_scene["id"],
            name="Future mission record",
            resource_type="RECORD"
        )

        geometry_v1 = self.register_version(
            geometry,
            "geometry/model-v1.ifc",
            b"Initial geometry",
            description="Initial revision",
            created_by="Geometry author"
        )

        geometry_v1 = self.activate_version(
            geometry_v1["id"]
        )

        self.write_file(
            "radiation/field.mhd",
            b"Radiation field header"
        )

        self.write_file(
            "radiation/field.raw",
            bytes(range(256))
        )

        radiation_v1 = self.create_version(
            radiation["id"],
            [
                self.file_input(
                    "radiation/field.mhd",
                    content_type="text/plain",
                    role="HEADER"
                ),
                self.file_input(
                    "radiation/field.raw",
                    role="VOLUME"
                )
            ],
            description="Initial simulation",
            created_by="Simulation author"
        )

        dependency = self.create_relationship(
            radiation_v1["id"],
            geometry_v1["id"],
            self.DEPENDS_ON
        )

        radiation_v1 = self.activate_version(
            radiation_v1["id"]
        )

        geometry_v2 = self.register_version(
            geometry,
            "geometry/model-v2.ifc",
            b"Updated geometry",
            description="Second revision"
        )

        revision = self.create_relationship(
            geometry_v2["id"],
            geometry_v1["id"],
            self.REVISION_OF
        )

        geometry_v2 = self.activate_version(
            geometry_v2["id"]
        )

        geometry_v3 = self.register_version(
            geometry,
            "geometry/model-v3.ifc",
            b"Unsealed geometry revision",
            description="Draft revision"
        )

        editable_relationship = self.create_relationship(
            geometry_v3["id"],
            geometry_v2["id"],
            self.REVISION_OF
        )

        return {
            "project": project,
            "geometry_scene": geometry_scene,
            "simulation_scene": simulation_scene,
            "empty_scene": empty_scene,
            "geometry": geometry,
            "radiation": radiation,
            "empty_resource": empty_resource,
            "geometry_v1": geometry_v1,
            "geometry_v2": geometry_v2,
            "geometry_v3": geometry_v3,
            "radiation_v1": radiation_v1,
            "dependency": dependency,
            "revision": revision,
            "editable_relationship": editable_relationship
        }

    # Snapshot helpers

    def snapshot(self):
        resources = self.call(
            "resourceGetAll"
        )

        versions = []

        for resource in resources:
            versions.extend(
                self.call(
                    "versionGetAll",
                    resourceId=resource["id"]
                )
            )

        return {
            "project": self.call("projectGet"),
            "scenes": self.call("sceneGetAll"),
            "resources": resources,
            "versions": versions,
            "relationships": self.call("relationshipGetAll"),
            "outdated": self.call("provenanceGetOutdated"),
            "verification": self.call("resourceVerifyAll")
        }

    def persistent_snapshot(self):
        snapshot = self.snapshot()

        entities = (
            snapshot["scenes"] +
            snapshot["resources"] +
            snapshot["versions"] +
            snapshot["relationships"]
        )

        identifiers = {
            entity["id"]: entity["globalId"]
            for entity in entities
        }

        identifier_fields = {
            "id",
            "sceneId",
            "resourceId",
            "versionId",
            "sourceId",
            "targetId",
            "activeVersionId",
            "dependencyResourceId",
            "requiredVersionId",
            "rootId"
        }

        identifier_array_fields = {
            "sceneIds",
            "resourceIds",
            "versionIds",
            "relationshipIds"
        }

        def normalize(value):
            if isinstance(value, list):
                return [
                    normalize(item)
                    for item in value
                ]

            if not isinstance(value, dict):
                return value

            result = {}

            for field, item in value.items():
                if field in identifier_fields:
                    result[field] = (
                        None
                        if item is None
                        else identifiers[item]
                    )

                elif field in identifier_array_fields:
                    result[field] = [
                        identifiers[identifier]
                        for identifier in item
                    ]

                else:
                    result[field] = normalize(item)

            return result

        result = normalize(snapshot)

        # These fields describe the current session, not the
        # persistent project contents.

        del result["project"]["path"]
        del result["project"]["dirty"]

        return result

    def filesystem_snapshot(self):
        return {
            path.relative_to(self.root).as_posix(): (
                None
                if path.is_dir()
                else path.read_bytes()
            )
            for path in self.root.rglob("*")
        }

    def assert_rejected_save(
        self,
        path,
        code,
        overwrite=False
    ):
        previous_model = self.snapshot()
        previous_files = self.filesystem_snapshot()

        error = self.expect_error(
            "save",
            code,
            path=str(path),
            overwrite=overwrite
        )

        self.assertEqual(
            self.snapshot(),
            previous_model
        )

        self.assertEqual(
            self.filesystem_snapshot(),
            previous_files
        )

        self.assert_valid_project()

        return error

    def assert_no_temporary_manifests(self):
        self.assertEqual(
            list(self.root.glob(".aas-cli-*.tmp")),
            []
        )

    # Initial persistence

    def test_create_does_not_write_manifest_until_save(self):
        self.create_fixture()

        self.assertFalse(
            self.manifest.exists()
        )

        previous = self.filesystem_snapshot()

        saved = self.save_project()

        self.assertTrue(
            self.manifest.is_file()
        )

        self.assertFalse(
            saved["dirty"]
        )

        expected_files = {
            **previous,
            self.manifest.name: self.manifest.read_bytes()
        }

        self.assertEqual(
            self.filesystem_snapshot(),
            expected_files
        )

        self.assert_no_temporary_manifests()

    def test_save_produces_valid_utf8_json_document(self):
        self.create_project(
            name="Projet de démantèlement — 東京",
            description="Évaluation radiologique\nRésultats"
        )

        self.create_scene(
            name="Bâtiment réacteur — Δοκιμή"
        )

        saved = self.save_project()

        raw_document = self.manifest.read_bytes()

        self.assertTrue(raw_document)

        raw_document.decode("utf-8")

        self.assertFalse(
            raw_document.startswith(b"\xef\xbb\xbf")
        )

        document = self.read_manifest()

        self.assertIsInstance(
            document,
            dict
        )

        self.assertEqual(
            len(document["assetAdministrationShells"]),
            1
        )

        self.assertEqual(
            document["assetAdministrationShells"][0]["id"],
            saved["aasId"]
        )

        self.restart_session()

        restored = self.load_project()

        self.assertEqual(
            restored["name"],
            saved["name"]
        )

        self.assertEqual(
            restored["description"],
            saved["description"]
        )

        self.assertFalse(
            restored["dirty"]
        )

        self.assert_valid_project()

    # Complete project round trip

    def test_complete_project_survives_save_and_process_restart(self):
        self.create_fixture()

        previous = self.persistent_snapshot()

        self.assertEqual(
            len(previous["scenes"]),
            3
        )

        self.assertEqual(
            len(previous["resources"]),
            3
        )

        self.assertEqual(
            len(previous["versions"]),
            4
        )

        self.assertEqual(
            len(previous["relationships"]),
            3
        )

        self.assertEqual(
            len(previous["outdated"]),
            1
        )

        self.assertTrue(
            previous["verification"]["valid"]
        )

        self.save_project()

        original_document = self.read_manifest()
        original_files = self.filesystem_snapshot()

        self.restart_session()

        restored = self.load_project()

        self.assertFalse(
            restored["dirty"]
        )

        self.assertEqual(
            self.persistent_snapshot(),
            previous
        )

        self.assertEqual(
            self.filesystem_snapshot(),
            original_files
        )

        self.assert_valid_project()

        self.save_project()

        self.assertEqual(
            self.read_manifest(),
            original_document
        )

        self.assert_no_temporary_manifests()

    def test_loaded_project_remains_editable_and_persistable(self):
        fixture = self.create_fixture()

        self.save_project()

        self.restart_session()

        self.load_project()

        scenes = {
            scene["globalId"]: scene
            for scene in self.call("sceneGetAll")
        }

        resources = {
            resource["globalId"]: resource
            for resource in self.call("resourceGetAll")
        }

        geometry = resources[
            fixture["geometry"]["globalId"]
        ]

        geometry_scene = scenes[
            fixture["geometry_scene"]["globalId"]
        ]

        self.call(
            "projectUpdate",
            name="Updated project"
        )

        self.call(
            "sceneUpdate",
            id=geometry_scene["id"],
            description="Updated scene description"
        )

        self.call(
            "resourceUpdate",
            id=geometry["id"],
            name="Updated geometry"
        )

        version = self.register_version(
            geometry,
            "geometry/model-v4.ifc",
            b"Fourth geometry revision"
        )

        self.assertEqual(
            version["number"],
            4
        )

        self.activate_version(
            version["id"]
        )

        self.create_scene(
            name="Additional scene"
        )

        expected = self.persistent_snapshot()

        self.save_project()

        self.restart_session()

        self.load_project()

        self.assertEqual(
            self.persistent_snapshot(),
            expected
        )

        self.assert_valid_project()

    # Saving to the current destination

    def test_existing_current_manifest_can_be_saved_without_overwrite(self):
        self.create_project(
            name="Initial project"
        )

        self.save_project()

        original_document = self.read_manifest()

        self.call(
            "projectUpdate",
            name="Updated project"
        )

        saved = self.save_project(
            overwrite=False
        )

        self.assertFalse(
            saved["dirty"]
        )

        self.assertNotEqual(
            self.read_manifest(),
            original_document
        )

        self.restart_session()

        restored = self.load_project()

        self.assertEqual(
            restored["name"],
            "Updated project"
        )

        self.assert_no_temporary_manifests()

    def test_repeated_save_preserves_native_document_and_metadata(self):
        self.create_fixture()

        saved = self.save_project()

        previous_document = self.read_manifest()
        previous_model = self.snapshot()

        for _ in range(3):
            current = self.save_project()

            self.assertEqual(
                current,
                saved
            )

            self.assertEqual(
                self.snapshot(),
                previous_model
            )

            self.assertEqual(
                self.read_manifest(),
                previous_document
            )

            self.assert_no_temporary_manifests()

    def test_deleted_current_manifest_can_be_recreated(self):
        self.create_fixture()

        self.save_project()

        previous_document = self.read_manifest()

        self.manifest.unlink()

        self.assertFalse(
            self.manifest.exists()
        )

        saved = self.save_project()

        self.assertFalse(
            saved["dirty"]
        )

        self.assertEqual(
            self.read_manifest(),
            previous_document
        )

        self.assert_no_temporary_manifests()

    # Saving under another name

    def test_save_as_preserves_original_manifest_and_external_files(self):
        self.create_fixture()

        self.save_project()

        original_document = self.read_manifest()
        original_files = self.filesystem_snapshot()
        previous = self.persistent_snapshot()

        destination = self.root / "project-copy.aas.json"

        copied = self.save_project(
            path=destination
        )

        self.assertEqual(
            copied["path"],
            destination.as_posix()
        )

        self.assertFalse(
            copied["dirty"]
        )

        self.assertEqual(
            self.persistent_snapshot(),
            previous
        )

        self.assertEqual(
            self.read_manifest(path=destination),
            original_document
        )

        expected_files = {
            **original_files,
            destination.name: destination.read_bytes()
        }

        self.assertEqual(
            self.filesystem_snapshot(),
            expected_files
        )

        self.assert_no_temporary_manifests()

    def test_save_as_updates_current_manifest_destination(self):
        self.create_project(
            name="Original project"
        )

        self.save_project()

        original_bytes = self.manifest.read_bytes()

        destination = self.root / "renamed.aas.json"

        self.save_project(
            path=destination
        )

        self.call(
            "projectUpdate",
            name="Renamed project"
        )

        updated = self.save_project(
            path=destination,
            overwrite=False
        )

        self.assertEqual(
            updated["path"],
            destination.as_posix()
        )

        self.assertFalse(
            updated["dirty"]
        )

        self.assertEqual(
            self.manifest.read_bytes(),
            original_bytes
        )

        self.restart_session()

        original = self.load_project(
            path=self.manifest
        )

        self.assertEqual(
            original["name"],
            "Original project"
        )

        renamed = self.load_project(
            path=destination
        )

        self.assertEqual(
            renamed["name"],
            "Renamed project"
        )

        self.assertEqual(
            renamed["aasId"],
            original["aasId"]
        )

    def test_first_save_can_use_another_name_in_same_directory(self):
        self.create_fixture()

        destination = self.root / "alternative.aas.json"

        previous = self.persistent_snapshot()

        saved = self.save_project(
            path=destination
        )

        self.assertFalse(
            self.manifest.exists()
        )

        self.assertTrue(
            destination.is_file()
        )

        self.assertEqual(
            saved["path"],
            destination.as_posix()
        )

        self.restart_session()

        self.load_project(
            path=destination
        )

        self.assertEqual(
            self.persistent_snapshot(),
            previous
        )

    # Overwrite protection

    def test_save_to_existing_alternative_destination_requires_overwrite(self):
        self.create_fixture()

        self.save_project()

        destination = self.write_file(
            "existing.aas.json",
            b"Existing destination content"
        )

        original_bytes = self.manifest.read_bytes()

        self.call(
            "projectUpdate",
            name="Updated project"
        )

        self.assert_rejected_save(
            destination,
            "FILE_ALREADY_EXISTS"
        )

        expected = self.persistent_snapshot()

        saved = self.save_project(
            path=destination,
            overwrite=True
        )

        self.assertFalse(
            saved["dirty"]
        )

        self.assertEqual(
            self.manifest.read_bytes(),
            original_bytes
        )

        self.assertEqual(
            saved["path"],
            destination.as_posix()
        )

        self.restart_session()

        self.load_project(
            path=destination
        )

        self.assertEqual(
            self.persistent_snapshot(),
            expected
        )

        self.assert_no_temporary_manifests()

    def test_first_save_does_not_overwrite_file_created_after_project_creation(self):
        self.create_project()

        self.assertFalse(
            self.manifest.exists()
        )

        self.manifest.write_bytes(
            b"Externally created manifest"
        )

        self.assert_rejected_save(
            self.manifest,
            "FILE_ALREADY_EXISTS"
        )

        self.assertEqual(
            self.manifest.read_bytes(),
            b"Externally created manifest"
        )

        saved = self.save_project(
            overwrite=True
        )

        self.assertFalse(
            saved["dirty"]
        )

        self.assertEqual(
            self.read_manifest()["assetAdministrationShells"][0]["id"],
            saved["aasId"]
        )

        self.assert_no_temporary_manifests()

    def test_previous_destination_requires_overwrite_after_save_as(self):
        self.create_project(
            name="Original project"
        )

        self.save_project()

        destination = self.root / "alternative.aas.json"

        self.save_project(
            path=destination
        )

        self.call(
            "projectUpdate",
            name="Updated project"
        )

        self.assert_rejected_save(
            self.manifest,
            "FILE_ALREADY_EXISTS"
        )

        saved = self.save_project(
            path=self.manifest,
            overwrite=True
        )

        self.assertEqual(
            saved["path"],
            self.manifest.as_posix()
        )

        self.assertFalse(
            saved["dirty"]
        )

        self.assert_no_temporary_manifests()

    # Destination constraints

    def test_save_cannot_change_project_reference_directory(self):
        self.create_fixture()

        self.save_project()

        self.call(
            "projectUpdate",
            name="Unsaved modification"
        )

        destination_directory = self.root / "other-project"

        destination_directory.mkdir()

        destination = (
            destination_directory / "project.aas.json"
        )

        for overwrite in [False, True]:
            with self.subTest(overwrite=overwrite):
                self.assert_rejected_save(
                    destination,
                    "SAVE_DIRECTORY_MISMATCH",
                    overwrite=overwrite
                )

        self.assertFalse(
            destination.exists()
        )

        self.assertTrue(
            self.call("projectGet")["dirty"]
        )

    def test_save_requires_existing_parent_directory(self):
        self.create_project()

        destination = (
            self.root /
            "missing-directory" /
            "project.aas.json"
        )

        self.assert_rejected_save(
            destination,
            "DIRECTORY_NOT_FOUND"
        )

        self.assertFalse(
            destination.parent.exists()
        )

    def test_unsupported_manifest_formats_are_rejected(self):
        self.create_project()

        self.save_project()

        extensions = [
            ".aasx",
            ".AASX",
            ".xml",
            ".XML"
        ]

        for extension in extensions:
            with self.subTest(extension=extension):
                self.assert_rejected_save(
                    self.root / f"project{extension}",
                    "UNSUPPORTED_FORMAT",
                    overwrite=True
                )

    def test_save_rejects_directory_destination(self):
        self.create_project()

        self.save_project()

        destination = self.root / "directory.aas.json"

        destination.mkdir()

        self.assert_rejected_save(
            destination,
            "INVALID_FILE_PATH",
            overwrite=True
        )

        self.assertTrue(
            destination.is_dir()
        )

    def test_save_rejects_symbolic_link_destination(self):
        self.create_project()

        self.save_project()

        target = self.write_file(
            "protected.json",
            b"Protected destination content"
        )

        destination = self.root / "linked.aas.json"

        try:
            destination.symlink_to(target)
        except (OSError, NotImplementedError) as error:
            self.skipTest(
                f"Symbolic links unavailable: {error}"
            )

        self.call(
            "projectUpdate",
            name="Updated project"
        )

        self.assert_rejected_save(
            destination,
            "INVALID_FILE_PATH",
            overwrite=True
        )

        self.assertTrue(
            destination.is_symlink()
        )

        self.assertEqual(
            target.read_bytes(),
            b"Protected destination content"
        )

    # External resource protection

    def test_save_cannot_overwrite_registered_resource_files(self):
        fixture = self.create_fixture()

        self.save_project()

        self.call(
            "projectUpdate",
            name="Updated project"
        )

        # Protect active, inactive and unsealed versions alike.

        versions = [
            fixture["geometry_v1"],
            fixture["geometry_v2"],
            fixture["geometry_v3"]
        ]

        for version in versions:
            with self.subTest(number=version["number"]):
                # Use a root-level registered file so that the
                # directory constraint does not mask the conflict.

                resource = fixture["geometry"]

                path = f"protected-v{version['number']}.ifc"

                self.register_version(
                    resource,
                    path,
                    b"Protected external content"
                )

                self.assert_rejected_save(
                    self.root / path,
                    "INVALID_FILE_PATH",
                    overwrite=True
                )

        self.assertTrue(
            self.call("resourceVerifyAll")["valid"]
        )

    def test_save_cannot_use_missing_registered_resource_path(self):
        self.create_project()

        scene = self.create_scene()

        resource = self.create_resource(
            scene["id"]
        )

        self.register_version(
            resource,
            "registered.json",
            b"Registered external content"
        )

        self.save_project()

        path = self.root / "registered.json"

        path.unlink()

        self.assert_rejected_save(
            path,
            "INVALID_FILE_PATH",
            overwrite=True
        )

        self.assertFalse(
            path.exists()
        )

    def test_save_cannot_overwrite_physical_alias_of_resource_file(self):
        self.create_project()

        scene = self.create_scene()

        resource = self.create_resource(
            scene["id"]
        )

        self.register_version(
            resource,
            "model.ifc",
            b"Protected IFC model"
        )

        self.save_project()

        target = self.root / "model.ifc"
        destination = self.root / "alias.aas.json"

        try:
            os.link(
                target,
                destination
            )
        except (OSError, NotImplementedError) as error:
            self.skipTest(
                f"Hard links unavailable: {error}"
            )

        self.assert_rejected_save(
            destination,
            "INVALID_FILE_PATH",
            overwrite=True
        )

        self.assertTrue(
            os.path.samefile(
                target,
                destination
            )
        )

        self.assertEqual(
            target.read_bytes(),
            b"Protected IFC model"
        )

    # Filesystem write failures

    def test_write_failure_preserves_original_manifest_and_dirty_state(self):
        if os.name == "nt":
            self.skipTest(
                "POSIX directory permission test"
            )

        self.create_fixture()

        self.save_project()

        self.call(
            "projectUpdate",
            name="Unsaved project modification"
        )

        previous_model = self.snapshot()
        previous_files = self.filesystem_snapshot()

        original_mode = stat.S_IMODE(
            self.root.stat().st_mode
        )

        try:
            # Remove directory write permissions while keeping
            # existing files accessible.

            self.root.chmod(
                original_mode & ~0o222
            )

            try:
                with tempfile.NamedTemporaryFile(
                    dir=self.root
                ):
                    pass
            except PermissionError:
                pass
            else:
                self.skipTest(
                    "Current user can write to permission-restricted directories"
                )

            self.expect_error(
                "save",
                "AAS_WRITE_ERROR",
                path=str(self.manifest)
            )

            self.assertEqual(
                self.snapshot(),
                previous_model
            )

            self.assertEqual(
                self.filesystem_snapshot(),
                previous_files
            )

            self.assertTrue(
                self.call("projectGet")["dirty"]
            )

            self.assert_no_temporary_manifests()

        finally:
            self.root.chmod(original_mode)

        # The same session must remain usable after the failure.

        saved = self.save_project()

        self.assertFalse(
            saved["dirty"]
        )

        self.assertEqual(
            saved["name"],
            "Unsaved project modification"
        )

        self.assert_no_temporary_manifests()

        self.assert_valid_project()

    # Independent saved snapshots

    def test_saved_manifests_preserve_independent_model_snapshots(self):
        self.create_project(
            name="Initial project"
        )

        scene = self.create_scene(
            name="Initial scene"
        )

        resource = self.create_resource(
            scene["id"]
        )

        first = self.register_version(
            resource,
            "model-v1.ifc",
            b"Initial model"
        )

        self.activate_version(
            first["id"]
        )

        self.save_project()

        first_snapshot = self.persistent_snapshot()

        first_manifest_bytes = self.manifest.read_bytes()

        second = self.register_version(
            resource,
            "model-v2.ifc",
            b"Updated model"
        )

        self.create_relationship(
            second["id"],
            first["id"],
            self.REVISION_OF
        )

        self.activate_version(
            second["id"]
        )

        self.call(
            "projectUpdate",
            name="Updated project"
        )

        second_snapshot = self.persistent_snapshot()

        destination = self.root / "project-v2.aas.json"

        self.save_project(
            path=destination
        )

        self.assertEqual(
            self.manifest.read_bytes(),
            first_manifest_bytes
        )

        self.restart_session()

        self.load_project(
            path=self.manifest
        )

        self.assertEqual(
            self.persistent_snapshot(),
            first_snapshot
        )

        self.load_project(
            path=destination
        )

        self.assertEqual(
            self.persistent_snapshot(),
            second_snapshot
        )

        self.assertEqual(
            (self.root / "model-v1.ifc").read_bytes(),
            b"Initial model"
        )

        self.assertEqual(
            (self.root / "model-v2.ifc").read_bytes(),
            b"Updated model"
        )

        self.assert_valid_project()

    # Project relocation

    def test_project_can_be_loaded_after_directory_relocation(self):
        self.create_fixture()

        expected = self.persistent_snapshot()

        self.save_project()

        original_document = self.read_manifest()

        self.cli.close()

        destination = (
            self.root / "relocated-project"
        )

        destination.mkdir()

        # Relocation is performed by the client, not by the CLI.

        for path in list(self.root.iterdir()):
            if path == destination:
                continue

            path.rename(
                destination / path.name
            )

        relocated_manifest = (
            destination / self.manifest.name
        )

        self.restart_session()

        loaded = self.load_project(
            path=relocated_manifest
        )

        self.assertEqual(
            loaded["path"],
            relocated_manifest.as_posix()
        )

        self.assertFalse(
            loaded["dirty"]
        )

        self.assertEqual(
            self.persistent_snapshot(),
            expected
        )

        self.assertEqual(
            self.read_manifest(path=relocated_manifest),
            original_document
        )

        self.assertTrue(
            self.call("resourceVerifyAll")["valid"]
        )

        self.assert_valid_project()

        self.save_project(
            path=relocated_manifest
        )

        self.assertFalse(
            self.manifest.exists()
        )

        self.assertEqual(
            list(destination.glob(".aas-cli-*.tmp")),
            []
        )


if __name__ == "__main__":
    unittest.main()