import json
import struct
import unittest

from cli_test_utils import CliTestCase


class IntegrationTests(CliTestCase):

    DEPENDS_ON = "urn:aas-cli:relation:dependsOn"
    DERIVED_FROM = "http://www.w3.org/ns/prov#wasDerivedFrom"
    REVISION_OF = "http://www.w3.org/ns/prov#wasRevisionOf"

    RESOURCE_TYPES = {
        "geometry": "IFC",
        "simulation_geometry": "GDML",
        "radiation": "RADIATION_FIELD",
        "trajectory": "TRAJECTORY",
        "dose": "DOSE_ASSESSMENT",
        "documentation": "DOCUMENT"
    }

    DEPENDENCIES = {
        "geometry": [],
        "simulation_geometry": ["geometry"],
        "radiation": ["simulation_geometry"],
        "trajectory": ["geometry", "radiation"],
        "dose": ["trajectory", "radiation"],
        "documentation": []
    }

    PROCESSING_ORDER = [
        "geometry",
        "simulation_geometry",
        "radiation",
        "trajectory",
        "dose"
    ]

    def setUp(self):
        super().setUp()

        self.resources = {}
        self.versions = {}
        self.relationships = {}
        self.expected_files = {}

    # Project construction

    def initialize_project(self):
        self.project = self.create_project(
            name="DORADO SAFE Studio integration project",
            description="Nuclear decommissioning workflow"
        )

        self.scenes = {
            "geometry": self.create_scene(
                name="Reactor building"
            ),
            "simulation": self.create_scene(
                name="Radiological simulation"
            ),
            "planning": self.create_scene(
                name="Mission planning"
            )
        }

        assignments = {
            "geometry": "geometry",
            "simulation_geometry": "simulation",
            "radiation": "simulation",
            "trajectory": "planning",
            "dose": "planning",
            "documentation": "geometry"
        }

        for key, scene_key in assignments.items():
            resource = self.create_resource(
                self.scenes[scene_key]["id"],
                name=key.replace("_", " ").capitalize(),
                resource_type=self.RESOURCE_TYPES[key]
            )

            self.resources[key] = resource

    # Synthetic external artifacts

    @staticmethod
    def json_bytes(document):
        return json.dumps(
            document,
            ensure_ascii=False,
            sort_keys=True,
            indent=2
        ).encode("utf-8")

    def build_artifact_files(self, key, number):
        directory = f"artifacts/{key}/v{number}"

        if key == "geometry":
            content = (
                "ISO-10303-21;\n"
                "HEADER;\n"
                f"/* Geometry revision {number} */\n"
                "ENDSEC;\n"
                "DATA;\n"
                "ENDSEC;\n"
                "END-ISO-10303-21;\n"
            ).encode("utf-8")

            return [
                (
                    f"{directory}/building.ifc",
                    content,
                    "application/octet-stream",
                    "MODEL"
                )
            ]

        if key == "simulation_geometry":
            content = (
                '<?xml version="1.0"?>\n'
                f"<gdml><!-- Revision {number} --></gdml>\n"
            ).encode("utf-8")

            return [
                (
                    f"{directory}/geometry.gdml",
                    content,
                    "application/xml",
                    "MODEL"
                )
            ]

        if key == "radiation":
            header = (
                "ObjectType = Image\n"
                "NDims = 3\n"
                "DimSize = 2 2 1\n"
                "ElementType = MET_FLOAT\n"
                "ElementByteOrderMSB = False\n"
                "ElementDataFile = field.raw\n"
            ).encode("utf-8")

            volume = struct.pack(
                "<4f",
                0.1 * number,
                0.2 * number,
                0.3 * number,
                0.4 * number
            )

            return [
                (
                    f"{directory}/field.mhd",
                    header,
                    "text/plain",
                    "HEADER"
                ),
                (
                    f"{directory}/field.raw",
                    volume,
                    "application/octet-stream",
                    "VOLUME"
                )
            ]

        if key == "trajectory":
            content = self.json_bytes({
                "revision": number,
                "durationSeconds": 120,
                "waypoints": [
                    {
                        "time": 0,
                        "position": [0.0, 0.0, 0.0]
                    },
                    {
                        "time": 60,
                        "position": [float(number), 1.0, 0.0]
                    },
                    {
                        "time": 120,
                        "position": [2.0, 1.0, 0.0]
                    }
                ]
            })

            return [
                (
                    f"{directory}/trajectory.json",
                    content,
                    "application/json",
                    "TRAJECTORY"
                )
            ]

        if key == "dose":
            content = self.json_bytes({
                "revision": number,
                "operator": "operator-001",
                "estimatedDose": 0.025 * number,
                "unit": "mSv"
            })

            return [
                (
                    f"{directory}/dose.json",
                    content,
                    "application/json",
                    "RESULT"
                )
            ]

        if key == "documentation":
            content = (
                "Independent project documentation\n"
                f"Revision: {number}\n"
            ).encode("utf-8")

            return [
                (
                    f"{directory}/documentation.txt",
                    content,
                    "text/plain",
                    "DOCUMENT"
                )
            ]

        raise ValueError(
            f"Unsupported artifact: {key}"
        )

    # Version and relationship helpers

    def connect(
        self,
        source_key,
        source_number,
        target_key,
        target_number,
        relationship_type
    ):
        source = self.versions[
            (source_key, source_number)
        ]

        target = self.versions[
            (target_key, target_number)
        ]

        relationship = self.create_relationship(
            source["id"],
            target["id"],
            relationship_type
        )

        relationship_key = (
            source_key,
            source_number,
            target_key,
            target_number,
            relationship_type
        )

        self.relationships[
            relationship_key
        ] = relationship

        return relationship

    def register_artifact(
        self,
        key,
        number,
        activate=True
    ):
        resource = self.resources[key]

        inputs = []

        for path, content, content_type, role in (
            self.build_artifact_files(key, number)
        ):
            self.assertNotIn(
                path,
                self.expected_files
            )

            self.write_file(
                path,
                content
            )

            self.expected_files[path] = content

            inputs.append(
                self.file_input(
                    path,
                    content_type=content_type,
                    role=role
                )
            )

        version = self.create_version(
            resource["id"],
            inputs,
            description=f"{key} revision {number}",
            created_by="DORADO integration client"
        )

        self.assertEqual(
            version["number"],
            number
        )

        self.assertFalse(
            version["active"]
        )

        self.assertFalse(
            version["sealed"]
        )

        self.versions[
            (key, number)
        ] = version

        # Register historical revision provenance.

        if number > 1:
            self.connect(
                key,
                number,
                key,
                number - 1,
                self.REVISION_OF
            )

        # Register operational dependencies using the currently
        # active version of every required resource.

        for dependency_key in self.DEPENDENCIES[key]:
            dependency_resource = self.call(
                "resourceGet",
                id=self.resources[dependency_key]["id"]
            )

            active_id = dependency_resource[
                "activeVersionId"
            ]

            self.assertIsNotNone(
                active_id
            )

            dependency = self.call(
                "versionGet",
                id=active_id
            )

            self.assertTrue(
                dependency["sealed"]
            )

            self.connect(
                key,
                number,
                dependency_key,
                dependency["number"],
                self.DERIVED_FROM
            )

        if activate:
            version = self.activate_artifact(
                key,
                number
            )

        return version

    def activate_artifact(self, key, number):
        version = self.versions[
            (key, number)
        ]

        activated = self.activate_version(
            version["id"]
        )

        self.assertTrue(
            activated["active"]
        )

        self.assertTrue(
            activated["sealed"]
        )

        self.assertEqual(
            activated["files"],
            version["files"]
        )

        self.versions[
            (key, number)
        ] = activated

        self.assert_active_version(
            key,
            number
        )

        return activated

    def assert_active_version(self, key, number):
        resource = self.call(
            "resourceGet",
            id=self.resources[key]["id"]
        )

        version = self.versions[
            (key, number)
        ]

        self.assertEqual(
            resource["activeVersionId"],
            version["id"]
        )

        versions = self.call(
            "versionGetAll",
            resourceId=resource["id"]
        )

        active_versions = [
            item
            for item in versions
            if item["active"]
        ]

        self.assertEqual(
            len(active_versions),
            1
        )

        self.assertEqual(
            active_versions[0]["id"],
            version["id"]
        )

    # Provenance and obsolescence assertions

    def assert_outdated_versions(self, expected):
        result = self.call(
            "provenanceGetOutdated"
        )

        expected_entries = []

        for key, number, reasons in expected:
            resource = self.resources[key]

            version = self.versions[
                (key, number)
            ]

            expected_reasons = []

            for (
                dependency_key,
                required_number,
                active_number
            ) in reasons:
                dependency_resource = self.resources[
                    dependency_key
                ]

                required = self.versions[
                    (dependency_key, required_number)
                ]

                active = self.versions[
                    (dependency_key, active_number)
                ]

                expected_reasons.append({
                    "dependencyResourceId": dependency_resource["id"],
                    "requiredVersionId": required["id"],
                    "activeVersionId": active["id"]
                })

            expected_entries.append({
                "versionId": version["id"],
                "resourceId": resource["id"],
                "sceneId": resource["sceneId"],
                "reasons": expected_reasons
            })

        self.assertEqual(
            len(result),
            len(expected_entries)
        )

        actual_by_version = {
            entry["versionId"]: entry
            for entry in result
        }

        self.assertEqual(
            set(actual_by_version),
            {
                entry["versionId"]
                for entry in expected_entries
            }
        )

        for expected_entry in expected_entries:
            actual = actual_by_version[
                expected_entry["versionId"]
            ]

            self.assertEqual(
                set(actual),
                set(expected_entry)
            )

            for field in [
                "versionId",
                "resourceId",
                "sceneId"
            ]:
                self.assertEqual(
                    actual[field],
                    expected_entry[field]
                )

            self.assertCountEqual(
                actual["reasons"],
                expected_entry["reasons"]
            )

    def assert_complete_relationship_graph(self):
        actual = self.call(
            "relationshipGetAll"
        )

        self.assertEqual(
            len(actual),
            len(self.relationships)
        )

        by_global_id = {
            relationship["globalId"]: relationship
            for relationship in actual
        }

        for key, original in self.relationships.items():
            (
                source_key,
                source_number,
                target_key,
                target_number,
                relationship_type
            ) = key

            source = self.versions[
                (source_key, source_number)
            ]

            target = self.versions[
                (target_key, target_number)
            ]

            restored = by_global_id[
                original["globalId"]
            ]

            self.assertEqual(
                restored["sourceId"],
                source["id"]
            )

            self.assertEqual(
                restored["targetId"],
                target["id"]
            )

            self.assertEqual(
                restored["type"],
                relationship_type
            )

            self.assertEqual(
                restored["editable"],
                not source["sealed"]
            )

    def assert_ancestors(self, key, number, expected):
        root = self.versions[
            (key, number)
        ]

        result = self.call(
            "provenanceGetAncestors",
            id=root["id"]
        )

        self.assertEqual(
            result["rootId"],
            root["id"]
        )

        self.assertCountEqual(
            result["versionIds"],
            [
                self.versions[version_key]["id"]
                for version_key in expected
            ]
        )

        self.assertNotIn(
            root["id"],
            result["versionIds"]
        )

    # Persistent identity resolution

    def refresh_session_identifiers(self):
        scenes = {
            scene["globalId"]: scene
            for scene in self.call("sceneGetAll")
        }

        resources = {
            resource["globalId"]: resource
            for resource in self.call("resourceGetAll")
        }

        self.assertEqual(
            len(scenes),
            len(self.scenes)
        )

        self.assertEqual(
            len(resources),
            len(self.resources)
        )

        for key, previous in self.scenes.items():
            self.scenes[key] = scenes[
                previous["globalId"]
            ]

        for key, previous in self.resources.items():
            self.resources[key] = resources[
                previous["globalId"]
            ]

        versions = {}

        for resource in resources.values():
            for version in self.call(
                "versionGetAll",
                resourceId=resource["id"]
            ):
                versions[
                    version["globalId"]
                ] = version

        self.assertEqual(
            len(versions),
            len(self.versions)
        )

        for key, previous in self.versions.items():
            restored = versions[
                previous["globalId"]
            ]

            self.assertEqual(
                restored["number"],
                previous["number"]
            )

            self.assertEqual(
                restored["files"],
                previous["files"]
            )

            self.versions[key] = restored

        relationships = {
            relationship["globalId"]: relationship
            for relationship in self.call("relationshipGetAll")
        }

        self.assertEqual(
            len(relationships),
            len(self.relationships)
        )

        for key, previous in self.relationships.items():
            self.relationships[key] = relationships[
                previous["globalId"]
            ]

        self.assert_complete_relationship_graph()

    def save_and_reopen_project(self):
        saved = self.save_project()

        self.assertFalse(
            saved["dirty"]
        )

        self.assert_clean_exit()

        self.restart_session()

        loaded = self.load_project()

        self.assertEqual(
            loaded["aasId"],
            self.project["aasId"]
        )

        self.assertEqual(
            loaded["globalAssetId"],
            self.project["globalAssetId"]
        )

        self.assertEqual(
            loaded["name"],
            self.project["name"]
        )

        self.assertFalse(
            loaded["dirty"]
        )

        self.refresh_session_identifiers()

        self.assert_valid_project()

    # Physical artifact verification

    def assert_external_files_preserved(self):
        actual_files = {
            path.relative_to(self.root).as_posix()
            for path in self.root.rglob("*")
            if path.is_file()
        }

        expected_paths = (
            set(self.expected_files) |
            {self.manifest.name}
        )

        self.assertEqual(
            actual_files,
            expected_paths
        )

        for path, expected in self.expected_files.items():
            with self.subTest(path=path):
                self.assertEqual(
                    (self.root / path).read_bytes(),
                    expected
                )

        self.assertTrue(
            self.call("resourceVerifyAll")["valid"]
        )

    # Complete DORADO workflow

    def test_decommissioning_workflow_across_sessions(self):

        # Phase 1: Initialize the digital twin.

        self.initialize_project()

        self.assertEqual(
            self.call("provenanceGetOutdated"),
            []
        )

        self.assertFalse(
            self.manifest.exists()
        )

        # Phase 2: Register and activate the initial artifacts.

        for key in self.PROCESSING_ORDER:
            with self.subTest(
                phase="initial_registration",
                artifact=key
            ):
                self.register_artifact(
                    key,
                    1
                )

        documentation = self.register_artifact(
            "documentation",
            1
        )

        self.assertEqual(
            len(self.call("sceneGetAll")),
            3
        )

        self.assertEqual(
            len(self.call("resourceGetAll")),
            6
        )

        self.assertEqual(
            len(self.call("relationshipGetAll")),
            6
        )

        self.assert_ancestors(
            "dose",
            1,
            [
                ("trajectory", 1),
                ("radiation", 1),
                ("simulation_geometry", 1),
                ("geometry", 1)
            ]
        )

        self.assert_ancestors(
            "documentation",
            1,
            []
        )

        self.assert_outdated_versions([])

        self.assertTrue(
            self.call("resourceVerifyAll")["valid"]
        )

        self.assert_valid_project()

        # Phase 3: Persist the project and simulate a new client session.

        self.save_and_reopen_project()

        self.assert_external_files_preserved()

        self.assert_outdated_versions([])

        # Phase 4: Introduce a new IFC geometry revision.

        self.register_artifact(
            "geometry",
            2,
            activate=False
        )

        self.assert_active_version(
            "geometry",
            1
        )

        self.assert_outdated_versions([])

        self.activate_artifact(
            "geometry",
            2
        )

        geometry_reason = (
            "geometry",
            1,
            2
        )

        outdated_after_geometry_update = [
            (
                key,
                1,
                [geometry_reason]
            )
            for key in self.PROCESSING_ORDER[1:]
        ]

        self.assert_outdated_versions(
            outdated_after_geometry_update
        )

        # All files remain valid even though several artifacts
        # are operationally outdated.

        self.assertTrue(
            self.call("resourceVerifyAll")["valid"]
        )

        # Phase 5: Save a partially outdated project and resume later.

        self.save_and_reopen_project()

        self.assert_outdated_versions(
            outdated_after_geometry_update
        )

        # Phase 6: Regenerate the simulation geometry.

        self.register_artifact(
            "simulation_geometry",
            2
        )

        simulation_geometry_reason = (
            "simulation_geometry",
            1,
            2
        )

        self.assert_outdated_versions([
            (
                key,
                1,
                [
                    geometry_reason,
                    simulation_geometry_reason
                ]
            )
            for key in [
                "radiation",
                "trajectory",
                "dose"
            ]
        ])

        # Phase 7: Register a new radiation field without activation.

        radiation_v2 = self.register_artifact(
            "radiation",
            2,
            activate=False
        )

        self.assert_active_version(
            "radiation",
            1
        )

        self.assertFalse(
            radiation_v2["sealed"]
        )

        # Simulate an incomplete or corrupted artifact produced
        # by an external simulation service.

        volume_file = next(
            file
            for file in radiation_v2["files"]
            if file["role"] == "VOLUME"
        )

        volume_path = self.root / volume_file["path"]

        original_volume = self.expected_files[
            volume_file["path"]
        ]

        volume_path.write_bytes(
            bytes(
                byte ^ 0xff
                for byte in original_volume
            )
        )

        verification = self.call(
            "resourceVerify",
            id=self.resources["radiation"]["id"],
            versionId=radiation_v2["id"]
        )

        self.assertFalse(
            verification["valid"]
        )

        self.assertEqual(
            [
                file["status"]
                for file in verification["versions"][0]["files"]
            ],
            [
                "VALID",
                "HASH_MISMATCH"
            ]
        )

        self.expect_error(
            "versionActivate",
            "FILE_INTEGRITY_ERROR",
            id=radiation_v2["id"]
        )

        self.assert_active_version(
            "radiation",
            1
        )

        self.assertEqual(
            self.call(
                "versionGet",
                id=radiation_v2["id"]
            ),
            radiation_v2
        )

        # Restore the external artifact and activate the version.

        volume_path.write_bytes(
            original_volume
        )

        self.activate_artifact(
            "radiation",
            2
        )

        radiation_reason = (
            "radiation",
            1,
            2
        )

        self.assert_outdated_versions([
            (
                key,
                1,
                [
                    geometry_reason,
                    simulation_geometry_reason,
                    radiation_reason
                ]
            )
            for key in [
                "trajectory",
                "dose"
            ]
        ])

        # Phase 8: Recompute the operator trajectory.

        self.register_artifact(
            "trajectory",
            2
        )

        trajectory_reason = (
            "trajectory",
            1,
            2
        )

        self.assert_outdated_versions([
            (
                "dose",
                1,
                [
                    geometry_reason,
                    simulation_geometry_reason,
                    radiation_reason,
                    trajectory_reason
                ]
            )
        ])

        # Phase 9: Recompute the dose assessment.

        self.register_artifact(
            "dose",
            2
        )

        self.assert_outdated_versions([])

        for key in self.PROCESSING_ORDER:
            self.assert_active_version(
                key,
                2
            )

        self.assert_active_version(
            "documentation",
            1
        )

        self.assertEqual(
            self.versions[
                ("documentation", 1)
            ]["globalId"],
            documentation["globalId"]
        )

        self.assertTrue(
            self.call("resourceVerifyAll")["valid"]
        )

        self.assert_valid_project()

        # Phase 10: Persist the fully updated digital twin.

        self.save_and_reopen_project()

        self.assert_outdated_versions([])

        self.assert_external_files_preserved()

        self.assertEqual(
            len(self.versions),
            11
        )

        # Six initial operational relationships, six updated
        # operational relationships and five revision relationships.

        self.assertEqual(
            len(self.call("relationshipGetAll")),
            17
        )

        # Phase 11: Verify the complete historical record.

        for key in self.PROCESSING_ORDER:
            with self.subTest(
                phase="historical_verification",
                artifact=key
            ):
                resource = self.resources[key]

                versions = self.call(
                    "versionGetAll",
                    resourceId=resource["id"]
                )

                self.assertEqual(
                    [
                        version["number"]
                        for version in versions
                    ],
                    [1, 2]
                )

                self.assertFalse(
                    versions[0]["active"]
                )

                self.assertTrue(
                    versions[0]["sealed"]
                )

                self.assertTrue(
                    versions[1]["active"]
                )

                self.assertTrue(
                    versions[1]["sealed"]
                )

                self.assert_active_version(
                    key,
                    2
                )

        # Historical dose assessments retain their original
        # dependency chain.

        self.assert_ancestors(
            "dose",
            1,
            [
                ("trajectory", 1),
                ("radiation", 1),
                ("simulation_geometry", 1),
                ("geometry", 1)
            ]
        )

        # The new dose assessment exposes both its operational
        # dependencies and its complete revision history.

        expected_ancestors = [
            (key, number)
            for key in self.PROCESSING_ORDER
            for number in [1, 2]
            if (key, number) != ("dose", 2)
        ]

        self.assert_ancestors(
            "dose",
            2,
            expected_ancestors
        )

        self.assert_complete_relationship_graph()

        for relationship in self.call(
            "relationshipGetAll"
        ):
            self.assertFalse(
                relationship["editable"]
            )

        self.assertEqual(
            len(self.call("relationshipGetAll")),
            17
        )

        self.assert_active_version(
            "documentation",
            1
        )

        self.assert_outdated_versions([])

        self.assertFalse(
            self.call("projectGet")["dirty"]
        )

        self.assert_valid_project()

        self.assert_clean_exit()


if __name__ == "__main__":
    unittest.main()