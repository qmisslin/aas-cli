# aas-cli

`aas-cli` is a cross-platform C++17 command-line tool designed to manage AAS-based digital twin projects, scenes, versioned external resources, and provenance through a synchronous JSONL API.

It is intended to run as a persistent child process communicating through standard input and output.

## Project goals

* Manage digital twin projects using the Asset Administration Shell standard.
* Store all project scenes in a single AAS document.
* Reference external resources without interpreting their contents.
* Manage independent resource versions.
* Verify file integrity using SHA-256.
* Maintain semantic provenance relationships between resource versions.
* Identify potentially outdated resources.
* Preserve native AAS data.

## Development status

The project is under initial development.

The current implementation provides the JSONL process skeleton and the basic help and exit commands.

AAS project management, resource versioning, integrity verification and provenance management are not implemented yet.

## Requirements

* C++17 compiler
* CMake 3.21 or newer
* nlohmann/json 3.11 or newer
* Python 3 for integration tests

## Build

See [build.md](build.md).

## API documentation

See [doc.md](doc.md).
