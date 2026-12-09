import ctypes
import hashlib
import os
import statistics
import subprocess
import time
import unittest

from cli_test_utils import CliSession, CliTestCase


class PerformanceTests(CliTestCase):

    LARGE_PROFILE = (
        os.environ.get(
            "AAS_CLI_PERFORMANCE_LARGE",
            "0"
        ) == "1"
    )

    SCENE_COUNT = 12 if LARGE_PROFILE else 4
    RESOURCES_PER_SCENE = 10 if LARGE_PROFILE else 5
    VERSIONS_PER_RESOURCE = 3 if LARGE_PROFILE else 2
    QUERY_REPETITIONS = 10 if LARGE_PROFILE else 5
    FILE_SIZE_MIB = 256 if LARGE_PROFILE else 32

    MIB = 1024 * 1024
    REQUEST_TIMEOUT = 120

    DEPENDS_ON = "urn:aas-cli:relation:dependsOn"
    REVISION_OF = "http://www.w3.org/ns/prov#wasRevisionOf"

    # Performance session configuration

    def new_session(self):
        session = super().new_session()

        session.TIMEOUT = self.REQUEST_TIMEOUT

        return session

    # Measurement helpers

    @staticmethod
    def report(message):
        print(
            f"\n[PERFORMANCE] {message}",
            flush=True
        )

    def report_profile(self):
        profile = (
            "extended"
            if self.LARGE_PROFILE
            else "standard"
        )

        self.report(
            f"Profile: {profile}"
        )

    def report_timings(self, label, durations):
        median = statistics.median(
            durations
        )

        minimum = min(durations)
        maximum = max(durations)

        self.report(
            f"{label}: "
            f"median={median * 1000:.3f} ms, "
            f"min={minimum * 1000:.3f} ms, "
            f"max={maximum * 1000:.3f} ms, "
            f"samples={len(durations)}"
        )

        return median

    def measure(self, label, operation, repetitions=1):
        durations = []

        result = None

        for _ in range(repetitions):
            start = time.perf_counter()

            result = operation()

            durations.append(
                time.perf_counter() - start
            )

        median = self.report_timings(
            label,
            durations
        )

        return result, median

    def measure_command(
        self,
        label,
        command,
        repetitions=None,
        **params
    ):
        return self.measure(
            label,
            lambda: self.call(command, **params),
            repetitions=(
                self.QUERY_REPETITIONS
                if repetitions is None
                else repetitions
            )
        )

    # Process memory measurement

    @staticmethod
    def get_windows_rss(pid):
        from ctypes import wintypes

        class ProcessMemoryCounters(ctypes.Structure):

            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t)
            ]

        kernel32 = ctypes.WinDLL(
            "kernel32",
            use_last_error=True
        )

        psapi = ctypes.WinDLL(
            "psapi",
            use_last_error=True
        )

        open_process = kernel32.OpenProcess

        open_process.argtypes = [
            wintypes.DWORD,
            wintypes.BOOL,
            wintypes.DWORD
        ]

        open_process.restype = wintypes.HANDLE

        close_handle = kernel32.CloseHandle

        close_handle.argtypes = [
            wintypes.HANDLE
        ]

        close_handle.restype = wintypes.BOOL

        get_memory_info = psapi.GetProcessMemoryInfo

        get_memory_info.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(ProcessMemoryCounters),
            wintypes.DWORD
        ]

        get_memory_info.restype = wintypes.BOOL

        process_query_information = 0x0400
        process_vm_read = 0x0010

        handle = open_process(
            process_query_information | process_vm_read,
            False,
            pid
        )

        if not handle:
            return None

        try:
            counters = ProcessMemoryCounters()

            counters.cb = ctypes.sizeof(
                counters
            )

            success = get_memory_info(
                handle,
                ctypes.byref(counters),
                counters.cb
            )

            if not success:
                return None

            return int(
                counters.WorkingSetSize
            )

        finally:
            close_handle(handle)

    @staticmethod
    def get_posix_rss(pid):
        result = subprocess.run(
            [
                "ps",
                "-o",
                "rss=",
                "-p",
                str(pid)
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=5
        )

        value = result.stdout.strip()

        if not value:
            return None

        # The ps RSS field is expressed in KiB.

        return int(value) * 1024

    def get_process_rss(self, session=None):
        if session is None:
            session = self.cli

        if not session.is_running():
            return None

        pid = session.process.pid

        try:
            if os.name == "nt":
                return self.get_windows_rss(pid)

            if os.name == "posix":
                return self.get_posix_rss(pid)

        except (
            OSError,
            ValueError,
            AttributeError,
            subprocess.SubprocessError
        ):
            return None

        return None

    def report_memory(self, label, session=None):
        rss = self.get_process_rss(
            session
        )

        if rss is None:
            self.report(
                f"{label}: memory measurement unavailable"
            )

            return None

        self.report(
            f"{label}: RSS={rss / self.MIB:.3f} MiB"
        )

        return rss

    def report_memory_delta(self, label, before, after):
        if before is None or after is None:
            return

        self.report(
            f"{label}: "
            f"RSS delta={(after - before) / self.MIB:+.3f} MiB"
        )

    # Startup benchmark

    def test_startup_performance(self):
        self.report_profile()

        durations = []
        memory_samples = []

        for _ in range(self.QUERY_REPETITIONS):
            start = time.perf_counter()

            with CliSession(self.executable) as session:
                session.TIMEOUT = self.REQUEST_TIMEOUT

                response = session.request(
                    "getCapabilities"
                )

                elapsed = (
                    time.perf_counter() - start
                )

                self.assertIs(
                    response["ok"],
                    True
                )

                self.assertEqual(
                    response["result"]["name"],
                    "aas-cli"
                )

                durations.append(
                    elapsed
                )

                rss = self.get_process_rss(
                    session
                )

                if rss is not None:
                    memory_samples.append(rss)

                response = session.request(
                    "exit"
                )

                self.assertIs(
                    response["ok"],
                    True
                )

                self.assertEqual(
                    response["result"],
                    {}
                )

                self.assertEqual(
                    session.wait(),
                    0
                )

        self.report_timings(
            "Process startup and first JSONL response",
            durations
        )

        if memory_samples:
            self.report(
                "Startup RSS: "
                f"median={statistics.median(memory_samples) / self.MIB:.3f} MiB, "
                f"min={min(memory_samples) / self.MIB:.3f} MiB, "
                f"max={max(memory_samples) / self.MIB:.3f} MiB"
            )
        else:
            self.report(
                "Startup RSS: memory measurement unavailable"
            )

    # Large project construction

    def build_project(self):
        project = self.create_project(
            name="Performance benchmark project",
            description="Synthetic large-scale AAS project"
        )

        scenes = []
        resources = []
        versions = {}
        relationships = []

        for scene_index in range(self.SCENE_COUNT):
            scene = self.create_scene(
                name=f"Scene {scene_index + 1}"
            )

            scenes.append(scene)

            for resource_index in range(
                self.RESOURCES_PER_SCENE
            ):
                resource = self.create_resource(
                    scene["id"],
                    name=(
                        f"Resource {scene_index + 1}"
                        f"-{resource_index + 1}"
                    ),
                    resource_type="PERFORMANCE_ARTIFACT"
                )

                resources.append(
                    resource
                )

        # Build every generation in dependency order.
        #
        # Operational edges connect successive resources
        # within the same generation.
        #
        # Historical edges connect successive generations
        # of the same resource.

        for number in range(
            1,
            self.VERSIONS_PER_RESOURCE + 1
        ):
            for index, resource in enumerate(resources):
                path = (
                    f"artifacts/resource-{index + 1}"
                    f"/version-{number}.bin"
                )

                content = (
                    f"Resource {index + 1}, "
                    f"version {number}\n"
                ).encode("utf-8")

                self.write_file(
                    path,
                    content
                )

                version = self.create_version(
                    resource["id"],
                    [
                        self.file_input(
                            path,
                            role="DATA"
                        )
                    ]
                )

                self.assertEqual(
                    version["number"],
                    number
                )

                if index > 0:
                    dependency = versions[
                        (index - 1, number)
                    ]

                    relationship = self.create_relationship(
                        version["id"],
                        dependency["id"],
                        self.DEPENDS_ON
                    )

                    relationships.append(
                        relationship
                    )

                if number > 1:
                    previous = versions[
                        (index, number - 1)
                    ]

                    relationship = self.create_relationship(
                        version["id"],
                        previous["id"],
                        self.REVISION_OF
                    )

                    relationships.append(
                        relationship
                    )

                activated = self.activate_version(
                    version["id"]
                )

                self.assertTrue(
                    activated["sealed"]
                )

                self.assertTrue(
                    activated["active"]
                )

                versions[
                    (index, number)
                ] = activated

        return {
            "project": project,
            "scenes": scenes,
            "resources": resources,
            "versions": versions,
            "relationships": relationships
        }

    # Project identifier resolution

    def resolve_loaded_project(self, fixture):
        scenes = self.call(
            "sceneGetAll"
        )

        resources = self.call(
            "resourceGetAll"
        )

        relationships = self.call(
            "relationshipGetAll"
        )

        scene_index = {
            scene["globalId"]: scene
            for scene in scenes
        }

        resource_index = {
            resource["globalId"]: resource
            for resource in resources
        }

        relationship_index = {
            relationship["globalId"]: relationship
            for relationship in relationships
        }

        self.assertEqual(
            len(scenes),
            len(fixture["scenes"])
        )

        self.assertEqual(
            len(resources),
            len(fixture["resources"])
        )

        self.assertEqual(
            len(relationships),
            len(fixture["relationships"])
        )

        restored_scenes = [
            scene_index[scene["globalId"]]
            for scene in fixture["scenes"]
        ]

        restored_resources = [
            resource_index[resource["globalId"]]
            for resource in fixture["resources"]
        ]

        version_index = {}

        for resource in restored_resources:
            resource_versions = self.call(
                "versionGetAll",
                resourceId=resource["id"]
            )

            self.assertEqual(
                len(resource_versions),
                self.VERSIONS_PER_RESOURCE
            )

            for version in resource_versions:
                version_index[
                    version["globalId"]
                ] = version

        self.assertEqual(
            len(version_index),
            len(fixture["versions"])
        )

        restored_versions = {
            key: version_index[version["globalId"]]
            for key, version in fixture["versions"].items()
        }

        restored_relationships = [
            relationship_index[
                relationship["globalId"]
            ]
            for relationship in fixture["relationships"]
        ]

        return {
            "project": self.call("projectGet"),
            "scenes": restored_scenes,
            "resources": restored_resources,
            "versions": restored_versions,
            "relationships": restored_relationships
        }

    # Project scalability benchmark

    def test_project_scalability(self):
        self.report_profile()

        expected_resources = (
            self.SCENE_COUNT *
            self.RESOURCES_PER_SCENE
        )

        expected_versions = (
            expected_resources *
            self.VERSIONS_PER_RESOURCE
        )

        expected_relationships = (
            (expected_resources - 1) *
            self.VERSIONS_PER_RESOURCE +
            expected_resources *
            (self.VERSIONS_PER_RESOURCE - 1)
        )

        self.report(
            f"Project dimensions: "
            f"scenes={self.SCENE_COUNT}, "
            f"resources={expected_resources}, "
            f"versions={expected_versions}, "
            f"relationships={expected_relationships}"
        )

        # Establish a responsive process before measuring memory.

        self.call(
            "getCapabilities"
        )

        initial_rss = self.report_memory(
            "Empty session"
        )

        fixture, _ = self.measure(
            "Project construction",
            self.build_project
        )

        self.assertEqual(
            len(fixture["scenes"]),
            self.SCENE_COUNT
        )

        self.assertEqual(
            len(fixture["resources"]),
            expected_resources
        )

        self.assertEqual(
            len(fixture["versions"]),
            expected_versions
        )

        self.assertEqual(
            len(fixture["relationships"]),
            expected_relationships
        )

        constructed_rss = self.report_memory(
            "Constructed project"
        )

        self.report_memory_delta(
            "Project construction",
            initial_rss,
            constructed_rss
        )

        self.assert_valid_project()

        self.assertEqual(
            self.call("provenanceGetOutdated"),
            []
        )

        # Initial save benchmark

        saved, _ = self.measure(
            "Initial manifest save",
            self.save_project
        )

        self.assertFalse(
            saved["dirty"]
        )

        self.assertTrue(
            self.manifest.is_file()
        )

        manifest_size = self.manifest.stat().st_size

        self.report(
            f"Manifest size: "
            f"{manifest_size} bytes "
            f"({manifest_size / self.MIB:.3f} MiB)"
        )

        # Repeated save benchmark

        saved, _ = self.measure(
            "Repeated manifest save",
            self.save_project,
            repetitions=self.QUERY_REPETITIONS
        )

        self.assertFalse(
            saved["dirty"]
        )

        self.report_memory(
            "Project after repeated saves"
        )

        self.assertEqual(
            list(self.root.glob(".aas-cli-*.tmp")),
            []
        )

        # Load benchmark using independent processes.
        #
        # Process startup is excluded from the load measurement.

        load_durations = []
        load_memory_samples = []
        load_memory_deltas = []

        for _ in range(self.QUERY_REPETITIONS):
            self.restart_session()

            self.call(
                "getCapabilities"
            )

            before_load_rss = self.get_process_rss()

            start = time.perf_counter()

            loaded = self.load_project()

            load_durations.append(
                time.perf_counter() - start
            )

            self.assertEqual(
                loaded["aasId"],
                saved["aasId"]
            )

            self.assertEqual(
                loaded["globalAssetId"],
                saved["globalAssetId"]
            )

            self.assertFalse(
                loaded["dirty"]
            )

            after_load_rss = self.get_process_rss()

            if after_load_rss is not None:
                load_memory_samples.append(
                    after_load_rss
                )

            if (
                before_load_rss is not None and
                after_load_rss is not None
            ):
                load_memory_deltas.append(
                    after_load_rss - before_load_rss
                )

        self.report_timings(
            "Manifest load",
            load_durations
        )

        if load_memory_samples:
            self.report(
                "Loaded project RSS: "
                f"median={statistics.median(load_memory_samples) / self.MIB:.3f} MiB"
            )
        else:
            self.report(
                "Loaded project RSS: memory measurement unavailable"
            )

        if load_memory_deltas:
            self.report(
                "Manifest load RSS delta: "
                f"median={statistics.median(load_memory_deltas) / self.MIB:+.3f} MiB"
            )

        # Resolve all entities using their persistent identifiers.

        fixture = self.resolve_loaded_project(
            fixture
        )

        previous_project = self.call(
            "projectGet"
        )

        # Scene retrieval benchmark

        scenes, _ = self.measure_command(
            "sceneGetAll",
            "sceneGetAll"
        )

        self.assertEqual(
            len(scenes),
            self.SCENE_COUNT
        )

        self.assertCountEqual(
            [
                scene["id"]
                for scene in scenes
            ],
            [
                scene["id"]
                for scene in fixture["scenes"]
            ]
        )

        # Resource retrieval benchmark

        resources, _ = self.measure_command(
            "resourceGetAll",
            "resourceGetAll"
        )

        self.assertEqual(
            len(resources),
            expected_resources
        )

        self.assertCountEqual(
            [
                resource["id"]
                for resource in resources
            ],
            [
                resource["id"]
                for resource in fixture["resources"]
            ]
        )

        first_scene = fixture["scenes"][0]

        filtered_resources, _ = self.measure_command(
            "resourceGetAll with scene filter",
            "resourceGetAll",
            sceneId=first_scene["id"]
        )

        self.assertEqual(
            len(filtered_resources),
            self.RESOURCES_PER_SCENE
        )

        self.assertTrue(
            all(
                resource["sceneId"] == first_scene["id"]
                for resource in filtered_resources
            )
        )

        # Version and relationship retrieval benchmarks

        first_resource = fixture["resources"][0]

        versions, _ = self.measure_command(
            "versionGetAll",
            "versionGetAll",
            resourceId=first_resource["id"]
        )

        self.assertEqual(
            [
                version["number"]
                for version in versions
            ],
            list(
                range(
                    1,
                    self.VERSIONS_PER_RESOURCE + 1
                )
            )
        )

        relationships, _ = self.measure_command(
            "relationshipGetAll",
            "relationshipGetAll"
        )

        self.assertEqual(
            len(relationships),
            expected_relationships
        )

        # Provenance traversal benchmarks

        latest = fixture["versions"][
            (
                expected_resources - 1,
                self.VERSIONS_PER_RESOURCE
            )
        ]

        oldest = fixture["versions"][
            (0, 1)
        ]

        all_version_ids = {
            version["id"]
            for version in fixture["versions"].values()
        }

        all_relationship_ids = {
            relationship["id"]
            for relationship in fixture["relationships"]
        }

        ancestors, _ = self.measure_command(
            "Recursive provenanceGetAncestors",
            "provenanceGetAncestors",
            id=latest["id"],
            recursive=True
        )

        self.assertEqual(
            ancestors["rootId"],
            latest["id"]
        )

        self.assertCountEqual(
            ancestors["versionIds"],
            all_version_ids - {latest["id"]}
        )

        self.assertCountEqual(
            ancestors["relationshipIds"],
            all_relationship_ids
        )

        descendants, _ = self.measure_command(
            "Recursive provenanceGetDescendants",
            "provenanceGetDescendants",
            id=oldest["id"],
            recursive=True
        )

        self.assertEqual(
            descendants["rootId"],
            oldest["id"]
        )

        self.assertCountEqual(
            descendants["versionIds"],
            all_version_ids - {oldest["id"]}
        )

        self.assertCountEqual(
            descendants["relationshipIds"],
            all_relationship_ids
        )

        direct_ancestors, _ = self.measure_command(
            "Direct provenanceGetAncestors",
            "provenanceGetAncestors",
            id=latest["id"],
            recursive=False
        )

        self.assertCountEqual(
            direct_ancestors["versionIds"],
            [
                fixture["versions"][
                    (
                        expected_resources - 2,
                        self.VERSIONS_PER_RESOURCE
                    )
                ]["id"],
                fixture["versions"][
                    (
                        expected_resources - 1,
                        self.VERSIONS_PER_RESOURCE - 1
                    )
                ]["id"]
            ]
        )

        self.assertEqual(
            len(direct_ancestors["relationshipIds"]),
            2
        )

        # Outdated version calculation on a consistent project

        outdated, _ = self.measure_command(
            "provenanceGetOutdated on consistent project",
            "provenanceGetOutdated"
        )

        self.assertEqual(
            outdated,
            []
        )

        # Structural validation benchmark

        validation, _ = self.measure_command(
            "Native and profile validation",
            "validate",
            repetitions=3
        )

        self.assertEqual(
            validation,
            {
                "valid": True,
                "issues": []
            }
        )

        # Physical verification benchmark

        verification, _ = self.measure_command(
            "resourceVerifyAll",
            "resourceVerifyAll",
            repetitions=3
        )

        self.assertTrue(
            verification["valid"]
        )

        self.assertEqual(
            len(verification["resources"]),
            expected_resources
        )

        verified_version_count = sum(
            len(resource["versions"])
            for resource in verification["resources"]
        )

        self.assertEqual(
            verified_version_count,
            expected_versions
        )

        self.assert_project_unchanged(
            previous_project
        )

        self.report_memory(
            "Project after read-only benchmarks"
        )

        # Introduce one new version at the root of the
        # operational dependency chain.

        previous_root = fixture["versions"][
            (
                0,
                self.VERSIONS_PER_RESOURCE
            )
        ]

        path = "artifacts/root-update.bin"

        self.write_file(
            path,
            b"Updated root resource"
        )

        new_root = self.create_version(
            first_resource["id"],
            [
                self.file_input(
                    path,
                    role="DATA"
                )
            ]
        )

        self.create_relationship(
            new_root["id"],
            previous_root["id"],
            self.REVISION_OF
        )

        self.activate_version(
            new_root["id"]
        )

        self.assertEqual(
            new_root["number"],
            self.VERSIONS_PER_RESOURCE + 1
        )

        # Benchmark obsolescence propagation across the
        # entire operational dependency chain.

        outdated, _ = self.measure_command(
            "provenanceGetOutdated after root update",
            "provenanceGetOutdated"
        )

        self.assertEqual(
            len(outdated),
            expected_resources - 1
        )

        expected_outdated = {
            fixture["versions"][
                (
                    index,
                    self.VERSIONS_PER_RESOURCE
                )
            ]["id"]
            for index in range(
                1,
                expected_resources
            )
        }

        self.assertCountEqual(
            [
                entry["versionId"]
                for entry in outdated
            ],
            expected_outdated
        )

        expected_reason = {
            "dependencyResourceId": first_resource["id"],
            "requiredVersionId": previous_root["id"],
            "activeVersionId": new_root["id"]
        }

        for entry in outdated:
            self.assertEqual(
                entry["reasons"],
                [expected_reason]
            )

        self.report(
            f"Outdated versions after root update: "
            f"{len(outdated)}"
        )

        # Restore the compatible root version.

        self.activate_version(
            previous_root["id"]
        )

        self.assertEqual(
            self.call("provenanceGetOutdated"),
            []
        )

        self.assert_valid_project()

        self.assertTrue(
            self.call("resourceVerifyAll")["valid"]
        )

        self.save_project()

        self.assertFalse(
            self.call("projectGet")["dirty"]
        )

        self.report_memory(
            "Final project"
        )

        self.assert_clean_exit()

    # Large file fixture

    def create_large_file(self, relative_path, size):
        path = self.root / relative_path

        path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        block = (
            bytes(range(256)) *
            (self.MIB // 256)
        )

        digest = hashlib.sha256()

        remaining = size

        # Generate the fixture and reference digest incrementally
        # without allocating the complete file in Python memory.

        with path.open("wb") as stream:
            while remaining > 0:
                count = min(
                    remaining,
                    len(block)
                )

                chunk = block[:count]

                stream.write(
                    chunk
                )

                digest.update(
                    chunk
                )

                remaining -= count

        self.assertEqual(
            path.stat().st_size,
            size
        )

        return digest.hexdigest()

    # SHA-256 benchmark

    def test_large_file_sha256_performance(self):
        self.report_profile()

        self.create_project(
            name="SHA-256 benchmark"
        )

        scene = self.create_scene(
            name="Simulation scene"
        )

        resource = self.create_resource(
            scene["id"],
            name="Large binary artifact",
            resource_type="RADIATION_FIELD"
        )

        path = "radiation/large-field.raw"

        size = (
            self.FILE_SIZE_MIB *
            self.MIB
        )

        expected_sha256 = self.create_large_file(
            path,
            size
        )

        self.report(
            f"SHA-256 fixture: "
            f"{size} bytes "
            f"({self.FILE_SIZE_MIB} MiB)"
        )

        before_registration = self.report_memory(
            "Before large file registration"
        )

        # Registration includes file inspection, hashing,
        # metadata construction and native model mutation.

        version, registration_time = self.measure(
            "Large file registration including SHA-256",
            lambda: self.create_version(
                resource["id"],
                [
                    self.file_input(
                        path,
                        role="VOLUME"
                    )
                ]
            )
        )

        self.assertEqual(
            len(version["files"]),
            1
        )

        file = version["files"][0]

        self.assertEqual(
            file["size"],
            size
        )

        self.assertEqual(
            file["sha256"],
            expected_sha256
        )

        self.assertFalse(
            version["sealed"]
        )

        self.assertFalse(
            version["active"]
        )

        if registration_time > 0:
            throughput = (
                size /
                self.MIB /
                registration_time
            )

            self.report(
                f"Registration throughput: "
                f"{throughput:.3f} MiB/s"
            )

        after_registration = self.report_memory(
            "After large file registration"
        )

        self.report_memory_delta(
            "Large file registration",
            before_registration,
            after_registration
        )

        previous_project = self.call(
            "projectGet"
        )

        # Repeated verification isolates the read-only integrity
        # operation from native model mutation.

        verification, verification_time = self.measure_command(
            "Large file integrity verification",
            "resourceVerify",
            repetitions=3,
            id=resource["id"],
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

        self.assertEqual(
            verification["versions"][0]["files"],
            [
                {
                    "path": path,
                    "status": "VALID",
                    "expectedSize": size,
                    "actualSize": size,
                    "expectedSha256": expected_sha256,
                    "actualSha256": expected_sha256
                }
            ]
        )

        if verification_time > 0:
            throughput = (
                size /
                self.MIB /
                verification_time
            )

            self.report(
                f"Integrity verification throughput: "
                f"{throughput:.3f} MiB/s"
            )

        after_verification = self.report_memory(
            "After repeated large file verification"
        )

        self.report_memory_delta(
            "Repeated large file verification",
            after_registration,
            after_verification
        )

        self.assert_project_unchanged(
            previous_project
        )

        # Activation must perform an additional integrity check.

        activated, activation_time = self.measure(
            "Large file version activation",
            lambda: self.activate_version(
                version["id"]
            )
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

        if activation_time > 0:
            throughput = (
                size /
                self.MIB /
                activation_time
            )

            self.report(
                f"Activation throughput: "
                f"{throughput:.3f} MiB/s"
            )

        self.assert_valid_project()

        # The manifest contains only metadata, independently
        # of the size of the external binary artifact.

        self.save_project()

        manifest_size = self.manifest.stat().st_size

        self.report(
            f"Manifest size for large external file: "
            f"{manifest_size} bytes"
        )

        self.report(
            f"External file size: "
            f"{size} bytes"
        )

        self.assertEqual(
            (self.root / path).stat().st_size,
            size
        )

        self.assert_clean_exit()


if __name__ == "__main__":
    unittest.main()