import unittest

from collections import deque

from cli_test_utils import CliTestCase


class ProvenanceTests(CliTestCase):

    DEPENDS_ON = "urn:aas-cli:relation:dependsOn"
    DERIVED_FROM = "http://www.w3.org/ns/prov#wasDerivedFrom"
    REVISION_OF = "http://www.w3.org/ns/prov#wasRevisionOf"

    def setUp(self):
        super().setUp()

        self.create_project()

        self.geometry_scene = self.create_scene(
            name="Geometry scene"
        )

        self.simulation_scene = self.create_scene(
            name="Simulation scene"
        )

        self.planning_scene = self.create_scene(
            name="Planning scene"
        )

        self.resources = {}
        self.versions = {}
        self.relationships = []

    # Graph construction helpers

    def add_resource(self, name, scene, resource_type="DOCUMENT"):
        resource = self.create_resource(
            scene["id"],
            name=name,
            resource_type=resource_type
        )

        self.resources[name] = resource

        return resource

    def add_version(
        self,
        name,
        resource,
        dependencies=(),
        activate=True
    ):
        path = f"artifacts/{name}.bin"

        self.write_file(
            path,
            name.encode("utf-8")
        )

        version = self.create_version(
            resource["id"],
            [self.file_input(path)]
        )

        for dependency in dependencies:
            self.connect(
                version,
                dependency
            )

        if activate:
            version = self.activate_version(
                version["id"]
            )

        self.versions[name] = version

        return version

    def connect(
        self,
        source,
        target,
        relationship_type=None
    ):
        relationship = self.create_relationship(
            source["id"],
            target["id"],
            self.DEPENDS_ON
            if relationship_type is None
            else relationship_type
        )

        self.relationships.append(
            relationship
        )

        return relationship

    def add_node(
        self,
        name,
        scene,
        dependencies=(),
        resource_type="DOCUMENT",
        activate=True
    ):
        resource = self.add_resource(
            name,
            scene,
            resource_type
        )

        return self.add_version(
            name,
            resource,
            dependencies=dependencies,
            activate=activate
        )

    def add_revision(
        self,
        name,
        resource,
        previous=None,
        dependencies=(),
        activate=True
    ):
        version = self.add_version(
            name,
            resource,
            dependencies=dependencies,
            activate=False
        )

        if previous is not None:
            self.connect(
                version,
                previous,
                self.REVISION_OF
            )

        if activate:
            version = self.activate_version(
                version["id"]
            )

        self.versions[name] = version

        return version

    # Graph fixtures

    def create_chain(self):
        # mission -> radiation -> geometry

        geometry = self.add_node(
            "geometry",
            self.geometry_scene,
            resource_type="IFC"
        )

        radiation = self.add_node(
            "radiation",
            self.simulation_scene,
            dependencies=[geometry],
            resource_type="RADIATION_FIELD"
        )

        mission = self.add_node(
            "mission",
            self.planning_scene,
            dependencies=[radiation],
            resource_type="RECORD"
        )

        return geometry, radiation, mission

    def create_diamond(self):
        #             mission
        #             /     \
        #        radiation  geometry_export
        #             \     /
        #              geometry

        geometry = self.add_node(
            "geometry",
            self.geometry_scene,
            resource_type="IFC"
        )

        radiation = self.add_node(
            "radiation",
            self.simulation_scene,
            dependencies=[geometry],
            resource_type="RADIATION_FIELD"
        )

        geometry_export = self.add_node(
            "geometry_export",
            self.simulation_scene,
            dependencies=[geometry],
            resource_type="GDML"
        )

        mission = self.add_node(
            "mission",
            self.planning_scene,
            dependencies=[
                radiation,
                geometry_export
            ],
            resource_type="RECORD"
        )

        return geometry, radiation, geometry_export, mission

    # Traversal helpers

    def assert_traversal(
        self,
        command,
        root,
        expected_versions,
        expected_relationships,
        recursive=None
    ):
        params = {
            "id": root["id"]
        }

        if recursive is not None:
            params["recursive"] = recursive

        result = self.call(
            command,
            **params
        )

        self.assertEqual(
            set(result),
            {
                "rootId",
                "versionIds",
                "relationshipIds"
            }
        )

        self.assertEqual(
            result["rootId"],
            root["id"]
        )

        self.assertCountEqual(
            result["versionIds"],
            [
                version["id"]
                for version in expected_versions
            ]
        )

        self.assertCountEqual(
            result["relationshipIds"],
            [
                relationship["id"]
                for relationship in expected_relationships
            ]
        )

        self.assertNotIn(
            root["id"],
            result["versionIds"]
        )

        self.assertEqual(
            len(result["versionIds"]),
            len(set(result["versionIds"]))
        )

        self.assertEqual(
            len(result["relationshipIds"]),
            len(set(result["relationshipIds"]))
        )

        return result

    def expected_traversal_order(
        self,
        root,
        relationships,
        ancestors=True,
        recursive=True
    ):
        # Reference BFS implementation using the public API contract.

        ordered = sorted(
            relationships,
            key=lambda relationship: relationship["globalId"]
        )

        source_field = (
            "sourceId" if ancestors else "targetId"
        )

        target_field = (
            "targetId" if ancestors else "sourceId"
        )

        pending = deque([root["id"]])
        visited = {root["id"]}
        version_ids = []
        relationship_ids = []

        while pending:
            current = pending.popleft()

            for relationship in ordered:
                if relationship[source_field] != current:
                    continue

                relationship_ids.append(
                    relationship["id"]
                )

                target = relationship[target_field]

                if target not in visited:
                    visited.add(target)
                    version_ids.append(target)

                    if recursive:
                        pending.append(target)

            if not recursive:
                break

        return {
            "rootId": root["id"],
            "versionIds": version_ids,
            "relationshipIds": relationship_ids
        }

    # Outdated version helpers

    @staticmethod
    def outdated_reason(resource, required, active):
        return {
            "dependencyResourceId": resource["id"],
            "requiredVersionId": required["id"],
            "activeVersionId": (
                None if active is None else active["id"]
            )
        }

    @staticmethod
    def outdated_entry(version, resource, reasons):
        return {
            "versionId": version["id"],
            "resourceId": resource["id"],
            "sceneId": resource["sceneId"],
            "reasons": reasons
        }

    def assert_outdated(self, expected, scene=None):
        params = {}

        if scene is not None:
            params["sceneId"] = scene["id"]

        result = self.call(
            "provenanceGetOutdated",
            **params
        )

        version_index = {
            version["id"]: version
            for version in self.versions.values()
        }

        resource_index = {
            resource["id"]: resource
            for resource in self.resources.values()
        }

        ordered = []

        for entry in expected:
            reasons = sorted(
                entry["reasons"],
                key=lambda reason: (
                    resource_index[
                        reason["dependencyResourceId"]
                    ]["globalId"],
                    version_index[
                        reason["requiredVersionId"]
                    ]["number"],
                    version_index[
                        reason["requiredVersionId"]
                    ]["globalId"]
                )
            )

            ordered.append(
                {
                    **entry,
                    "reasons": reasons
                }
            )

        ordered.sort(
            key=lambda entry: version_index[
                entry["versionId"]
            ]["globalId"]
        )

        self.assertEqual(
            result,
            ordered
        )

        return result

    # Empty and disconnected graphs

    def test_project_without_versions_has_no_outdated_versions(self):
        self.assert_outdated([])

        self.assert_outdated(
            [],
            scene=self.geometry_scene
        )

    def test_isolated_version_has_no_ancestors_or_descendants(self):
        first = self.add_node(
            "isolated_a",
            self.geometry_scene
        )

        second = self.add_node(
            "isolated_b",
            self.simulation_scene,
            activate=False
        )

        for version in [first, second]:
            for command in [
                "provenanceGetAncestors",
                "provenanceGetDescendants"
            ]:
                for recursive in [True, False]:
                    with self.subTest(
                        version_id=version["id"],
                        command=command,
                        recursive=recursive
                    ):
                        self.assert_traversal(
                            command,
                            version,
                            [],
                            [],
                            recursive=recursive
                        )

        self.assert_outdated([])

    # Direct and transitive traversals

    def test_direct_and_transitive_ancestors(self):
        geometry, radiation, mission = self.create_chain()

        radiation_geometry = self.relationships[0]
        mission_radiation = self.relationships[1]

        direct = self.assert_traversal(
            "provenanceGetAncestors",
            mission,
            [radiation],
            [mission_radiation],
            recursive=False
        )

        transitive = self.assert_traversal(
            "provenanceGetAncestors",
            mission,
            [radiation, geometry],
            [
                mission_radiation,
                radiation_geometry
            ],
            recursive=True
        )

        self.assertEqual(
            direct["versionIds"],
            [radiation["id"]]
        )

        self.assertEqual(
            transitive["versionIds"],
            [
                radiation["id"],
                geometry["id"]
            ]
        )

        self.assertEqual(
            transitive["relationshipIds"],
            [
                mission_radiation["id"],
                radiation_geometry["id"]
            ]
        )

        self.assertEqual(
            self.call(
                "provenanceGetAncestors",
                id=mission["id"]
            ),
            transitive
        )

        self.assert_traversal(
            "provenanceGetAncestors",
            geometry,
            [],
            []
        )

    def test_direct_and_transitive_descendants(self):
        geometry, radiation, mission = self.create_chain()

        radiation_geometry = self.relationships[0]
        mission_radiation = self.relationships[1]

        self.assert_traversal(
            "provenanceGetDescendants",
            geometry,
            [radiation],
            [radiation_geometry],
            recursive=False
        )

        transitive = self.assert_traversal(
            "provenanceGetDescendants",
            geometry,
            [radiation, mission],
            [
                radiation_geometry,
                mission_radiation
            ],
            recursive=True
        )

        self.assertEqual(
            transitive["versionIds"],
            [
                radiation["id"],
                mission["id"]
            ]
        )

        self.assertEqual(
            transitive["relationshipIds"],
            [
                radiation_geometry["id"],
                mission_radiation["id"]
            ]
        )

        self.assertEqual(
            self.call(
                "provenanceGetDescendants",
                id=geometry["id"]
            ),
            transitive
        )

        self.assert_traversal(
            "provenanceGetDescendants",
            mission,
            [],
            []
        )

    # Branching graphs and deterministic ordering

    def test_diamond_graph_deduplicates_versions_but_preserves_edges(self):
        (
            geometry,
            radiation,
            geometry_export,
            mission
        ) = self.create_diamond()

        ancestors = self.assert_traversal(
            "provenanceGetAncestors",
            mission,
            [
                radiation,
                geometry_export,
                geometry
            ],
            self.relationships
        )

        self.assertEqual(
            len(ancestors["versionIds"]),
            3
        )

        self.assertEqual(
            len(ancestors["relationshipIds"]),
            4
        )

        descendants = self.assert_traversal(
            "provenanceGetDescendants",
            geometry,
            [
                radiation,
                geometry_export,
                mission
            ],
            self.relationships
        )

        self.assertEqual(
            len(descendants["versionIds"]),
            3
        )

        self.assertEqual(
            len(descendants["relationshipIds"]),
            4
        )

    def test_parallel_relationships_preserve_distinct_edges(self):
        geometry = self.add_node(
            "geometry",
            self.geometry_scene
        )

        radiation = self.add_node(
            "radiation",
            self.simulation_scene,
            activate=False
        )

        first = self.connect(
            radiation,
            geometry,
            self.DEPENDS_ON
        )

        second = self.connect(
            radiation,
            geometry,
            self.DERIVED_FROM
        )

        self.activate_version(
            radiation["id"]
        )

        for recursive in [True, False]:
            with self.subTest(recursive=recursive):
                self.assert_traversal(
                    "provenanceGetAncestors",
                    radiation,
                    [geometry],
                    [first, second],
                    recursive=recursive
                )

                self.assert_traversal(
                    "provenanceGetDescendants",
                    geometry,
                    [radiation],
                    [first, second],
                    recursive=recursive
                )

    def test_traversal_order_is_breadth_first_and_deterministic(self):
        (
            geometry,
            radiation,
            geometry_export,
            mission
        ) = self.create_diamond()

        report = self.add_node(
            "report",
            self.planning_scene,
            dependencies=[
                mission,
                radiation,
                geometry
            ]
        )

        isolated = self.add_node(
            "isolated",
            self.geometry_scene
        )

        roots = [
            geometry,
            radiation,
            geometry_export,
            mission,
            report,
            isolated
        ]

        relationships = self.call(
            "relationshipGetAll"
        )

        for root in roots:
            for ancestors in [True, False]:
                command = (
                    "provenanceGetAncestors"
                    if ancestors
                    else "provenanceGetDescendants"
                )

                for recursive in [True, False]:
                    with self.subTest(
                        root=root["id"],
                        command=command,
                        recursive=recursive
                    ):
                        expected = self.expected_traversal_order(
                            root,
                            relationships,
                            ancestors=ancestors,
                            recursive=recursive
                        )

                        actual = self.call(
                            command,
                            id=root["id"],
                            recursive=recursive
                        )

                        self.assertEqual(
                            actual,
                            expected
                        )

    # Graph index updates

    def test_traversals_reflect_relationship_updates_and_deletions(self):
        geometry, radiation, mission = self.create_chain()

        draft = self.add_node(
            "draft",
            self.planning_scene,
            activate=False
        )

        relationship = self.connect(
            draft,
            radiation
        )

        self.assert_traversal(
            "provenanceGetAncestors",
            draft,
            [radiation, geometry],
            [
                relationship,
                self.relationships[0]
            ]
        )

        updated = self.call(
            "relationshipUpdate",
            id=relationship["id"],
            targetId=mission["id"]
        )

        self.assert_traversal(
            "provenanceGetAncestors",
            draft,
            [
                mission,
                radiation,
                geometry
            ],
            [
                updated,
                self.relationships[0],
                self.relationships[1]
            ]
        )

        self.assert_traversal(
            "provenanceGetDescendants",
            radiation,
            [mission],
            [self.relationships[1]],
            recursive=False
        )

        self.assert_traversal(
            "provenanceGetDescendants",
            mission,
            [draft],
            [updated],
            recursive=False
        )

        self.call(
            "relationshipDelete",
            id=relationship["id"]
        )

        self.assert_traversal(
            "provenanceGetAncestors",
            draft,
            [],
            []
        )

        self.assert_traversal(
            "provenanceGetDescendants",
            mission,
            [],
            []
        )

        self.assert_valid_project()

    # Provenance query validation

    def test_invalid_provenance_queries_preserve_project(self):
        geometry, radiation, mission = self.create_chain()

        previous_project = self.save_project()

        previous_relationships = self.call(
            "relationshipGetAll"
        )

        for command in [
            "provenanceGetAncestors",
            "provenanceGetDescendants"
        ]:
            invalid_parameters = [
                {},
                {"id": ""},
                {"id": None},
                {"id": 42},
                {
                    "id": mission["id"],
                    "recursive": None
                },
                {
                    "id": mission["id"],
                    "recursive": 1
                },
                {
                    "id": mission["id"],
                    "recursive": "true"
                },
                {
                    "id": mission["id"],
                    "recursive": []
                },
                {
                    "id": mission["id"],
                    "unknown": True
                }
            ]

            for params in invalid_parameters:
                with self.subTest(
                    command=command,
                    params=params
                ):
                    self.expect_error(
                        command,
                        "INVALID_PARAMETERS",
                        **params
                    )

            self.expect_error(
                command,
                "ENTITY_NOT_FOUND",
                id="unknown-version"
            )

            self.expect_error(
                command,
                "INVALID_ENTITY_TYPE",
                id=self.resources["geometry"]["id"]
            )

        invalid_scene_filters = [
            ("", "INVALID_PARAMETERS"),
            (None, "INVALID_PARAMETERS"),
            (42, "INVALID_PARAMETERS"),
            ("unknown-scene", "ENTITY_NOT_FOUND"),
            (geometry["id"], "INVALID_ENTITY_TYPE")
        ]

        for scene_id, code in invalid_scene_filters:
            with self.subTest(scene_id=scene_id):
                self.expect_error(
                    "provenanceGetOutdated",
                    code,
                    sceneId=scene_id
                )

        self.assert_project_unchanged(
            previous_project
        )

        self.assertEqual(
            self.call("relationshipGetAll"),
            previous_relationships
        )

        self.assert_outdated([])

    # Direct obsolescence

    def test_new_unactivated_version_does_not_make_dependents_outdated(self):
        geometry, radiation, mission = self.create_chain()

        revision = self.add_revision(
            "geometry_v2",
            self.resources["geometry"],
            previous=geometry,
            activate=False
        )

        self.assertFalse(
            revision["active"]
        )

        self.assertFalse(
            revision["sealed"]
        )

        self.assert_outdated([])

        self.assertEqual(
            self.call(
                "resourceGet",
                id=self.resources["geometry"]["id"]
            )["activeVersionId"],
            geometry["id"]
        )

    def test_activation_makes_direct_and_transitive_dependents_outdated(self):
        geometry, radiation, mission = self.create_chain()

        self.assert_outdated([])

        geometry_v2 = self.add_revision(
            "geometry_v2",
            self.resources["geometry"],
            previous=geometry
        )

        reason = self.outdated_reason(
            self.resources["geometry"],
            geometry,
            geometry_v2
        )

        self.assert_outdated([
            self.outdated_entry(
                radiation,
                self.resources["radiation"],
                [reason]
            ),
            self.outdated_entry(
                mission,
                self.resources["mission"],
                [reason]
            )
        ])

        # Obsolescence does not deactivate or unseal a version.

        for version in [radiation, mission]:
            self.assertEqual(
                self.call(
                    "versionGet",
                    id=version["id"]
                ),
                version
            )

        self.assertTrue(
            self.call("resourceVerifyAll")["valid"]
        )

        self.assert_valid_project()

    # Obsolescence propagation

    def test_diamond_graph_deduplicates_outdated_reasons(self):
        (
            geometry,
            radiation,
            geometry_export,
            mission
        ) = self.create_diamond()

        geometry_v2 = self.add_revision(
            "geometry_v2",
            self.resources["geometry"],
            previous=geometry
        )

        reason = self.outdated_reason(
            self.resources["geometry"],
            geometry,
            geometry_v2
        )

        self.assert_outdated([
            self.outdated_entry(
                radiation,
                self.resources["radiation"],
                [reason]
            ),
            self.outdated_entry(
                geometry_export,
                self.resources["geometry_export"],
                [reason]
            ),
            self.outdated_entry(
                mission,
                self.resources["mission"],
                [reason]
            )
        ])

    def test_parallel_edges_do_not_duplicate_outdated_reasons(self):
        geometry = self.add_node(
            "geometry",
            self.geometry_scene
        )

        radiation = self.add_node(
            "radiation",
            self.simulation_scene,
            activate=False
        )

        self.connect(
            radiation,
            geometry,
            self.DEPENDS_ON
        )

        self.connect(
            radiation,
            geometry,
            self.DERIVED_FROM
        )

        self.activate_version(
            radiation["id"]
        )

        replacement = self.add_revision(
            "geometry_v2",
            self.resources["geometry"]
        )

        self.assert_outdated([
            self.outdated_entry(
                radiation,
                self.resources["radiation"],
                [
                    self.outdated_reason(
                        self.resources["geometry"],
                        geometry,
                        replacement
                    )
                ]
            )
        ])

    def test_multiple_outdated_dependencies_produce_distinct_reasons(self):
        geometry, radiation, mission = self.create_chain()

        geometry_v2 = self.add_revision(
            "geometry_v2",
            self.resources["geometry"],
            previous=geometry
        )

        radiation_v2 = self.add_revision(
            "radiation_v2",
            self.resources["radiation"],
            previous=radiation,
            dependencies=[geometry_v2]
        )

        geometry_reason = self.outdated_reason(
            self.resources["geometry"],
            geometry,
            geometry_v2
        )

        radiation_reason = self.outdated_reason(
            self.resources["radiation"],
            radiation,
            radiation_v2
        )

        self.assert_outdated([
            self.outdated_entry(
                mission,
                self.resources["mission"],
                [
                    geometry_reason,
                    radiation_reason
                ]
            )
        ])

    def test_distinct_required_versions_of_same_resource_remain_distinct(self):
        geometry_v1 = self.add_node(
            "geometry_v1",
            self.geometry_scene
        )

        resource = self.resources["geometry_v1"]

        geometry_v2 = self.add_revision(
            "geometry_v2",
            resource,
            previous=geometry_v1
        )

        geometry_v3 = self.add_revision(
            "geometry_v3",
            resource,
            previous=geometry_v2
        )

        comparison = self.add_node(
            "comparison",
            self.planning_scene,
            dependencies=[
                geometry_v1,
                geometry_v2,
                geometry_v3
            ]
        )

        self.assert_outdated([
            self.outdated_entry(
                comparison,
                self.resources["comparison"],
                [
                    self.outdated_reason(
                        resource,
                        geometry_v1,
                        geometry_v3
                    ),
                    self.outdated_reason(
                        resource,
                        geometry_v2,
                        geometry_v3
                    )
                ]
            )
        ])

    # Scene filtering

    def test_scene_filter_does_not_limit_dependency_traversal(self):
        geometry, radiation, mission = self.create_chain()

        geometry_v2 = self.add_revision(
            "geometry_v2",
            self.resources["geometry"],
            previous=geometry
        )

        reason = self.outdated_reason(
            self.resources["geometry"],
            geometry,
            geometry_v2
        )

        radiation_entry = self.outdated_entry(
            radiation,
            self.resources["radiation"],
            [reason]
        )

        mission_entry = self.outdated_entry(
            mission,
            self.resources["mission"],
            [reason]
        )

        self.assert_outdated([
            radiation_entry,
            mission_entry
        ])

        self.assert_outdated(
            [],
            scene=self.geometry_scene
        )

        self.assert_outdated(
            [radiation_entry],
            scene=self.simulation_scene
        )

        self.assert_outdated(
            [mission_entry],
            scene=self.planning_scene
        )

        empty_scene = self.create_scene(
            name="Empty scene"
        )

        self.assert_outdated(
            [],
            scene=empty_scene
        )

    # Active and historical versions

    def test_only_active_versions_are_reported_as_outdated(self):
        geometry, radiation, mission = self.create_chain()

        geometry_v2 = self.add_revision(
            "geometry_v2",
            self.resources["geometry"],
            previous=geometry
        )

        draft = self.add_revision(
            "radiation_draft",
            self.resources["radiation"],
            dependencies=[geometry],
            activate=False
        )

        reason = self.outdated_reason(
            self.resources["geometry"],
            geometry,
            geometry_v2
        )

        expected = [
            self.outdated_entry(
                radiation,
                self.resources["radiation"],
                [reason]
            ),
            self.outdated_entry(
                mission,
                self.resources["mission"],
                [reason]
            )
        ]

        result = self.assert_outdated(
            expected
        )

        self.assertNotIn(
            draft["id"],
            [
                entry["versionId"]
                for entry in result
            ]
        )

        replacement = self.add_revision(
            "radiation_v2",
            self.resources["radiation"],
            previous=radiation,
            dependencies=[geometry_v2]
        )

        result = self.assert_outdated([
            self.outdated_entry(
                mission,
                self.resources["mission"],
                [
                    reason,
                    self.outdated_reason(
                        self.resources["radiation"],
                        radiation,
                        replacement
                    )
                ]
            )
        ])

        self.assertNotIn(
            radiation["id"],
            [
                entry["versionId"]
                for entry in result
            ]
        )

    # Historical revision semantics

    def test_revision_relationship_is_preserved_in_provenance(self):
        geometry = self.add_node(
            "geometry",
            self.geometry_scene,
            resource_type="IFC"
        )

        geometry_v2 = self.add_revision(
            "geometry_v2",
            self.resources["geometry"],
            previous=geometry
        )

        relationship = self.relationships[-1]

        self.assertEqual(
            relationship["type"],
            self.REVISION_OF
        )

        self.assert_traversal(
            "provenanceGetAncestors",
            geometry_v2,
            [geometry],
            [relationship]
        )

        self.assert_traversal(
            "provenanceGetDescendants",
            geometry,
            [geometry_v2],
            [relationship]
        )

        self.assert_outdated([])

    def test_revision_edges_do_not_propagate_historical_dependencies(self):
        geometry, radiation, mission = self.create_chain()

        geometry_v2 = self.add_revision(
            "geometry_v2",
            self.resources["geometry"],
            previous=geometry
        )

        radiation_v2 = self.add_revision(
            "radiation_v2",
            self.resources["radiation"],
            previous=radiation,
            dependencies=[geometry_v2]
        )

        mission_v2 = self.add_revision(
            "mission_v2",
            self.resources["mission"],
            previous=mission,
            dependencies=[radiation_v2]
        )

        # Historical dependencies remain visible in provenance.

        ancestors = self.call(
            "provenanceGetAncestors",
            id=mission_v2["id"]
        )

        self.assertCountEqual(
            ancestors["versionIds"],
            [
                geometry["id"],
                geometry_v2["id"],
                radiation["id"],
                radiation_v2["id"],
                mission["id"]
            ]
        )

        # Historical branches must not affect operational compatibility.

        self.assert_outdated([])

    def test_operational_path_remains_effective_alongside_revision_path(self):
        geometry = self.add_node(
            "geometry",
            self.geometry_scene
        )

        radiation = self.add_node(
            "radiation",
            self.simulation_scene,
            dependencies=[geometry]
        )

        geometry_v2 = self.add_revision(
            "geometry_v2",
            self.resources["geometry"],
            previous=geometry
        )

        radiation_v2 = self.add_revision(
            "radiation_v2",
            self.resources["radiation"],
            previous=radiation,
            dependencies=[geometry_v2],
            activate=False
        )

        # The old geometry is still an explicit operational dependency,
        # even though it is also reachable through historical edges.

        self.connect(
            radiation_v2,
            geometry,
            self.DEPENDS_ON
        )

        self.activate_version(
            radiation_v2["id"]
        )

        self.assert_outdated([
            self.outdated_entry(
                radiation_v2,
                self.resources["radiation"],
                [
                    self.outdated_reason(
                        self.resources["geometry"],
                        geometry,
                        geometry_v2
                    )
                ]
            )
        ])

    def test_only_exact_revision_uri_is_excluded_from_obsolescence(self):
        geometry = self.add_node(
            "geometry",
            self.geometry_scene
        )

        custom = self.add_node(
            "custom",
            self.simulation_scene,
            activate=False
        )

        self.connect(
            custom,
            geometry,
            "urn:example:relation:wasRevisionOf"
        )

        self.activate_version(
            custom["id"]
        )

        geometry_v2 = self.add_revision(
            "geometry_v2",
            self.resources["geometry"],
            previous=geometry
        )

        self.assert_outdated([
            self.outdated_entry(
                custom,
                self.resources["custom"],
                [
                    self.outdated_reason(
                        self.resources["geometry"],
                        geometry,
                        geometry_v2
                    )
                ]
            )
        ])

    # Compatibility restoration

    def test_reactivating_compatible_version_clears_obsolescence(self):
        geometry, radiation, mission = self.create_chain()

        geometry_v2 = self.add_revision(
            "geometry_v2",
            self.resources["geometry"],
            previous=geometry
        )

        reason = self.outdated_reason(
            self.resources["geometry"],
            geometry,
            geometry_v2
        )

        expected = [
            self.outdated_entry(
                radiation,
                self.resources["radiation"],
                [reason]
            ),
            self.outdated_entry(
                mission,
                self.resources["mission"],
                [reason]
            )
        ]

        self.assert_outdated(expected)

        previous_relationships = self.call(
            "relationshipGetAll"
        )

        self.activate_version(
            geometry["id"]
        )

        self.assert_outdated([])

        self.activate_version(
            geometry_v2["id"]
        )

        self.assert_outdated(expected)

        self.activate_version(
            geometry["id"]
        )

        self.assert_outdated([])

        self.assertEqual(
            self.call("relationshipGetAll"),
            previous_relationships
        )

        self.assert_valid_project()

    def test_partial_compatibility_restoration_removes_only_matching_reason(self):
        geometry, radiation, mission = self.create_chain()

        geometry_v2 = self.add_revision(
            "geometry_v2",
            self.resources["geometry"],
            previous=geometry
        )

        radiation_v2 = self.add_revision(
            "radiation_v2",
            self.resources["radiation"],
            previous=radiation,
            dependencies=[geometry_v2]
        )

        self.assert_outdated([
            self.outdated_entry(
                mission,
                self.resources["mission"],
                [
                    self.outdated_reason(
                        self.resources["geometry"],
                        geometry,
                        geometry_v2
                    ),
                    self.outdated_reason(
                        self.resources["radiation"],
                        radiation,
                        radiation_v2
                    )
                ]
            )
        ])

        self.activate_version(
            radiation["id"]
        )

        remaining_reason = self.outdated_reason(
            self.resources["geometry"],
            geometry,
            geometry_v2
        )

        self.assert_outdated([
            self.outdated_entry(
                radiation,
                self.resources["radiation"],
                [remaining_reason]
            ),
            self.outdated_entry(
                mission,
                self.resources["mission"],
                [remaining_reason]
            )
        ])

        self.activate_version(
            geometry["id"]
        )

        self.assert_outdated([])

    def test_recomputed_artifacts_restore_operational_compatibility(self):
        geometry, radiation, mission = self.create_chain()

        geometry_v2 = self.add_revision(
            "geometry_v2",
            self.resources["geometry"],
            previous=geometry
        )

        geometry_reason = self.outdated_reason(
            self.resources["geometry"],
            geometry,
            geometry_v2
        )

        self.assert_outdated([
            self.outdated_entry(
                radiation,
                self.resources["radiation"],
                [geometry_reason]
            ),
            self.outdated_entry(
                mission,
                self.resources["mission"],
                [geometry_reason]
            )
        ])

        radiation_v2 = self.add_revision(
            "radiation_v2",
            self.resources["radiation"],
            previous=radiation,
            dependencies=[geometry_v2]
        )

        self.assert_outdated([
            self.outdated_entry(
                mission,
                self.resources["mission"],
                [
                    geometry_reason,
                    self.outdated_reason(
                        self.resources["radiation"],
                        radiation,
                        radiation_v2
                    )
                ]
            )
        ])

        self.add_revision(
            "mission_v2",
            self.resources["mission"],
            previous=mission,
            dependencies=[radiation_v2]
        )

        self.assert_outdated([])

        self.assertEqual(
            len(self.call("relationshipGetAll")),
            7
        )

        self.assert_valid_project()

    # Independence from physical file integrity

    def test_file_integrity_failure_does_not_imply_provenance_obsolescence(self):
        geometry, radiation, mission = self.create_chain()

        previous_project = self.save_project()

        path = self.root / geometry["files"][0]["path"]

        path.write_bytes(
            b"Modified geometry content"
        )

        self.assertFalse(
            self.call("resourceVerifyAll")["valid"]
        )

        self.assert_outdated([])

        self.assert_project_unchanged(
            previous_project
        )

        self.assert_valid_project()

    # Persistence of provenance semantics

    def test_provenance_results_are_preserved_after_reload(self):
        geometry, radiation, mission = self.create_chain()

        self.add_revision(
            "geometry_v2",
            self.resources["geometry"],
            previous=geometry
        )

        def persistent_snapshot():
            resources = self.call(
                "resourceGetAll"
            )

            scenes = self.call(
                "sceneGetAll"
            )

            versions = []

            for resource in resources:
                versions.extend(
                    self.call(
                        "versionGetAll",
                        resourceId=resource["id"]
                    )
                )

            relationships = self.call(
                "relationshipGetAll"
            )

            identifiers = {
                entity["id"]: entity["globalId"]
                for entity in (
                    scenes +
                    resources +
                    versions +
                    relationships
                )
            }

            traversals = {}

            for version in versions:
                queries = {}

                for command in [
                    "provenanceGetAncestors",
                    "provenanceGetDescendants"
                ]:
                    result = self.call(
                        command,
                        id=version["id"]
                    )

                    queries[command] = {
                        "rootId": identifiers[result["rootId"]],
                        "versionIds": [
                            identifiers[identifier]
                            for identifier in result["versionIds"]
                        ],
                        "relationshipIds": [
                            identifiers[identifier]
                            for identifier in result["relationshipIds"]
                        ]
                    }

                traversals[
                    version["globalId"]
                ] = queries

            outdated = []

            for entry in self.call(
                "provenanceGetOutdated"
            ):
                reasons = [
                    {
                        field: (
                            None
                            if identifier is None
                            else identifiers[identifier]
                        )
                        for field, identifier in reason.items()
                    }
                    for reason in entry["reasons"]
                ]

                outdated.append({
                    "versionId": identifiers[entry["versionId"]],
                    "resourceId": identifiers[entry["resourceId"]],
                    "sceneId": identifiers[entry["sceneId"]],
                    "reasons": reasons
                })

            return {
                "traversals": traversals,
                "outdated": outdated
            }

        previous = persistent_snapshot()

        self.save_project()

        self.restart_session()

        self.load_project()

        self.assertEqual(
            persistent_snapshot(),
            previous
        )

        self.assert_valid_project()


if __name__ == "__main__":
    unittest.main()