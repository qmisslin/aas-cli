import copy
import hashlib
import unittest
import uuid

from urllib.parse import quote

from cli_test_utils import CliTestCase


class ValidationTests(CliTestCase):

    PROFILE_NAMESPACE = "urn:aas-cli:profile:1:"
    DEPENDS_ON = "urn:aas-cli:relation:dependsOn"
    REVISION_OF = "http://www.w3.org/ns/prov#wasRevisionOf"

    def setUp(self):
        super().setUp()

        self.project = self.create_project(
            name="Validation project",
            description="Native AAS validation fixture"
        )

        self.scene = self.create_scene(
            name="Reactor building"
        )

        self.geometry = self.create_resource(
            self.scene["id"],
            name="Geometry",
            resource_type="IFC"
        )

        self.radiation = self.create_resource(
            self.scene["id"],
            name="Radiation field",
            resource_type="RADIATION_FIELD"
        )

        self.geometry_path = "geometry/Modèle #1 (100%).ifc"
        self.geometry_content = b"Geometry version 1"

        self.geometry_v1 = self.register_version(
            self.geometry,
            self.geometry_path,
            self.geometry_content,
            created_by="Geometry author"
        )

        self.geometry_v1 = self.activate_version(
            self.geometry_v1["id"]
        )

        self.geometry_v2 = self.register_version(
            self.geometry,
            "geometry/model-v2.ifc",
            b"Geometry version 2"
        )

        self.radiation_v1 = self.register_version(
            self.radiation,
            "radiation/field.raw",
            b"\x00\x01\x02\xff"
        )

        self.relationship = self.create_relationship(
            self.radiation_v1["id"],
            self.geometry_v1["id"],
            self.DEPENDS_ON
        )

        self.radiation_v1 = self.activate_version(
            self.radiation_v1["id"]
        )

        self.saved_project = self.save_project()
        self.document = self.read_manifest()

    # Fixture helpers

    def register_version(
        self,
        resource,
        path,
        content,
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
            description="Registered artifact",
            created_by=created_by
        )

    @staticmethod
    def new_global_id():
        return uuid.uuid4().urn

    @staticmethod
    def native_id_short(prefix, global_id):
        return prefix + uuid.UUID(global_id[9:]).hex

    @staticmethod
    def shell(document):
        return document["assetAdministrationShells"][0]

    @staticmethod
    def submodel(document, id_short):
        return next(
            submodel
            for submodel in document["submodels"]
            if submodel["idShort"] == id_short
        )

    @staticmethod
    def elements(parent):
        if parent["modelType"] == "Submodel":
            return parent.get("submodelElements", [])

        return parent.get("value", [])

    def element(self, parent, id_short):
        return next(
            element
            for element in self.elements(parent)
            if element["idShort"] == id_short
        )

    def native_scene(self, document):
        return self.element(
            self.submodel(document, "Scenes"),
            self.native_id_short(
                "Scene_",
                self.scene["globalId"]
            )
        )

    def native_resource(self, document, resource):
        resources = self.element(
            self.native_scene(document),
            "Resources"
        )

        return self.element(
            resources,
            self.native_id_short(
                "Resource_",
                resource["globalId"]
            )
        )

    def native_version(self, document, version):
        resource = next(
            resource
            for resource in [self.geometry, self.radiation]
            if resource["id"] == version["resourceId"]
        )

        versions = self.element(
            self.native_resource(document, resource),
            "Versions"
        )

        return self.element(
            versions,
            self.native_id_short(
                "Version_",
                version["globalId"]
            )
        )

    def native_file_entry(self, document, version):
        files = self.element(
            self.native_version(document, version),
            "Files"
        )

        return self.element(files, "File_1")

    def native_relationships(self, document):
        return self.element(
            self.submodel(document, "Provenance"),
            "Relationships"
        )["value"]

    def native_relationship(self, document):
        return self.element(
            self.element(
                self.submodel(document, "Provenance"),
                "Relationships"
            ),
            self.native_id_short(
                "Relationship_",
                self.relationship["globalId"]
            )
        )

    def version_reference(self, document, resource, version):
        return {
            "type": "ModelReference",
            "keys": [
                {
                    "type": "Submodel",
                    "value": self.submodel(document, "Scenes")["id"]
                },
                *[
                    {
                        "type": "SubmodelElementCollection",
                        "value": id_short
                    }
                    for id_short in [
                        self.native_id_short(
                            "Scene_",
                            self.scene["globalId"]
                        ),
                        "Resources",
                        self.native_id_short(
                            "Resource_",
                            resource["globalId"]
                        ),
                        "Versions",
                        self.native_id_short(
                            "Version_",
                            version["globalId"]
                        )
                    ]
                ]
            ]
        }

    @staticmethod
    def external_reference(identifier):
        return {
            "type": "ExternalReference",
            "keys": [
                {
                    "type": "GlobalReference",
                    "value": identifier
                }
            ]
        }

    @staticmethod
    def property_element(id_short, value_type, value):
        return {
            "modelType": "Property",
            "idShort": id_short,
            "valueType": value_type,
            "value": value
        }

    # Validation helpers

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
            "relationships": self.call("relationshipGetAll"),
            "outdated": self.call("provenanceGetOutdated")
        }

    def assert_rejected_manifest(self, document, code):
        previous = self.snapshot()
        original_bytes = self.manifest.read_bytes()

        destination = self.root / "invalid.aas.json"

        self.write_manifest(
            document,
            path=destination
        )

        candidate_bytes = destination.read_bytes()

        error = self.expect_error(
            "load",
            code,
            path=str(destination),
            discardChanges=True
        )

        self.assertEqual(
            self.snapshot(),
            previous
        )

        self.assertEqual(
            self.manifest.read_bytes(),
            original_bytes
        )

        self.assertEqual(
            destination.read_bytes(),
            candidate_bytes
        )

        self.assert_valid_project()

        return error

    def assert_native_property(
        self,
        parent,
        id_short,
        value_type,
        value
    ):
        property_element = self.element(
            parent,
            id_short
        )

        self.assertEqual(
            property_element["modelType"],
            "Property"
        )

        self.assertEqual(
            property_element["valueType"],
            value_type
        )

        self.assertIsInstance(
            property_element["value"],
            str
        )

        self.assertEqual(
            property_element["value"],
            value
        )

    def assert_semantic_id(self, element, identifier):
        self.assertEqual(
            element["semanticId"],
            self.external_reference(identifier)
        )

    # Native AAS structure

    def test_generated_environment_structure(self):
        document = self.document

        self.assertEqual(
            len(document["assetAdministrationShells"]),
            1
        )

        shell = self.shell(document)

        self.assertEqual(
            shell["modelType"],
            "AssetAdministrationShell"
        )

        self.assertEqual(
            shell["idShort"],
            "Project"
        )

        self.assertEqual(
            shell["id"],
            self.project["aasId"]
        )

        asset_information = shell["assetInformation"]

        self.assertEqual(
            asset_information["assetKind"],
            "Instance"
        )

        self.assertEqual(
            asset_information["globalAssetId"],
            self.project["globalAssetId"]
        )

        expected_submodels = {
            "ProjectInformation",
            "Scenes",
            "Provenance"
        }

        self.assertEqual(
            len(document["submodels"]),
            3
        )

        self.assertEqual(
            {
                submodel["idShort"]
                for submodel in document["submodels"]
            },
            expected_submodels
        )

        expected_references = []

        for submodel in document["submodels"]:
            with self.subTest(
                submodel=submodel["idShort"]
            ):
                self.assertEqual(
                    submodel["modelType"],
                    "Submodel"
                )

                self.assert_semantic_id(
                    submodel,
                    self.PROFILE_NAMESPACE + submodel["idShort"]
                )

                expected_references.append({
                    "type": "ModelReference",
                    "keys": [
                        {
                            "type": "Submodel",
                            "value": submodel["id"]
                        }
                    ]
                })

        self.assertCountEqual(
            shell["submodels"],
            expected_references
        )

        self.assert_valid_project()

    def test_native_project_properties_are_correctly_typed(self):
        information = self.submodel(
            self.document,
            "ProjectInformation"
        )

        expected = [
            ("ProfileVersion", "xs:string", "1.0.0"),
            (
                "Name",
                "xs:string",
                self.saved_project["name"]
            ),
            (
                "Description",
                "xs:string",
                self.saved_project["description"]
            ),
            (
                "CreatedAt",
                "xs:dateTime",
                self.saved_project["createdAt"]
            ),
            (
                "UpdatedAt",
                "xs:dateTime",
                self.saved_project["updatedAt"]
            )
        ]

        for id_short, value_type, value in expected:
            with self.subTest(property=id_short):
                self.assert_native_property(
                    information,
                    id_short,
                    value_type,
                    value
                )

    def test_native_scene_and_resource_collections(self):
        scene = self.native_scene(self.document)

        self.assertEqual(
            scene["modelType"],
            "SubmodelElementCollection"
        )

        self.assert_semantic_id(
            scene,
            self.PROFILE_NAMESPACE + "Scene"
        )

        self.assert_native_property(
            scene,
            "GlobalId",
            "xs:anyURI",
            self.scene["globalId"]
        )

        self.assert_native_property(
            scene,
            "Name",
            "xs:string",
            self.scene["name"]
        )

        resources = self.element(
            scene,
            "Resources"
        )

        self.assertEqual(
            resources["modelType"],
            "SubmodelElementCollection"
        )

        self.assertEqual(
            len(resources["value"]),
            2
        )

        for resource in [
            self.geometry,
            self.radiation
        ]:
            with self.subTest(resource=resource["name"]):
                native = self.native_resource(
                    self.document,
                    resource
                )

                self.assertEqual(
                    native["modelType"],
                    "SubmodelElementCollection"
                )

                self.assert_semantic_id(
                    native,
                    self.PROFILE_NAMESPACE + "Resource"
                )

                self.assert_native_property(
                    native,
                    "GlobalId",
                    "xs:anyURI",
                    resource["globalId"]
                )

                self.assert_native_property(
                    native,
                    "Type",
                    "xs:string",
                    resource["type"]
                )

                self.assertEqual(
                    self.element(
                        native,
                        "Versions"
                    )["modelType"],
                    "SubmodelElementCollection"
                )

    def test_native_version_properties_are_correctly_typed(self):
        versions = [
            self.geometry_v1,
            self.geometry_v2,
            self.radiation_v1
        ]

        for version in versions:
            with self.subTest(
                version_id=version["globalId"]
            ):
                native = self.native_version(
                    self.document,
                    version
                )

                self.assertEqual(
                    native["modelType"],
                    "SubmodelElementCollection"
                )

                self.assert_semantic_id(
                    native,
                    self.PROFILE_NAMESPACE + "Version"
                )

                expected = [
                    (
                        "GlobalId",
                        "xs:anyURI",
                        version["globalId"]
                    ),
                    (
                        "Number",
                        "xs:positiveInteger",
                        str(version["number"])
                    ),
                    (
                        "Description",
                        "xs:string",
                        version["description"]
                    ),
                    (
                        "CreatedAt",
                        "xs:dateTime",
                        version["createdAt"]
                    ),
                    (
                        "Sealed",
                        "xs:boolean",
                        "true" if version["sealed"] else "false"
                    )
                ]

                for id_short, value_type, value in expected:
                    self.assert_native_property(
                        native,
                        id_short,
                        value_type,
                        value
                    )

                if version["createdBy"] is None:
                    self.assertNotIn(
                        "CreatedBy",
                        {
                            element["idShort"]
                            for element in native["value"]
                        }
                    )
                else:
                    self.assert_native_property(
                        native,
                        "CreatedBy",
                        "xs:string",
                        version["createdBy"]
                    )

    def test_native_file_entries_use_relative_uri_and_typed_metadata(self):
        entry = self.native_file_entry(
            self.document,
            self.geometry_v1
        )

        self.assertEqual(
            entry["modelType"],
            "SubmodelElementCollection"
        )

        self.assert_semantic_id(
            entry,
            self.PROFILE_NAMESPACE + "FileEntry"
        )

        content = self.element(
            entry,
            "Content"
        )

        self.assertEqual(
            content["modelType"],
            "File"
        )

        self.assertEqual(
            content["contentType"],
            "application/octet-stream"
        )

        self.assertEqual(
            content["value"],
            quote(
                self.geometry_path,
                safe="/-._~"
            )
        )

        self.assert_native_property(
            entry,
            "Role",
            "xs:string",
            "MODEL"
        )

        self.assert_native_property(
            entry,
            "Size",
            "xs:unsignedLong",
            str(len(self.geometry_content))
        )

        self.assert_native_property(
            entry,
            "SHA256",
            "xs:string",
            hashlib.sha256(
                self.geometry_content
            ).hexdigest()
        )

    def test_active_versions_use_complete_native_model_references(self):
        cases = [
            (
                self.geometry,
                self.geometry_v1
            ),
            (
                self.radiation,
                self.radiation_v1
            )
        ]

        for resource, version in cases:
            with self.subTest(
                resource=resource["globalId"]
            ):
                native = self.native_resource(
                    self.document,
                    resource
                )

                active_version = self.element(
                    native,
                    "ActiveVersion"
                )

                self.assertEqual(
                    active_version["modelType"],
                    "ReferenceElement"
                )

                self.assertEqual(
                    active_version["value"],
                    self.version_reference(
                        self.document,
                        resource,
                        version
                    )
                )

    def test_resource_without_active_version_has_empty_reference_element(self):
        resource = self.create_resource(
            self.scene["id"],
            name="Empty resource"
        )

        self.save_project()

        document = self.read_manifest()

        native = self.native_resource(
            document,
            resource
        )

        reference = self.element(
            native,
            "ActiveVersion"
        )

        self.assertEqual(
            reference["modelType"],
            "ReferenceElement"
        )

        self.assertNotIn(
            "value",
            reference
        )

        self.assert_valid_project()

    def test_native_relationship_uses_ordered_model_references(self):
        relationship = self.native_relationship(
            self.document
        )

        self.assertEqual(
            relationship["modelType"],
            "RelationshipElement"
        )

        self.assert_semantic_id(
            relationship,
            self.DEPENDS_ON
        )

        self.assertEqual(
            relationship["first"],
            self.version_reference(
                self.document,
                self.radiation,
                self.radiation_v1
            )
        )

        self.assertEqual(
            relationship["second"],
            self.version_reference(
                self.document,
                self.geometry,
                self.geometry_v1
            )
        )

    # Native metamodel validation

    def test_invalid_native_id_short_is_rejected(self):
        document = copy.deepcopy(
            self.document
        )

        self.submodel(
            document,
            "ProjectInformation"
        )["idShort"] = "Invalid idShort!"

        error = self.assert_rejected_manifest(
            document,
            "AAS_VALIDATION_ERROR"
        )

        issues = error["details"]["issues"]

        self.assertIsInstance(
            issues,
            list
        )

        self.assertTrue(issues)

        for issue in issues:
            self.assertEqual(
                set(issue),
                {
                    "code",
                    "message",
                    "path"
                }
            )

            self.assertEqual(
                issue["code"],
                "AAS_VALIDATION_ERROR"
            )

            self.assertIsInstance(
                issue["message"],
                str
            )

            self.assertTrue(
                issue["message"].strip()
            )

            self.assertTrue(
                issue["path"] is None or
                isinstance(issue["path"], str)
            )

    def test_duplicate_native_id_shorts_are_rejected(self):
        document = copy.deepcopy(
            self.document
        )

        information = self.submodel(
            document,
            "ProjectInformation"
        )

        information["submodelElements"].append(
            copy.deepcopy(
                self.element(information, "Name")
            )
        )

        self.assert_rejected_manifest(
            document,
            "AAS_VALIDATION_ERROR"
        )

    def test_invalid_xsd_property_values_are_rejected(self):
        cases = [
            (
                self.geometry_v1,
                "Number",
                "not-an-integer"
            ),
            (
                self.geometry_v1,
                "Sealed",
                "not-a-boolean"
            ),
            (
                self.geometry_v1,
                "CreatedAt",
                "not-a-date"
            )
        ]

        for version, id_short, value in cases:
            with self.subTest(property=id_short):
                document = copy.deepcopy(
                    self.document
                )

                native = self.native_version(
                    document,
                    version
                )

                self.element(
                    native,
                    id_short
                )["value"] = value

                self.assert_rejected_manifest(
                    document,
                    "AAS_VALIDATION_ERROR"
                )

    # Profile identification

    def test_environment_without_project_shell_is_rejected(self):
        document = copy.deepcopy(
            self.document
        )

        del document["assetAdministrationShells"]

        self.assert_rejected_manifest(
            document,
            "UNSUPPORTED_PROFILE"
        )

    def test_environment_with_multiple_shells_is_rejected(self):
        document = copy.deepcopy(
            self.document
        )

        additional_shell = copy.deepcopy(
            self.shell(document)
        )

        additional_shell["id"] = self.new_global_id()

        additional_shell["idShort"] = "AdditionalShell"

        additional_shell[
            "assetInformation"
        ]["globalAssetId"] = self.new_global_id()

        document["assetAdministrationShells"].append(
            additional_shell
        )

        self.assert_rejected_manifest(
            document,
            "UNSUPPORTED_PROFILE"
        )

    def test_missing_profile_submodel_is_rejected(self):
        for id_short in [
            "ProjectInformation",
            "Scenes",
            "Provenance"
        ]:
            with self.subTest(submodel=id_short):
                document = copy.deepcopy(
                    self.document
                )

                document["submodels"] = [
                    submodel
                    for submodel in document["submodels"]
                    if submodel["idShort"] != id_short
                ]

                self.assert_rejected_manifest(
                    document,
                    "UNSUPPORTED_PROFILE"
                )

    def test_unsupported_profile_version_is_rejected(self):
        document = copy.deepcopy(
            self.document
        )

        information = self.submodel(
            document,
            "ProjectInformation"
        )

        self.element(
            information,
            "ProfileVersion"
        )["value"] = "99.0.0"

        self.assert_rejected_manifest(
            document,
            "UNSUPPORTED_PROFILE"
        )

    def test_profile_submodel_semantic_id_must_match_id_short(self):
        document = copy.deepcopy(
            self.document
        )

        scenes = self.submodel(
            document,
            "Scenes"
        )

        scenes["semanticId"] = self.external_reference(
            "urn:example:unrelated-submodel"
        )

        self.assert_rejected_manifest(
            document,
            "PROFILE_VALIDATION_ERROR"
        )

    # Profile metadata validation

    def test_missing_required_profile_properties_are_rejected(self):
        cases = [
            "Name",
            "Description",
            "CreatedAt",
            "UpdatedAt"
        ]

        for id_short in cases:
            with self.subTest(property=id_short):
                document = copy.deepcopy(
                    self.document
                )

                information = self.submodel(
                    document,
                    "ProjectInformation"
                )

                information["submodelElements"] = [
                    element
                    for element in information["submodelElements"]
                    if element["idShort"] != id_short
                ]

                self.assert_rejected_manifest(
                    document,
                    "PROFILE_VALIDATION_ERROR"
                )

    def test_valid_xsd_type_incompatible_with_profile_is_rejected(self):
        document = copy.deepcopy(
            self.document
        )

        native = self.native_version(
            document,
            self.geometry_v1
        )

        number = self.element(
            native,
            "Number"
        )

        # A string containing "1" is valid AAS but violates
        # the required xs:positiveInteger profile type.

        number["valueType"] = "xs:string"

        self.assert_rejected_manifest(
            document,
            "PROFILE_VALIDATION_ERROR"
        )

    def test_invalid_profile_metadata_is_rejected(self):
        cases = [
            (
                "Name",
                ""
            ),
            (
                "UpdatedAt",
                "2000-01-01T00:00:00Z"
            )
        ]

        for id_short, value in cases:
            with self.subTest(property=id_short):
                document = copy.deepcopy(
                    self.document
                )

                information = self.submodel(
                    document,
                    "ProjectInformation"
                )

                self.element(
                    information,
                    id_short
                )["value"] = value

                self.assert_rejected_manifest(
                    document,
                    "PROFILE_VALIDATION_ERROR"
                )

    def test_invalid_resource_type_in_manifest_is_rejected(self):
        document = copy.deepcopy(
            self.document
        )

        resource = self.native_resource(
            document,
            self.geometry
        )

        self.element(
            resource,
            "Type"
        )["value"] = "invalid-resource-type"

        self.assert_rejected_manifest(
            document,
            "PROFILE_VALIDATION_ERROR"
        )

    # Persistent identifier consistency

    def test_shell_and_asset_identifiers_must_be_distinct(self):
        document = copy.deepcopy(
            self.document
        )

        shell = self.shell(document)

        shell[
            "assetInformation"
        ]["globalAssetId"] = shell["id"]

        self.assert_rejected_manifest(
            document,
            "PROFILE_VALIDATION_ERROR"
        )

    def test_managed_global_id_must_match_native_id_short(self):
        document = copy.deepcopy(
            self.document
        )

        scene = self.native_scene(document)

        self.element(
            scene,
            "GlobalId"
        )["value"] = self.new_global_id()

        self.assert_rejected_manifest(
            document,
            "PROFILE_VALIDATION_ERROR"
        )

    def test_duplicate_persistent_identifiers_across_entity_types(self):
        document = copy.deepcopy(
            self.document
        )

        scene = self.native_scene(document)

        # The scene remains internally consistent, but now shares
        # its persistent identifier with the project shell.

        scene["idShort"] = self.native_id_short(
            "Scene_",
            self.project["aasId"]
        )

        self.element(
            scene,
            "GlobalId"
        )["value"] = self.project["aasId"]

        self.assert_rejected_manifest(
            document,
            "PROFILE_VALIDATION_ERROR"
        )

    # Version structure validation

    def test_version_numbers_must_be_unique_and_consecutive(self):
        for number in ["1", "3", "42"]:
            with self.subTest(number=number):
                document = copy.deepcopy(
                    self.document
                )

                version = self.native_version(
                    document,
                    self.geometry_v2
                )

                self.element(
                    version,
                    "Number"
                )["value"] = number

                self.assert_rejected_manifest(
                    document,
                    "PROFILE_VALIDATION_ERROR"
                )

    def test_version_must_contain_at_least_one_file(self):
        document = copy.deepcopy(
            self.document
        )

        version = self.native_version(
            document,
            self.geometry_v2
        )

        files = self.element(
            version,
            "Files"
        )

        del files["value"]

        self.assert_rejected_manifest(
            document,
            "PROFILE_VALIDATION_ERROR"
        )

    def test_file_entry_numbering_must_be_consecutive(self):
        document = copy.deepcopy(
            self.document
        )

        entry = self.native_file_entry(
            document,
            self.geometry_v2
        )

        entry["idShort"] = "File_2"

        self.assert_rejected_manifest(
            document,
            "PROFILE_VALIDATION_ERROR"
        )

    # File metadata validation

    def test_invalid_sha256_values_are_rejected(self):
        invalid_digests = [
            "",
            "a" * 63,
            "a" * 65,
            "A" * 64,
            "g" * 64
        ]

        for digest in invalid_digests:
            with self.subTest(digest=digest):
                document = copy.deepcopy(
                    self.document
                )

                entry = self.native_file_entry(
                    document,
                    self.geometry_v2
                )

                self.element(
                    entry,
                    "SHA256"
                )["value"] = digest

                self.assert_rejected_manifest(
                    document,
                    "PROFILE_VALIDATION_ERROR"
                )

    def test_duplicate_file_paths_in_native_version_are_rejected(self):
        document = copy.deepcopy(
            self.document
        )

        version = self.native_version(
            document,
            self.geometry_v2
        )

        files = self.element(
            version,
            "Files"
        )

        duplicate = copy.deepcopy(
            files["value"][0]
        )

        duplicate["idShort"] = "File_2"

        files["value"].append(
            duplicate
        )

        self.assert_rejected_manifest(
            document,
            "PROFILE_VALIDATION_ERROR"
        )

    def test_native_file_metadata_conflicts_are_rejected(self):
        document = copy.deepcopy(
            self.document
        )

        first_entry = self.native_file_entry(
            document,
            self.geometry_v1
        )

        second_entry = self.native_file_entry(
            document,
            self.geometry_v2
        )

        # Both versions now reference the same path while retaining
        # different registered digests and sizes.

        self.element(
            second_entry,
            "Content"
        )["value"] = self.element(
            first_entry,
            "Content"
        )["value"]

        self.assert_rejected_manifest(
            document,
            "FILE_VERSION_CONFLICT"
        )

    def test_invalid_encoded_file_paths_are_rejected(self):
        invalid_paths = [
            "../outside.ifc",
            "%2E%2E/outside.ifc",
            "geometry/%2e%2e/model.ifc",
            "geometry%2Fmodel.ifc",
            "geometry%5Cmodel.ifc",
            "geometry/model%00.ifc",
            "/absolute/model.ifc",
            "https://example.org/model.ifc"
        ]

        for path in invalid_paths:
            with self.subTest(path=path):
                document = copy.deepcopy(
                    self.document
                )

                entry = self.native_file_entry(
                    document,
                    self.geometry_v2
                )

                self.element(
                    entry,
                    "Content"
                )["value"] = path

                self.assert_rejected_manifest(
                    document,
                    "INVALID_FILE_PATH"
                )

    def test_native_file_cannot_reference_manifest_itself(self):
        document = copy.deepcopy(
            self.document
        )

        entry = self.native_file_entry(
            document,
            self.geometry_v2
        )

        # assert_rejected_manifest loads this exact destination.

        self.element(
            entry,
            "Content"
        )["value"] = "invalid.aas.json"

        self.assert_rejected_manifest(
            document,
            "INVALID_FILE_PATH"
        )

    # Native submodel references

    def test_missing_required_submodel_reference_is_rejected(self):
        document = copy.deepcopy(
            self.document
        )

        scenes = self.submodel(
            document,
            "Scenes"
        )

        shell = self.shell(document)

        shell["submodels"] = [
            reference
            for reference in shell["submodels"]
            if reference["keys"][0]["value"] != scenes["id"]
        ]

        self.assert_rejected_manifest(
            document,
            "INVALID_REFERENCE"
        )

    def test_dangling_submodel_reference_is_rejected(self):
        document = copy.deepcopy(
            self.document
        )

        self.shell(document)["submodels"].append({
            "type": "ModelReference",
            "keys": [
                {
                    "type": "Submodel",
                    "value": self.new_global_id()
                }
            ]
        })

        self.assert_rejected_manifest(
            document,
            "INVALID_REFERENCE"
        )

    # Active version reference validation

    def test_dangling_active_version_reference_is_rejected(self):
        document = copy.deepcopy(
            self.document
        )

        resource = self.native_resource(
            document,
            self.geometry
        )

        reference = self.element(
            resource,
            "ActiveVersion"
        )["value"]

        reference["keys"][-1]["value"] = self.native_id_short(
            "Version_",
            self.new_global_id()
        )

        self.assert_rejected_manifest(
            document,
            "INVALID_REFERENCE"
        )

    def test_incomplete_active_version_reference_is_rejected(self):
        document = copy.deepcopy(
            self.document
        )

        resource = self.native_resource(
            document,
            self.geometry
        )

        reference = self.element(
            resource,
            "ActiveVersion"
        )["value"]

        reference["keys"].pop()

        self.assert_rejected_manifest(
            document,
            "INVALID_REFERENCE"
        )

    def test_active_version_must_belong_to_its_resource(self):
        document = copy.deepcopy(
            self.document
        )

        resource = self.native_resource(
            document,
            self.geometry
        )

        self.element(
            resource,
            "ActiveVersion"
        )["value"] = self.version_reference(
            document,
            self.radiation,
            self.radiation_v1
        )

        self.assert_rejected_manifest(
            document,
            "INVALID_REFERENCE"
        )

    def test_active_version_must_be_sealed(self):
        document = copy.deepcopy(
            self.document
        )

        resource = self.native_resource(
            document,
            self.geometry
        )

        self.element(
            resource,
            "ActiveVersion"
        )["value"] = self.version_reference(
            document,
            self.geometry,
            self.geometry_v2
        )

        self.assert_rejected_manifest(
            document,
            "PROFILE_VALIDATION_ERROR"
        )

    # Native relationship validation

    def test_dangling_relationship_endpoints_are_rejected(self):
        for endpoint in ["first", "second"]:
            with self.subTest(endpoint=endpoint):
                document = copy.deepcopy(
                    self.document
                )

                relationship = self.native_relationship(
                    document
                )

                relationship[
                    endpoint
                ]["keys"][-1]["value"] = self.native_id_short(
                    "Version_",
                    self.new_global_id()
                )

                self.assert_rejected_manifest(
                    document,
                    "INVALID_REFERENCE"
                )

    def test_reflexive_native_relationship_is_rejected(self):
        document = copy.deepcopy(
            self.document
        )

        relationship = self.native_relationship(
            document
        )

        relationship["second"] = copy.deepcopy(
            relationship["first"]
        )

        self.assert_rejected_manifest(
            document,
            "INVALID_RELATION"
        )

    def test_native_relationship_target_must_be_sealed(self):
        document = copy.deepcopy(
            self.document
        )

        relationship = self.native_relationship(
            document
        )

        relationship["second"] = self.version_reference(
            document,
            self.geometry,
            self.geometry_v2
        )

        self.assert_rejected_manifest(
            document,
            "DEPENDENCY_NOT_SEALED"
        )

    def test_duplicate_native_relationships_are_rejected(self):
        document = copy.deepcopy(
            self.document
        )

        duplicate = copy.deepcopy(
            self.native_relationship(document)
        )

        duplicate["idShort"] = self.native_id_short(
            "Relationship_",
            self.new_global_id()
        )

        self.native_relationships(
            document
        ).append(
            duplicate
        )

        self.assert_rejected_manifest(
            document,
            "DUPLICATE_RELATION"
        )

    # Provenance cycle detection

    def test_native_provenance_cycles_are_rejected(self):
        # Both versions are already sealed. This bypasses the
        # creation constraints of the business API and exercises
        # the actual graph validation during manifest loading.

        for relationship_type in [
            self.DEPENDS_ON,
            self.REVISION_OF
        ]:
            with self.subTest(
                relationship_type=relationship_type
            ):
                document = copy.deepcopy(
                    self.document
                )

                existing = self.native_relationship(
                    document
                )

                reverse = {
                    "modelType": "RelationshipElement",
                    "idShort": self.native_id_short(
                        "Relationship_",
                        self.new_global_id()
                    ),
                    "semanticId": self.external_reference(
                        relationship_type
                    ),
                    "first": copy.deepcopy(
                        existing["second"]
                    ),
                    "second": copy.deepcopy(
                        existing["first"]
                    )
                }

                self.native_relationships(
                    document
                ).append(
                    reverse
                )

                self.assert_rejected_manifest(
                    document,
                    "PROVENANCE_CYCLE"
                )

    def test_transitive_native_provenance_cycle_is_rejected(self):
        # Construct a valid three-version dependency chain first:
        # mission -> radiation -> geometry

        mission_resource = self.create_resource(
            self.scene["id"],
            name="Mission record",
            resource_type="RECORD"
        )

        mission = self.register_version(
            mission_resource,
            "mission/record.json",
            b'{"mission":"test"}'
        )

        self.create_relationship(
            mission["id"],
            self.radiation_v1["id"]
        )

        self.activate_version(
            mission["id"]
        )

        self.save_project()

        document = self.read_manifest()

        scene_id_short = self.native_id_short(
            "Scene_",
            self.scene["globalId"]
        )

        mission_reference = {
            "type": "ModelReference",
            "keys": [
                {
                    "type": "Submodel",
                    "value": self.submodel(
                        document,
                        "Scenes"
                    )["id"]
                },
                *[
                    {
                        "type": "SubmodelElementCollection",
                        "value": value
                    }
                    for value in [
                        scene_id_short,
                        "Resources",
                        self.native_id_short(
                            "Resource_",
                            mission_resource["globalId"]
                        ),
                        "Versions",
                        self.native_id_short(
                            "Version_",
                            mission["globalId"]
                        )
                    ]
                ]
            ]
        }

        # Introduce geometry -> mission, closing the cycle.

        self.native_relationships(
            document
        ).append({
            "modelType": "RelationshipElement",
            "idShort": self.native_id_short(
                "Relationship_",
                self.new_global_id()
            ),
            "semanticId": self.external_reference(
                self.DEPENDS_ON
            ),
            "first": self.version_reference(
                document,
                self.geometry,
                self.geometry_v1
            ),
            "second": mission_reference
        })

        self.assert_rejected_manifest(
            document,
            "PROVENANCE_CYCLE"
        )

    # Reserved profile semantics

    def test_reserved_semantic_identifier_cannot_be_used_by_unmanaged_element(self):
        document = copy.deepcopy(
            self.document
        )

        information = self.submodel(
            document,
            "ProjectInformation"
        )

        additional = self.property_element(
            "AdditionalProperty",
            "xs:string",
            "Unmanaged content"
        )

        additional["semanticId"] = self.external_reference(
            self.PROFILE_NAMESPACE + "Scene"
        )

        information["submodelElements"].append(
            additional
        )

        self.assert_rejected_manifest(
            document,
            "PROFILE_VALIDATION_ERROR"
        )

    # Native extension preservation

    def test_additional_native_content_survives_business_mutations(self):
        document = copy.deepcopy(
            self.document
        )

        additional_property = self.property_element(
            "ExternalProjectReference",
            "xs:string",
            "DORADO-EXTERNAL-42"
        )

        additional_property["semanticId"] = self.external_reference(
            "urn:example:metadata:projectReference"
        )

        additional_collection = {
            "modelType": "SubmodelElementCollection",
            "idShort": "AdditionalMetadata",
            "value": [
                self.property_element(
                    "Organisation",
                    "xs:string",
                    "Research institute"
                ),
                self.property_element(
                    "Revision",
                    "xs:integer",
                    "42"
                )
            ]
        }

        additional_submodel = {
            "modelType": "Submodel",
            "id": self.new_global_id(),
            "idShort": "ExternalMetadata",
            "kind": "Instance",
            "semanticId": self.external_reference(
                "urn:example:submodel:externalMetadata"
            ),
            "submodelElements": [
                self.property_element(
                    "ExternalIdentifier",
                    "xs:string",
                    "EXTERNAL-001"
                )
            ]
        }

        information = self.submodel(
            document,
            "ProjectInformation"
        )

        information["submodelElements"].append(
            additional_property
        )

        native_resource = self.native_resource(
            document,
            self.geometry
        )

        native_resource["value"].append(
            additional_collection
        )

        native_description = [
            {
                "language": "en",
                "text": "Native AAS description"
            },
            {
                "language": "fr",
                "text": "Description native AAS"
            }
        ]

        native_resource["description"] = native_description

        document["submodels"].append(
            additional_submodel
        )

        additional_reference = {
            "type": "ModelReference",
            "keys": [
                {
                    "type": "Submodel",
                    "value": additional_submodel["id"]
                }
            ]
        }

        self.shell(document)["submodels"].append(
            additional_reference
        )

        destination = self.root / "extended.aas.json"

        self.write_manifest(
            document,
            path=destination
        )

        self.load_project(
            path=destination
        )

        self.assert_valid_project()

        self.assertEqual(
            len(self.call("sceneGetAll")),
            1
        )

        self.assertEqual(
            len(self.call("resourceGetAll")),
            2
        )

        restored_geometry = next(
            resource
            for resource in self.call("resourceGetAll")
            if resource["globalId"] == self.geometry["globalId"]
        )

        restored_scene = self.call(
            "sceneGetAll"
        )[0]

        self.call(
            "projectUpdate",
            name="Updated project"
        )

        self.call(
            "sceneUpdate",
            id=restored_scene["id"],
            name="Updated scene"
        )

        self.call(
            "resourceUpdate",
            id=restored_geometry["id"],
            description="Updated business description"
        )

        self.save_project(
            path=destination
        )

        restored_document = self.read_manifest(
            path=destination
        )

        restored_information = self.submodel(
            restored_document,
            "ProjectInformation"
        )

        self.assertEqual(
            self.element(
                restored_information,
                "ExternalProjectReference"
            ),
            additional_property
        )

        restored_native_resource = self.native_resource(
            restored_document,
            self.geometry
        )

        self.assertEqual(
            self.element(
                restored_native_resource,
                "AdditionalMetadata"
            ),
            additional_collection
        )

        self.assertEqual(
            restored_native_resource["description"],
            native_description
        )

        self.assertEqual(
            self.element(
                restored_native_resource,
                "Description"
            )["value"],
            "Updated business description"
        )

        self.assertEqual(
            self.submodel(
                restored_document,
                "ExternalMetadata"
            ),
            additional_submodel
        )

        self.assertIn(
            additional_reference,
            self.shell(restored_document)["submodels"]
        )

        self.assert_valid_project()

        self.restart_session()

        self.load_project(
            path=destination
        )

        self.assert_valid_project()

        self.assertTrue(
            self.call("resourceVerifyAll")["valid"]
        )


if __name__ == "__main__":
    unittest.main()