# aas-cli - Build and Testing Guide

## Table of contents

- [1. Requirements](#1-requirements)
- [2. Source code](#2-source-code)
- [3. Dependency management](#3-dependency-management)
- [4. macOS](#4-macos)
- [5. Linux](#5-linux)
- [6. Windows](#6-windows)
- [7. Build configuration](#7-build-configuration)
- [8. Installation](#8-installation)
- [9. Running the application](#9-running-the-application)
- [10. Functional tests](#10-functional-tests)
- [11. Performance benchmarks](#11-performance-benchmarks)
- [12. Troubleshooting](#12-troubleshooting)

## 1. Requirements

### 1.1 Build tools

| Tool | Requirement |
| --- | --- |
| C++ compiler | C++17 support |
| C compiler | Required by native dependencies |
| CMake | 3.21 or newer |
| Git | Required for source and dependency retrieval |
| Ninja | Recommended for single-configuration builds |
| vcpkg | Recommended dependency manager |
| Python | Python 3 for tests and benchmarks |

Supported build environments include:

- Apple Clang on macOS.
- GCC or Clang on Linux.
- Microsoft Visual C++ on Windows.

The application uses C++17 without compiler-specific language extensions.

### 1.2 Libraries

| Dependency | Responsibility |
| --- | --- |
| nlohmann/json | JSON parsing and serialization |
| OpenSSL Crypto | SHA-256 and UUID random byte generation |
| Eclipse AAS Core 3.1 C++ SDK | Native AAS model, serialization and validation |
| Expat | XML processing dependency of the AAS SDK |
| tl-optional | AAS SDK dependency |
| tl-expected | AAS SDK dependency |

The minimum required nlohmann/json version is 3.11.

XML processing dependencies are required by the AAS SDK even though `aas-cli` exposes JSON manifest support only.

### 1.3 Network access

An initial configuration may require network access to:

- Download vcpkg dependencies.
- Retrieve the pinned AAS SDK source code.

The compiled application does not require network access to manage local projects.

## 2. Source code

Clone the repository:

```bash
git clone https://github.com/qmisslin/aas-cli.git
cd aas-cli
```

All subsequent project build and test commands are intended to be executed from the repository root unless otherwise specified.

## 3. Dependency management

### 3.1 vcpkg manifest

The repository includes a vcpkg manifest:

```json
{
    "name": "aas-cli",
    "version": "0.1.0",
    "dependencies": [
        "nlohmann-json",
        "expat",
        "tl-optional",
        "tl-expected",
        "openssl"
    ],
    "builtin-baseline": "91b17dd72add5718332e9a2bf55497e2b126b0a0"
}
```

The baseline pins the dependency registry revision used by manifest mode.

When CMake is configured with the vcpkg toolchain, the required packages are installed automatically.

Manual installation of individual vcpkg packages is not required for the recommended manifest-mode workflow.

### 3.2 AAS SDK

The Eclipse AAS Core 3.1 C++ SDK is retrieved automatically using CMake FetchContent.

Repository:

```text
https://github.com/eclipse-aascw/aas-core3.1-cpp.git
```

Pinned Git commit:

```text
23da0acdfc81ebcac5d9a36887d2d6db2143c484
```

The project links against the static AAS SDK target:

```text
aas_core3_1_static
```

The SDK's own tests are disabled during the application build.

The CMake configuration explicitly sets the SDK targets to C++17 to ensure compatibility with the application's standard-library types.

This is important because compiling the SDK and the application with different C++ standards can produce incompatible optional-type representations.

### 3.3 Alternative dependency managers

The application can also be configured without vcpkg if all required libraries and their CMake package configurations are available.

For example:

```bash
cmake -S . -B build -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_PREFIX_PATH="/path/to/dependencies"
```

Using vcpkg is recommended because it provides a consistent dependency installation workflow across operating systems.

## 4. macOS

### 4.1 Install development tools

Install the Xcode Command Line Tools if they are not already available:

```bash
xcode-select --install
```

Install CMake and Ninja using Homebrew:

```bash
brew install cmake ninja
```

Install Python if necessary:

```bash
brew install python
```

### 4.2 Install vcpkg

If vcpkg is not already installed:

```bash
git clone https://github.com/microsoft/vcpkg.git "$HOME/vcpkg"
"$HOME/vcpkg/bootstrap-vcpkg.sh"
```

Set the vcpkg root:

```bash
export VCPKG_ROOT="$HOME/vcpkg"
```

The same vcpkg installation can be shared by multiple projects.

### 4.3 Configure

From the repository root:

```bash
cmake -S . -B build -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_TOOLCHAIN_FILE="$VCPKG_ROOT/scripts/buildsystems/vcpkg.cmake"
```

For an explicit Apple Silicon build:

```bash
cmake -S . -B build-arm64 -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_OSX_ARCHITECTURES=arm64 \
    -DVCPKG_TARGET_TRIPLET=arm64-osx \
    -DCMAKE_TOOLCHAIN_FILE="$VCPKG_ROOT/scripts/buildsystems/vcpkg.cmake"
```

For an explicit Intel build:

```bash
cmake -S . -B build-x64 -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_OSX_ARCHITECTURES=x86_64 \
    -DVCPKG_TARGET_TRIPLET=x64-osx \
    -DCMAKE_TOOLCHAIN_FILE="$VCPKG_ROOT/scripts/buildsystems/vcpkg.cmake"
```

The compiler architecture and vcpkg target triplet must be compatible.

### 4.4 Build

For the default build directory:

```bash
cmake --build build --parallel 4
```

The number of parallel compilation jobs can be adjusted according to available memory and CPU resources.

### 4.5 Run

```bash
./build/aas-cli
```

### 4.6 Test

```bash
python3 tests/run_all.py ./build/aas-cli
```

For a build located in another directory, adjust the executable path accordingly.

## 5. Linux

### 5.1 Install development tools

On Debian or Ubuntu:

```bash
sudo apt update

sudo apt install \
    build-essential \
    cmake \
    ninja-build \
    git \
    curl \
    zip \
    unzip \
    tar \
    pkg-config \
    python3
```

Other Linux distributions can use their equivalent packages.

Ensure that the installed CMake version satisfies the minimum version requirement.

### 5.2 Install vcpkg

If vcpkg is not already installed:

```bash
git clone https://github.com/microsoft/vcpkg.git "$HOME/vcpkg"
"$HOME/vcpkg/bootstrap-vcpkg.sh"
```

Set the vcpkg root:

```bash
export VCPKG_ROOT="$HOME/vcpkg"
```

### 5.3 Configure

```bash
cmake -S . -B build -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_TOOLCHAIN_FILE="$VCPKG_ROOT/scripts/buildsystems/vcpkg.cmake"
```

For an explicit x86-64 build:

```bash
cmake -S . -B build-x64 -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DVCPKG_TARGET_TRIPLET=x64-linux \
    -DCMAKE_TOOLCHAIN_FILE="$VCPKG_ROOT/scripts/buildsystems/vcpkg.cmake"
```

For a native ARM64 environment, use the corresponding ARM64 Linux triplet.

Cross-compilation requires an appropriate compiler and target configuration.

### 5.4 Build

```bash
cmake --build build --parallel 4
```

### 5.5 Run

```bash
./build/aas-cli
```

### 5.6 Test

```bash
python3 tests/run_all.py ./build/aas-cli
```

## 6. Windows

### 6.1 Install development tools

Install Visual Studio 2022 or Visual Studio Build Tools 2022 with:

- Desktop development with C++ workload.
- MSVC compiler.
- Windows SDK.
- CMake support.

Also install:

- Git.
- Python 3.

Ensure that Git, CMake and Python are available from the selected development shell.

### 6.2 Install vcpkg

Open PowerShell.

If vcpkg is not already installed:

```powershell
git clone https://github.com/microsoft/vcpkg.git "$env:USERPROFILE\vcpkg"

& "$env:USERPROFILE\vcpkg\bootstrap-vcpkg.bat"
```

Set the vcpkg root:

```powershell
$env:VCPKG_ROOT = "$env:USERPROFILE\vcpkg"
```

### 6.3 Configure

Configure the project using the Visual Studio multi-configuration generator:

```powershell
cmake -S . -B build -G "Visual Studio 17 2022" -A x64 `
    "-DCMAKE_TOOLCHAIN_FILE=$env:VCPKG_ROOT/scripts/buildsystems/vcpkg.cmake" `
    "-DVCPKG_TARGET_TRIPLET=x64-windows"
```

The Visual Studio target architecture and vcpkg triplet must match.

Unlike single-configuration generators, Visual Studio selects the build configuration during the compilation step.

### 6.4 Build

```powershell
cmake --build build --config Release --parallel 4
```

### 6.5 Run

```powershell
.\build\Release\aas-cli.exe
```

If dynamic dependencies are used, their runtime DLLs must be available to the executable.

When using the standard vcpkg integration, required runtime DLLs are normally deployed alongside the executable during the build.

### 6.6 Test

```powershell
python tests/run_all.py .\build\Release\aas-cli.exe
```

### 6.7 Alternative Ninja build

Ninja can also be used from a properly configured Visual Studio development shell.

```powershell
cmake -S . -B build-ninja -G Ninja `
    "-DCMAKE_BUILD_TYPE=Release" `
    "-DCMAKE_TOOLCHAIN_FILE=$env:VCPKG_ROOT/scripts/buildsystems/vcpkg.cmake" `
    "-DVCPKG_TARGET_TRIPLET=x64-windows"

cmake --build build-ninja --parallel 4
```

Run:

```powershell
.\build-ninja\aas-cli.exe
```

Test:

```powershell
python tests/run_all.py .\build-ninja\aas-cli.exe
```

## 7. Build configuration

### 7.1 Release build

Release builds are recommended for production use and performance measurements.

For Ninja:

```bash
cmake -S . -B build -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_TOOLCHAIN_FILE="$VCPKG_ROOT/scripts/buildsystems/vcpkg.cmake"

cmake --build build --parallel 4
```

For Visual Studio:

```powershell
cmake --build build --config Release --parallel 4
```

### 7.2 Debug build

Use a separate directory for Debug builds with single-configuration generators:

```bash
cmake -S . -B build-debug -G Ninja \
    -DCMAKE_BUILD_TYPE=Debug \
    -DCMAKE_TOOLCHAIN_FILE="$VCPKG_ROOT/scripts/buildsystems/vcpkg.cmake"

cmake --build build-debug --parallel 4
```

Run:

```bash
./build-debug/aas-cli
```

For Visual Studio:

```powershell
cmake --build build --config Debug --parallel 4
```

Run:

```powershell
.\build\Debug\aas-cli.exe
```

Debug builds can be significantly slower than Release builds, particularly during native AAS validation and repeated graph mutations.

### 7.3 Rebuilding

After updating the source code:

```bash
cmake --build build --parallel 4
```

On Windows with Visual Studio:

```powershell
cmake --build build --config Release --parallel 4
```

CMake automatically regenerates the build configuration when necessary.

### 7.4 Clean configuration

A fresh build directory is recommended after changing:

- Compiler.
- Generator.
- Target architecture.
- vcpkg toolchain.
- vcpkg triplet.
- Major dependency configuration.

For example:

```bash
cmake -S . -B build-clean -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_TOOLCHAIN_FILE="$VCPKG_ROOT/scripts/buildsystems/vcpkg.cmake"

cmake --build build-clean --parallel 4
```

Using a new build directory avoids conflicts with previously cached CMake settings.

### 7.5 Compiler warnings

The project enables:

- `/W4`, `/permissive-` and `/utf-8` with MSVC.
- `-Wall`, `-Wextra` and `-Wpedantic` with other compilers.

The application and AAS SDK targets are configured for C++17.

For supported generators, CMake exports compilation commands for development tools.

## 8. Installation

### 8.1 Unix installation

Install the executable into a user-local prefix:

```bash
cmake --install build --prefix "$HOME/.local"
```

The executable is installed into the configured runtime binary directory, normally:

```text
$HOME/.local/bin/aas-cli
```

Ensure that the installation directory is included in `PATH`:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

Run:

```bash
aas-cli
```

### 8.2 Windows installation

```powershell
cmake --install build --config Release --prefix "$env:USERPROFILE\aas-cli"
```

The executable is normally installed at:

```text
%USERPROFILE%\aas-cli\bin\aas-cli.exe
```

The installation target installs the application executable.

Required shared libraries must also be available in the runtime environment when dynamic dependencies are used.

### 8.3 Installation verification

Send a capability request to the installed executable.

On Unix:

```bash
printf '%s\n' \
    '{"id":"1","command":"getCapabilities","params":{}}' \
    '{"id":"2","command":"exit","params":{}}' |
    aas-cli
```

On Windows:

```powershell
@(
    '{"id":"1","command":"getCapabilities","params":{}}'
    '{"id":"2","command":"exit","params":{}}'
) | & "$env:USERPROFILE\aas-cli\bin\aas-cli.exe"
```

The executable should return two valid JSONL responses and terminate successfully.

## 9. Running the application

### 9.1 Interactive session

Start the executable:

```bash
./build/aas-cli
```

Enter a JSON request followed by a newline:

```json
{"id":"1","command":"getCapabilities","params":{}}
```

Retrieve available commands:

```json
{"id":"2","command":"help","params":{}}
```

Terminate the process:

```json
{"id":"3","command":"exit","params":{}}
```

The application does not display an interactive shell prompt.

It waits for JSONL requests on standard input.

### 9.2 Piped requests

Several sequential requests can be passed through standard input:

```bash
printf '%s\n' \
    '{"id":"1","command":"getCapabilities","params":{}}' \
    '{"id":"2","command":"help","params":{}}' \
    '{"id":"3","command":"exit","params":{}}' |
    ./build/aas-cli
```

On Windows:

```powershell
@(
    '{"id":"1","command":"getCapabilities","params":{}}'
    '{"id":"2","command":"help","params":{}}'
    '{"id":"3","command":"exit","params":{}}'
) | & .\build\Release\aas-cli.exe
```

Closing standard input terminates the process without automatically saving pending project changes.

### 9.3 Programmatic integration

Production clients should start the executable as a persistent child process and communicate through its standard streams.

See [doc.md](doc.md) for the complete protocol, API reference and Python integration example.

## 10. Functional tests

### 10.1 Python dependencies

The automated test suite uses the Python standard library.

No external Python package is currently required.

The repository includes:

```text
tests/requirements.txt
```

This file documents the absence of additional Python dependencies.

### 10.2 Test architecture

Tests interact with the compiled executable through its public JSONL API.

They do not require direct access to the internal C++ classes.

The shared test infrastructure:

- Starts persistent child processes.
- Sends JSONL requests.
- Validates response envelopes.
- Checks request correlation.
- Applies response timeouts.
- Creates isolated temporary project directories.
- Manages process termination and cleanup.
- Provides reusable project, resource, version and relationship helpers.

Tests generate their artifacts in temporary directories rather than modifying repository data.

### 10.3 Run the complete suite

On macOS and Linux:

```bash
python3 tests/run_all.py ./build/aas-cli
```

On Windows with Visual Studio:

```powershell
python tests/run_all.py .\build\Release\aas-cli.exe
```

The runner:

1. Resolves and checks the executable path.
2. Sets the `AAS_CLI_EXECUTABLE` environment variable.
3. Discovers all `test_*.py` modules.
4. Executes the complete suite.
5. Returns a non-zero exit status if tests fail.

Performance benchmarks are excluded by default. Use the `--include-performance` option to include them.

### 10.4 Run an individual test module

On macOS and Linux:

```bash
AAS_CLI_EXECUTABLE="$PWD/build/aas-cli" \
python3 -m unittest discover \
    -s tests \
    -p test_versions.py \
    -v
```

On Windows:

```powershell
$env:AAS_CLI_EXECUTABLE = (Resolve-Path ".\build\Release\aas-cli.exe").Path

python -m unittest discover `
    -s tests `
    -p test_versions.py `
    -v
```

Replace `test_versions.py` with the desired test module.

### 10.5 Test modules

| Module | Responsibility |
| --- | --- |
| test_capabilities.py | Runtime capabilities and command registry |
| test_protocol.py | JSONL framing, validation, correlation and recovery |
| test_session.py | Project sessions, dirty state and termination |
| test_identifiers.py | Persistent and session identifier invariants |
| test_project.py | Project metadata and timestamp propagation |
| test_scenes.py | Scene lifecycle and deletion constraints |
| test_resources.py | Resource management and extensible types |
| test_versions.py | Version numbering, immutability and activation |
| test_files.py | Secure paths, SHA-256 and file version conflicts |
| test_relationships.py | Relationship constraints and provenance sealing |
| test_provenance.py | Graph traversal and operational obsolescence |
| test_validation.py | Native AAS structure and application profile validation |
| test_persistence.py | Save/load consistency and overwrite protection |
| test_robustness.py | Malformed manifests, unsupported formats and error recovery |
| test_integration.py | Complete digital twin artifact lifecycle |
| test_performance.py | Scalability, memory and large-file benchmarks |

### 10.6 End-to-end integration scenario

The integration suite reproduces a complete synthetic decommissioning workflow.

It manages:

- IFC reference geometry.
- GDML simulation geometry.
- Multi-file radiation fields.
- Operator trajectories.
- Dose assessments.
- Independent technical documentation.

The scenario verifies:

- Initial artifact registration.
- Provenance construction and sealing.
- Persistence across process restarts.
- Geometry revision management.
- Transitive obsolescence.
- Physical file integrity failures.
- Failed activation recovery.
- Sequential artifact regeneration.
- Compatibility restoration.
- Historical version preservation.

The external artifacts are synthetic.

The test does not execute scientific simulations, validate IFC or GDML semantics, or require other DORADO tools.

### 10.7 Platform-dependent tests

Some filesystem tests depend on operating system permissions and capabilities.

Tests involving symbolic links, hard links and POSIX file permissions may be skipped when their required conditions cannot be reproduced.

Examples include:

- Windows environments without symbolic link creation permission.
- Filesystems without hard link support.
- Privileged users capable of accessing permission-restricted files.

A reported skip is not equivalent to a successfully verified platform-specific behavior.

### 10.8 Validation scope

The test suite verifies native AAS structure and uses the AAS SDK's metamodel validation.

An independently implemented external AAS validator is not currently part of the automated suite.

Fault injection, exhaustive fuzzing, crash consistency testing and hardware failure simulation are also outside the current automated test scope.

## 11. Performance benchmarks

### 11.1 Objectives

Performance benchmarks provide informative measurements of:

- Process startup.
- Initial capability response.
- Project construction.
- Manifest loading.
- Manifest saving.
- Process memory consumption.
- Scene and resource retrieval.
- Version and relationship retrieval.
- Direct and recursive provenance traversal.
- Operational obsolescence calculation.
- Native and profile validation.
- Global file integrity verification.
- Large-file registration and SHA-256 calculation.
- Large-file verification and activation.

Benchmarks also verify functional correctness of the generated large projects.

### 11.2 Benchmark profiles

The performance suite supports two profiles.

| Parameter | Standard | Extended |
| --- | ---: | ---: |
| Scenes | 4 | 12 |
| Resources per scene | 5 | 10 |
| Total resources | 20 | 120 |
| Versions per resource | 2 | 3 |
| Initial total versions | 40 | 360 |
| Initial total relationships | 58 | 597 |
| Large external file size | 32 MiB | 256 MiB |
| Default query repetitions | 5 | 10 |
| Request timeout | 120 seconds | 120 seconds |

The project scalability benchmark subsequently adds one additional root version and one revision relationship to evaluate obsolescence propagation.

Some operations use a fixed number of repetitions independently of the selected profile.

The extended profile is enabled using:

```text
AAS_CLI_PERFORMANCE_LARGE=1
```

The standard profile is selected by default.

### 11.3 Standard performance benchmarks

On macOS and Linux:

```bash
AAS_CLI_EXECUTABLE="$PWD/build/aas-cli" \
python3 -m unittest discover \
    -s tests \
    -p test_performance.py \
    -v
```

On Windows:

```powershell
$env:AAS_CLI_EXECUTABLE = (Resolve-Path ".\build\Release\aas-cli.exe").Path

python -m unittest discover `
    -s tests `
    -p test_performance.py `
    -v
```

### 11.4 Extended performance benchmarks

On macOS and Linux:

```bash
AAS_CLI_PERFORMANCE_LARGE=1 \
AAS_CLI_EXECUTABLE="$PWD/build/aas-cli" \
python3 -m unittest discover \
    -s tests \
    -p test_performance.py \
    -v
```

On Windows:

```powershell
$env:AAS_CLI_EXECUTABLE = (Resolve-Path ".\build\Release\aas-cli.exe").Path
$env:AAS_CLI_PERFORMANCE_LARGE = "1"

python -m unittest discover `
    -s tests `
    -p test_performance.py `
    -v
```

To restore the standard profile in the current PowerShell session:

```powershell
Remove-Item Env:AAS_CLI_PERFORMANCE_LARGE -ErrorAction SilentlyContinue
```

### 11.5 Complete suite with extended benchmarks

On macOS and Linux:

```bash
AAS_CLI_PERFORMANCE_LARGE=1 \
python3 tests/run_all.py ./build/aas-cli --include-performance
```

On Windows:

```powershell
$env:AAS_CLI_PERFORMANCE_LARGE = "1"

python tests/run_all.py .\build\Release\aas-cli.exe --include-performance
```

### 11.6 Measurement output

Performance measurements are printed with the prefix:

```text
[PERFORMANCE]
```

Timing reports include:

- Median duration.
- Minimum duration.
- Maximum duration.
- Sample count.

File processing reports include throughput expressed in MiB/s.

Memory reports describe the resident memory of the CLI process:

- RSS obtained using `ps` on supported POSIX systems.
- Working set size obtained using Windows process memory APIs.

Memory measurement failures are reported without failing otherwise valid benchmark operations.

### 11.7 Recording benchmark output

On macOS and Linux:

```bash
AAS_CLI_PERFORMANCE_LARGE=1 \
AAS_CLI_EXECUTABLE="$PWD/build/aas-cli" \
python3 -m unittest discover \
    -s tests \
    -p test_performance.py \
    -v 2>&1 | tee performance.log
```

When using Bash, enable pipeline failure propagation if the command is used in an automated workflow:

```bash
set -o pipefail
```

On Windows:

```powershell
$env:AAS_CLI_EXECUTABLE = (Resolve-Path ".\build\Release\aas-cli.exe").Path
$env:AAS_CLI_PERFORMANCE_LARGE = "1"

python -m unittest discover `
    -s tests `
    -p test_performance.py `
    -v 2>&1 | Tee-Object -FilePath performance.log
```

The log file is optional and should not be committed unless intentionally maintaining a benchmark report.

### 11.8 Measurement methodology

Benchmarks use `time.perf_counter()` for elapsed time measurement.

Operation durations include:

- Client request serialization.
- JSONL transport.
- CLI request processing.
- Native model operations.
- Response serialization.
- Client response parsing.

They are end-to-end operation measurements rather than isolated C++ microbenchmarks.

Startup measurement includes the first successful capability response.

Manifest loading is measured using independent processes after their startup phase.

Large-file fixtures are generated incrementally.

Their expected SHA-256 digests are computed independently using Python's `hashlib`.

### 11.9 Interpretation

Performance results depend on:

- Hardware.
- Operating system.
- Compiler and optimization configuration.
- Dependency versions.
- Filesystem characteristics.
- Storage throughput.
- Operating system file caching.
- Process scheduling.
- Project graph structure.

Repeated file operations may benefit from the operating system cache.

Memory measurements are point-in-time observations and do not necessarily capture peak memory consumption.

The reported hashing throughput includes the surrounding API operations.

No hardware-independent performance threshold is imposed.

The request timeout is a protection against excessive blocking, not a performance target.

The application does not provide real-time latency guarantees.

### 11.10 Recommended benchmark environment

For meaningful comparisons:

- Use Release builds.
- Use the same hardware and operating system.
- Use equivalent compiler and dependency versions.
- Use the same benchmark profile.
- Minimize unrelated system activity.
- Record the application Git revision.
- Record the architecture and filesystem.
- Record whether measurements benefit from warm filesystem caches.

Changes in project construction performance should be interpreted separately from read-only query performance.

The implementation rebuilds project indexes after effective native model mutations, so mutation-heavy workloads may scale differently from retrieval and graph traversal workloads.

## 12. Troubleshooting

### 12.1 CMake cannot find nlohmann/json

Typical diagnostic:

```text
Could not find a package configuration file provided by "nlohmann_json"
```

Verify that CMake was configured with the vcpkg toolchain:

```bash
cmake -S . -B build-clean -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_TOOLCHAIN_FILE="$VCPKG_ROOT/scripts/buildsystems/vcpkg.cmake"
```

Confirm that the repository's `vcpkg.json` is available.

### 12.2 CMake cannot find OpenSSL

Verify that:

- The vcpkg toolchain is enabled.
- The dependency installation completed.
- The selected OpenSSL package matches the target architecture.
- A stale CMake cache is not referencing another installation.

OpenSSL Crypto is a required build dependency.

### 12.3 AAS SDK dependency retrieval fails

The initial configuration requires access to the pinned AAS SDK Git repository.

Verify:

- Git availability.
- Network access.
- Proxy configuration, if applicable.
- Access to GitHub.
- The pinned Git revision.

Do not replace the pinned SDK commit with an arbitrary branch without validating compatibility.

### 12.4 C++ optional-type compatibility errors

The AAS SDK and application must use compatible C++ standards.

The repository explicitly configures the SDK targets for C++17.

If compilation or linking reports incompatible optional-type representations, use a fresh build directory and verify that the repository's SDK target configuration has not been removed.

### 12.5 Architecture mismatch

Library architecture must match the application architecture.

Examples:

| Application architecture | vcpkg triplet |
| --- | --- |
| macOS ARM64 | arm64-osx |
| macOS x86-64 | x64-osx |
| Linux x86-64 | x64-linux |
| Windows x86-64 | x64-windows |

Do not reuse a build directory configured for another target architecture.

### 12.6 Compilation consumes too much memory

Reduce the number of parallel compilation jobs:

```bash
cmake --build build --parallel 2
```

Or:

```bash
cmake --build build --parallel 1
```

The generated AAS SDK source files can require substantial compilation resources.

### 12.7 Windows executable cannot find a DLL

Verify that required runtime libraries are available alongside the executable or through an appropriate runtime search path.

When using a custom installation prefix, remember that the executable installation does not independently package every dynamic dependency.

Use the original build directory to distinguish runtime packaging issues from application failures.

### 12.8 Executable appears to be waiting indefinitely

This is normally expected behavior.

The process waits for JSONL requests on standard input and does not display a command prompt.

Send:

```json
{"id":"1","command":"getCapabilities","params":{}}
```

Ensure that the request ends with a newline.

### 12.9 Client does not receive responses

Verify that the client:

- Writes valid UTF-8 JSON.
- Terminates each request with a newline.
- Flushes stdin after writing.
- Reads stdout continuously.
- Does not block the child process through an undrained stderr pipe.
- Uses the correct executable path.

Use operation-specific timeouts when running large project or file operations.

### 12.10 Tests cannot find the executable

Typical diagnostic:

```text
Executable not found
```

Verify that compilation completed and use the correct executable path.

Single-configuration Ninja build:

```text
build/aas-cli
```

Visual Studio Release build:

```text
build/Release/aas-cli.exe
```

When running unittest directly, set `AAS_CLI_EXECUTABLE`.

The `run_all.py` script sets it automatically from its argument.

### 12.11 Tests report permission-related skips

Some tests intentionally verify filesystem permission restrictions.

They are skipped when the current operating system, filesystem or user privileges prevent reproducing those conditions.

Review the reported skip reason before deciding whether further platform-specific testing is necessary.

### 12.12 File registration fails after replacing an existing artifact

A registered path cannot be reused for incompatible contents.

Store the updated artifact at a new relative path:

```text
geometry/model-v1.ifc
geometry/model-v2.ifc
```

Register the new file as a new resource version.

Do not overwrite the historical artifact.

### 12.13 Saving to a different directory fails

The application rejects changes to the manifest reference directory.

Save under another filename in the same directory, or relocate the complete project using the client application while preserving relative file paths.

### 12.14 Extended benchmarks are slow

The extended profile generates a larger native AAS environment and many provenance relationships.

Use a Release build and the standard profile for ordinary development iterations.

Use the extended profile for scalability assessment and performance regression investigations.

Performance durations are informative and depend on the execution environment.