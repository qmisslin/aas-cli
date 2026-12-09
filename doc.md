# aas-cli - API and Functional Integration Guide

## Table of contents

- [1. Overview](#1-overview)
- [2. JSONL protocol](#2-jsonl-protocol)
- [3. Session lifecycle](#3-session-lifecycle)
- [4. Common data types](#4-common-data-types)
- [5. Data structures](#5-data-structures)
- [6. General commands](#6-general-commands)
- [7. Project commands](#7-project-commands)
- [8. Scene commands](#8-scene-commands)
- [9. Resource commands](#9-resource-commands)
- [10. Version commands](#10-version-commands)
- [11. Relationship commands](#11-relationship-commands)
- [12. Provenance commands](#12-provenance-commands)
- [13. External file management](#13-external-file-management)
- [14. Version lifecycle](#14-version-lifecycle)
- [15. Provenance and obsolescence](#15-provenance-and-obsolescence)
- [16. Native AAS representation](#16-native-aas-representation)
- [17. Validation](#17-validation)
- [18. Persistence](#18-persistence)
- [19. Error codes](#19-error-codes)
- [20. Client integration example](#20-client-integration-example)
- [21. Integration guidelines](#21-integration-guidelines)
- [22. Limitations](#22-limitations)

## 1. Overview

`aas-cli` manages digital twin projects represented as native Asset Administration Shell JSON documents.

The application provides a synchronous JSONL API intended to be consumed by external software through a persistent child process.

Its main responsibilities are:

- Project and scene organization.
- External resource registration.
- Resource version management.
- Physical file integrity verification.
- Semantic provenance tracking.
- Operational dependency obsolescence detection.
- Native AAS validation and persistence.

The application does not interpret external engineering artifacts. It manages their metadata, version history, physical references and relationships.

### Supported versions

| Component | Version |
| --- | --- |
| Application | 0.1.0 |
| Protocol | 1.0.0 |
| Application profile | 1.0.0 |
| AAS metamodel | 3.1 |

The application exposes 33 commands.

Clients should use `getCapabilities` to discover the runtime capabilities of the executable.

## 2. JSONL protocol

### 2.1 Transport

The application communicates through standard input and standard output using JSON Lines.

| Stream | Responsibility |
| --- | --- |
| stdin | JSON requests |
| stdout | JSON responses |
| stderr | Diagnostic messages |

Each request must occupy exactly one physical line.

Each non-empty input line produces exactly one JSON response, provided that the process can continue operating and its output stream remains available.

Responses are flushed before the application processes the next request.

Requests are processed sequentially.

The protocol does not support asynchronous responses, progress notifications, streaming results or unsolicited events.

### 2.2 Request envelope

Every request must have the following structure:

```json
{
  "id": "request-1",
  "command": "projectGet",
  "params": {}
}
```

The actual transmitted representation must occupy a single line:

```json
{"id":"request-1","command":"projectGet","params":{}}
```

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| id | Non-empty string | Yes | Client-defined request correlation identifier |
| command | Non-empty string | Yes | Exact command name |
| params | Object | Yes | Command parameters |

Additional envelope fields are prohibited.

Command names are case-sensitive.

The `params` object is required even when a command has no parameters.

Request identifiers are used exclusively for correlation. They are not project or entity identifiers.

Clients should generate unique request identifiers, although the protocol does not require uniqueness across requests.

### 2.3 Successful response

```json
{
  "id": "request-1",
  "ok": true,
  "result": {}
}
```

| Field | Type | Description |
| --- | --- | --- |
| id | String | Original request correlation identifier |
| ok | Boolean | Always `true` for a successful command |
| result | JSON value | Command-specific result |

Depending on the command, `result` can contain an object or an array.

Commands without a returned business object return an empty object.

### 2.4 Error response

```json
{
  "id": "request-1",
  "ok": false,
  "error": {
    "code": "NO_MODEL_LOADED",
    "message": "No project is loaded",
    "details": {}
  }
}
```

| Field | Type | Description |
| --- | --- | --- |
| id | String or null | Correlation identifier, when recoverable |
| ok | Boolean | Always `false` for a failed command |
| error.code | String | Machine-readable error code |
| error.message | String | Human-readable diagnostic message |
| error.details | Object | Additional error-specific information |

Clients must make business decisions using `error.code`, not the human-readable message.

The contents of `error.details` depend on the error and may evolve.

When the request cannot be parsed or its identifier cannot be recovered unambiguously, the response identifier is `null`.

### 2.5 JSON requirements

The protocol requires valid UTF-8 JSON.

The following inputs are rejected:

- Malformed JSON.
- Invalid UTF-8 sequences.
- Non-object request roots.
- Duplicate object keys, including nested keys.
- Missing required envelope fields.
- Unknown envelope fields.
- Unknown command parameters.
- Incorrect parameter types.
- Empty strings where a non-empty string is required.
- `null` values where nullability is not explicitly supported.
- Multiple JSON documents on the same input line.

Duplicate keys are rejected even when equivalent keys use different JSON escape sequences.

Blank lines containing only spaces, tabs or carriage returns are ignored.

JSON string values may contain escaped newline characters. Literal unescaped newlines must not be used to split a request across multiple lines.

### 2.6 Parameter conventions

Unless explicitly documented otherwise:

- Every `id`, `sceneId`, `resourceId`, `versionId`, `sourceId` and `targetId` parameter is a non-empty session identifier.
- Names are non-empty strings.
- Descriptions are strings and may be empty.
- Boolean parameters require JSON booleans.
- Optional parameters may be omitted.
- Optional does not mean nullable.
- No implicit type conversion is performed.

Only the optional `createdBy` and file `role` parameters explicitly accept `null`.

Update commands require at least one editable field.

Omitted update fields retain their existing values.

### 2.7 Error recovery

A rejected request does not normally terminate the process.

Clients can continue using the same session after protocol errors, invalid parameters, entity lookup failures, business constraint violations and ordinary file errors.

Validation failures must not modify the current project.

If an unexpected internal failure occurs after native model mutation has started, the application may invalidate the project session to prevent further use of an inconsistent model.

After an `INTERNAL_ERROR`, clients should check the current session state before continuing.

## 3. Session lifecycle

### 3.1 Persistent process

The executable is intended to remain running across multiple requests.

A process initially contains no loaded project.

A project session is initialized by either:

- `create`
- `load`

Only one project can be managed by a process at a time.

The following commands can be used without a loaded project:

- `help`
- `getCapabilities`
- `create`
- `load`
- `exit`

All other commands require an active project session.

### 3.2 Dirty state

The `dirty` field indicates whether the project contains unsaved modifications.

| Operation | Dirty state |
| --- | --- |
| Successful create | true |
| Successful load | false |
| Effective project mutation | true |
| Successful save | false |
| Read-only query | Unchanged |
| Rejected operation | Unchanged |
| Idempotent update | Unchanged |
| Successful reactivation of the already active version | Unchanged |

A project is never saved automatically.

### 3.3 Session replacement

The `create` and `load` commands replace the current project session only after successful preparation of the replacement project.

If the current project contains unsaved changes, the application rejects the operation with `UNSAVED_CHANGES` unless `discardChanges` is explicitly set to `true`.

A failed replacement operation preserves the previous session, including its unsaved modifications and session identifiers.

### 3.4 Session termination

The `exit` command terminates the process after sending its successful response.

If unsaved changes exist, `exit` fails unless `discardChanges` is `true`.

Closing standard input also terminates the process.

End-of-file does not save pending changes and does not apply the explicit `exit` dirty-state guard.

Clients should prefer a successful `save` followed by `exit`.

### 3.5 Concurrency

Requests must be processed sequentially within a process.

Independent processes maintain independent sessions.

The application does not provide synchronization between processes managing the same manifest.

Concurrent writers must be coordinated by the client application.

## 4. Common data types

### 4.1 Session identifier

Session identifiers are opaque strings returned by the API.

Typical representations are:

```text
scene:1
resource:1
version:1
relationship:1
```

Clients must not generate identifiers or depend on their internal representation.

Session identifiers:

- Identify entities within the current process and project session.
- Remain stable during ordinary mutations and saves.
- Are not reused during the lifetime of a process.
- Become invalid after successful project replacement.
- Are not stored as persistent business identifiers.

Identifiers generated by independent processes may have identical string representations.

### 4.2 Persistent identifier

Persistent identifiers are UUID version 4 URNs.

Example:

```text
urn:uuid:123e4567-e89b-42d3-a456-426614174000
```

The API exposes persistent entity identifiers through `globalId`.

The project exposes two distinct persistent identifiers:

- `aasId`
- `globalAssetId`

Persistent identifiers survive saving, loading and process restart.

They are generated by the application and cannot be supplied or modified by clients.

Persistent identifiers are not accepted in parameters requiring session identifiers.

Clients must retrieve entities after loading a project and resolve their new session identifiers using persistent identifiers.

### 4.3 DateTime

Timestamps use UTC RFC 3339 representations with second-level precision:

```text
2026-01-15T10:30:00Z
```

Timestamps are managed by the application.

Effective mutations update the relevant descriptive timestamps.

Several mutations occurring within the same second may have identical timestamps.

Timestamps are not unique revision identifiers or cryptographic audit records.

### 4.4 ResourceType

Resource types are non-empty strings matching:

```regex
^[A-Z][A-Z0-9_]*$
```

Examples:

```text
IFC
GDML
RADIATION_FIELD
TRAJECTORY
DOSE_ASSESSMENT
RECORD
DOCUMENT
CUSTOM_ARTIFACT
```

There is no fixed enumeration of supported resource types.

The type is immutable after resource creation.

The application does not infer a resource type from its file extensions.

### 4.5 RelationshipType

Relationship types are absolute URI strings.

Examples:

```text
http://www.w3.org/ns/prov#wasDerivedFrom
http://www.w3.org/ns/prov#wasRevisionOf
urn:aas-cli:relation:dependsOn
urn:example:custom:relationship
```

The namespace `urn:aas-cli:profile:` is reserved for the application profile and cannot be used for relationship types.

URIs are treated as semantic identifiers. The application does not retrieve the corresponding network resources.

### 4.6 RelativePath

A resource file path is a UTF-8 path relative to the project manifest directory.

Example:

```text
simulation/radiation/v1/field.raw
```

See [External file management](#13-external-file-management) for the complete path constraints.

### 4.7 SHA256

A SHA-256 digest is represented as a lowercase hexadecimal string containing exactly 64 characters.

### 4.8 FileSize

File sizes are non-negative integers representing bytes.

The native AAS representation uses `xs:unsignedLong`.

Clients must preserve integer precision when processing file sizes.

## 5. Data structures

The following structures describe successful command results.

Identifiers and timestamps in examples are illustrative.

### 5.1 Project

```json
{
  "aasId": "urn:uuid:11111111-1111-4111-8111-111111111111",
  "globalAssetId": "urn:uuid:22222222-2222-4222-8222-222222222222",
  "name": "Decommissioning project",
  "description": "Reactor building digital twin",
  "createdAt": "2026-01-15T10:00:00Z",
  "updatedAt": "2026-01-15T10:30:00Z",
  "sceneIds": ["scene:1"],
  "path": "/projects/reactor/project.aas.json",
  "dirty": false
}
```

| Field | Type | Description |
| --- | --- | --- |
| aasId | Persistent identifier | AAS identifier |
| globalAssetId | Persistent identifier | Global asset identifier |
| name | String | Project name |
| description | String | Project description |
| createdAt | DateTime | Creation timestamp |
| updatedAt | DateTime | Last effective modification timestamp |
| sceneIds | Session identifier array | Project scenes |
| path | String | Absolute current or planned manifest path |
| dirty | Boolean | Unsaved modification indicator |

### 5.2 Scene

```json
{
  "id": "scene:1",
  "globalId": "urn:uuid:33333333-3333-4333-8333-333333333333",
  "name": "Reactor building",
  "description": "",
  "createdAt": "2026-01-15T10:00:00Z",
  "updatedAt": "2026-01-15T10:30:00Z",
  "resourceIds": ["resource:1"]
}
```

| Field | Type | Description |
| --- | --- | --- |
| id | Session identifier | Scene identifier |
| globalId | Persistent identifier | Persistent scene identity |
| name | String | Scene name |
| description | String | Scene description |
| createdAt | DateTime | Creation timestamp |
| updatedAt | DateTime | Last effective modification timestamp |
| resourceIds | Session identifier array | Resources belonging to the scene |

### 5.3 Resource

```json
{
  "id": "resource:1",
  "globalId": "urn:uuid:44444444-4444-4444-8444-444444444444",
  "sceneId": "scene:1",
  "name": "Geometry model",
  "description": "",
  "type": "IFC",
  "createdAt": "2026-01-15T10:00:00Z",
  "updatedAt": "2026-01-15T10:30:00Z",
  "activeVersionId": "version:1",
  "versionIds": ["version:1", "version:2"]
}
```

| Field | Type | Description |
| --- | --- | --- |
| id | Session identifier | Resource identifier |
| globalId | Persistent identifier | Persistent resource identity |
| sceneId | Session identifier | Owning scene |
| name | String | Resource name |
| description | String | Resource description |
| type | ResourceType | Immutable resource type |
| createdAt | DateTime | Creation timestamp |
| updatedAt | DateTime | Last effective modification timestamp |
| activeVersionId | Session identifier or null | Current active version |
| versionIds | Session identifier array | All versions in numerical order |

A newly created resource has no versions and an `activeVersionId` of `null`.

### 5.4 Version

```json
{
  "id": "version:1",
  "globalId": "urn:uuid:55555555-5555-4555-8555-555555555555",
  "resourceId": "resource:1",
  "number": 1,
  "description": "Initial geometry",
  "createdAt": "2026-01-15T10:00:00Z",
  "createdBy": "Engineering application",
  "active": true,
  "sealed": true,
  "files": [
    {
      "path": "geometry/model.ifc",
      "contentType": "application/octet-stream",
      "role": "MODEL",
      "size": 0,
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    }
  ]
}
```

| Field | Type | Description |
| --- | --- | --- |
| id | Session identifier | Version identifier |
| globalId | Persistent identifier | Persistent version identity |
| resourceId | Session identifier | Owning resource |
| number | Positive integer | Resource-local version number |
| description | String | Immutable version description |
| createdAt | DateTime | Creation timestamp |
| createdBy | String or null | Optional declared author |
| active | Boolean | Current active-version state |
| sealed | Boolean | Permanent provenance sealing state |
| files | FileInfo array | Registered external files |

The `createdBy` field is client-declared metadata. It is not an authenticated user identity.

### 5.5 FileInput

File registration uses the following input structure:

```json
{
  "path": "simulation/field.raw",
  "contentType": "application/octet-stream",
  "role": "VOLUME"
}
```

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| path | RelativePath | Yes | External file path |
| contentType | Non-empty MIME type string | Yes | Declared content type |
| role | Non-empty string or null | No | Optional file role |

The default `role` is `null`.

The application validates MIME type syntax but does not inspect whether the file content matches the declared MIME type.

### 5.6 FileInfo

```json
{
  "path": "simulation/field.raw",
  "contentType": "application/octet-stream",
  "role": "VOLUME",
  "size": 0,
  "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
}
```

| Field | Type | Description |
| --- | --- | --- |
| path | RelativePath | Registered file path |
| contentType | String | Declared MIME type |
| role | String or null | File role |
| size | FileSize | Registered size |
| sha256 | SHA256 | Registered digest |

The application computes `size` and `sha256` during version creation.

Clients cannot provide these fields in `FileInput`.

### 5.7 Relationship

```json
{
  "id": "relationship:1",
  "globalId": "urn:uuid:66666666-6666-4666-8666-666666666666",
  "sourceId": "version:2",
  "targetId": "version:1",
  "type": "http://www.w3.org/ns/prov#wasDerivedFrom",
  "editable": true
}
```

| Field | Type | Description |
| --- | --- | --- |
| id | Session identifier | Relationship identifier |
| globalId | Persistent identifier | Persistent relationship identity |
| sourceId | Session identifier | Dependent version |
| targetId | Session identifier | Required version |
| type | RelationshipType | Semantic relationship identifier |
| editable | Boolean | Whether the source version remains unsealed |

### 5.8 FileVerification

```json
{
  "path": "geometry/model.ifc",
  "status": "MISSING",
  "expectedSize": 128,
  "actualSize": null,
  "expectedSha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "actualSha256": null
}
```

| Field | Type | Description |
| --- | --- | --- |
| path | RelativePath | Registered file path |
| status | String | Verification status |
| expectedSize | FileSize | Registered size |
| actualSize | FileSize or null | Observed size, when available |
| expectedSha256 | SHA256 | Registered digest |
| actualSha256 | SHA256 or null | Observed digest, when available |

Supported verification statuses:

| Status | Description |
| --- | --- |
| VALID | Size and SHA-256 match |
| MISSING | File does not exist |
| SIZE_MISMATCH | Observed size differs |
| HASH_MISMATCH | Observed SHA-256 differs |
| UNREADABLE | File cannot be accessed or read |
| INVALID_PATH | Path violates file resolution constraints |
| CHANGED_DURING_READ | File modification detected during reading |

When the file size differs, the application does not need to compute its digest. In this case, `actualSha256` is `null`.

An unavailable observed value is represented by `null`, not by zero or an empty string.

### 5.9 VersionVerification

```json
{
  "versionId": "version:1",
  "valid": false,
  "files": [
    {
      "path": "geometry/model.ifc",
      "status": "MISSING",
      "expectedSize": 128,
      "actualSize": null,
      "expectedSha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
      "actualSha256": null
    }
  ]
}
```

A version is valid for physical integrity verification only when every registered file is `VALID`.

### 5.10 ResourceVerification

```json
{
  "resourceId": "resource:1",
  "valid": true,
  "versions": []
}
```

| Field | Type |
| --- | --- |
| resourceId | Session identifier |
| valid | Boolean |
| versions | VersionVerification array |

A resource is valid when every selected version passes file integrity verification.

A resource without versions is valid and returns an empty `versions` array.

### 5.11 ProjectVerification

```json
{
  "valid": true,
  "resources": [
    {
      "resourceId": "resource:1",
      "valid": true,
      "versions": []
    }
  ]
}
```

| Field | Type |
| --- | --- |
| valid | Boolean |
| resources | ResourceVerification array |

The aggregate result is valid when every selected resource is valid.

An empty selection returns `valid: true`.

### 5.12 ValidationIssue

```json
{
  "code": "PROFILE_VALIDATION_ERROR",
  "message": "Invalid profile structure",
  "path": "ProjectInformation.Name"
}
```

| Field | Type |
| --- | --- |
| code | String |
| message | String |
| path | String or null |

### 5.13 ValidationResult

```json
{
  "valid": true,
  "issues": []
}
```

| Field | Type |
| --- | --- |
| valid | Boolean |
| issues | ValidationIssue array |

Structural validation is independent of physical file verification.

### 5.14 ProvenanceTraversal

```json
{
  "rootId": "version:3",
  "versionIds": ["version:2", "version:1"],
  "relationshipIds": ["relationship:2", "relationship:1"]
}
```

| Field | Type | Description |
| --- | --- | --- |
| rootId | Session identifier | Traversal root |
| versionIds | Session identifier array | Discovered versions |
| relationshipIds | Session identifier array | Traversed relationships |

The root is excluded from `versionIds`.

Both result arrays contain unique identifiers.

Distinct parallel relationships are preserved.

### 5.15 OutdatedReason

```json
{
  "dependencyResourceId": "resource:1",
  "requiredVersionId": "version:1",
  "activeVersionId": "version:2"
}
```

| Field | Type | Description |
| --- | --- | --- |
| dependencyResourceId | Session identifier | Resource containing the required version |
| requiredVersionId | Session identifier | Version required by provenance |
| activeVersionId | Session identifier or null | Current active version of that resource |

### 5.16 OutdatedVersion

```json
{
  "versionId": "version:3",
  "resourceId": "resource:2",
  "sceneId": "scene:1",
  "reasons": [
    {
      "dependencyResourceId": "resource:1",
      "requiredVersionId": "version:1",
      "activeVersionId": "version:2"
    }
  ]
}
```

| Field | Type |
| --- | --- |
| versionId | Session identifier |
| resourceId | Session identifier |
| sceneId | Session identifier |
| reasons | OutdatedReason array |

The result describes an active version with at least one incompatible operational dependency.

### 5.17 Result ordering

List results use deterministic ordering.

| Result | Ordering |
| --- | --- |
| Command registry | Command name |
| Scenes | Persistent identifier |
| Resources | Persistent identifier |
| Versions of a resource | Version number |
| Relationships | Persistent identifier |
| File metadata | Registered file order |
| Provenance traversal | Breadth-first traversal, with adjacent relationships ordered by persistent identifier |
| Outdated versions | Persistent version identifier |
| Outdated reasons | Persistent dependency resource identifier, then required version number and persistent version identifier |

Session identifiers are not used as persistent sorting keys.

## 6. General commands

### 6.1 Command registry

| Command | Required parameters | Optional parameters | Result |
| --- | --- | --- | --- |
| help | None | None | Command registry |
| getCapabilities | None | None | Capabilities |
| create | path, name | description, discardChanges | Project |
| load | path | discardChanges | Project |
| save | path | overwrite | Project |
| validate | None | None | ValidationResult |
| exit | None | discardChanges | Empty object |

### 6.2 help

Returns the complete implemented command registry.

Request:

```json
{"id":"1","command":"help","params":{}}
```

Result structure:

```json
{
  "commands": [
    {
      "command": "help",
      "description": "Returns the available commands",
      "requiredParams": [],
      "optionalParams": []
    }
  ]
}
```

The example shows one entry for readability. The actual result contains all 33 implemented commands, sorted by command name.

The exact command descriptions are informational.

### 6.3 getCapabilities

Returns runtime capabilities and version information.

Request:

```json
{"id":"1","command":"getCapabilities","params":{}}
```

Result:

```json
{
  "name": "aas-cli",
  "version": "0.1.0",
  "protocolVersion": "1.0.0",
  "profileVersion": "1.0.0",
  "aasMetamodelVersion": "3.1",
  "formats": ["JSON"],
  "persistent": true,
  "singleSession": true,
  "resourceVersioning": true,
  "provenance": true,
  "fileIntegrityAlgorithms": ["SHA-256"]
}
```

Clients should use this command before relying on specific protocol or application profile features.

### 6.4 create

Creates a new empty project session.

| Parameter | Type | Required | Default |
| --- | --- | --- | --- |
| path | Non-empty string | Yes | None |
| name | Non-empty string | Yes | None |
| description | String | No | Empty string |
| discardChanges | Boolean | No | false |

Request:

```json
{"id":"1","command":"create","params":{"path":"project.aas.json","name":"Reactor building","description":"Digital twin project"}}
```

Returns: `Project`.

Rules:

- The parent directory must already exist.
- The destination manifest must not already exist.
- No manifest is written until `save` succeeds.
- A new project contains no scenes, resources, versions or relationships.
- The initial dirty state is `true`.
- Existing unsaved changes require explicit discard permission.

### 6.5 load

Loads and validates an existing native AAS JSON manifest.

| Parameter | Type | Required | Default |
| --- | --- | --- | --- |
| path | Non-empty string | Yes | None |
| discardChanges | Boolean | No | false |

Request:

```json
{"id":"2","command":"load","params":{"path":"project.aas.json"}}
```

Returns: `Project`.

Rules:

- The manifest must exist and be readable.
- The document must satisfy native AAS and application profile constraints.
- Physical resource files are not hashed or verified during loading.
- Missing external files do not prevent structural loading.
- The resulting project is clean.
- Previous session identifiers are invalidated after successful loading.
- A failed load preserves the previous session.

### 6.6 save

Serializes and atomically publishes the current native AAS environment.

| Parameter | Type | Required | Default |
| --- | --- | --- | --- |
| path | Non-empty string | Yes | None |
| overwrite | Boolean | No | false |

Request:

```json
{"id":"3","command":"save","params":{"path":"project.aas.json"}}
```

Returns: `Project`.

Rules:

- The destination must use the current manifest directory.
- The parent directory must already exist.
- An established current manifest can be replaced without `overwrite: true`.
- An existing alternative destination requires `overwrite: true`.
- A file that appears at the planned initial destination requires explicit overwrite permission.
- Registered resource paths and their detectable physical aliases cannot be used as save destinations.
- Saving does not update project timestamps.
- Successful saving updates the current manifest path and clears the dirty state.

See [Persistence](#18-persistence).

### 6.7 validate

Validates the current native AAS environment and application profile.

Request:

```json
{"id":"4","command":"validate","params":{}}
```

Returns: `ValidationResult`.

This command does not verify physical external file contents.

A validation result with `valid: false` is a successfully executed validation command, not necessarily a protocol error.

### 6.8 exit

Terminates the persistent process.

| Parameter | Type | Required | Default |
| --- | --- | --- | --- |
| discardChanges | Boolean | No | false |

Request:

```json
{"id":"5","command":"exit","params":{}}
```

Returns:

```json
{}
```

If the project contains unsaved modifications, the command fails with `UNSAVED_CHANGES`.

To explicitly discard them:

```json
{"id":"5","command":"exit","params":{"discardChanges":true}}
```

The process terminates only after sending its successful response.

## 7. Project commands

| Command | Required parameters | Optional parameters | Result |
| --- | --- | --- | --- |
| projectGet | None | None | Project |
| projectUpdate | None | name, description | Project |

### 7.1 projectGet

Returns the current project metadata.

```json
{"id":"1","command":"projectGet","params":{}}
```

Returns: `Project`.

### 7.2 projectUpdate

Updates project descriptive metadata.

```json
{"id":"2","command":"projectUpdate","params":{"name":"Updated project","description":"Updated project description"}}
```

Returns: `Project`.

Editable fields:

- `name`
- `description`

At least one field must be provided.

Identifiers, timestamps, scene associations, manifest path and dirty state cannot be directly modified through this command.

An effective modification updates the project timestamp and marks the session dirty.

## 8. Scene commands

| Command | Required parameters | Optional parameters | Result |
| --- | --- | --- | --- |
| sceneGetAll | None | None | Scene array |
| sceneGet | id | None | Scene |
| sceneCreate | name | description | Scene |
| sceneUpdate | id | name, description | Scene |
| sceneDelete | id | None | Empty object |

### 8.1 sceneGetAll

Returns every scene in the current project.

```json
{"id":"1","command":"sceneGetAll","params":{}}
```

Returns: `Scene[]`.

An empty project returns an empty array.

### 8.2 sceneGet

Returns one scene.

```json
{"id":"2","command":"sceneGet","params":{"id":"scene:1"}}
```

Returns: `Scene`.

### 8.3 sceneCreate

Creates an empty scene.

```json
{"id":"3","command":"sceneCreate","params":{"name":"Reactor building","description":"Building geometry and related artifacts"}}
```

Returns: `Scene`.

The default description is an empty string.

Scene names are not required to be unique.

No physical directory is created.

### 8.4 sceneUpdate

Updates scene descriptive metadata.

```json
{"id":"4","command":"sceneUpdate","params":{"id":"scene:1","name":"Updated building"}}
```

Returns: `Scene`.

Only `name` and `description` are editable.

Renaming a scene does not change file paths or persistent identifiers.

### 8.5 sceneDelete

Deletes an empty scene.

```json
{"id":"5","command":"sceneDelete","params":{"id":"scene:1"}}
```

Returns:

```json
{}
```

Deletion is rejected when:

- The scene contains resources.
- Native AAS references prevent safe deletion.

No recursive deletion is performed.

No physical files or directories are deleted.

## 9. Resource commands

| Command | Required parameters | Optional parameters | Result |
| --- | --- | --- | --- |
| resourceGetAll | None | sceneId | Resource array |
| resourceGet | id | None | Resource |
| resourceCreate | sceneId, name, type | description | Resource |
| resourceUpdate | id | name, description | Resource |
| resourceDelete | id | None | Empty object |
| resourceVerify | id | versionId | ResourceVerification |
| resourceVerifyAll | None | sceneId | ProjectVerification |

### 9.1 resourceGetAll

Returns all project resources.

```json
{"id":"1","command":"resourceGetAll","params":{}}
```

To restrict the result to one scene:

```json
{"id":"1","command":"resourceGetAll","params":{"sceneId":"scene:1"}}
```

Returns: `Resource[]`.

The scene filter must reference an existing scene.

### 9.2 resourceGet

Returns one resource.

```json
{"id":"2","command":"resourceGet","params":{"id":"resource:1"}}
```

Returns: `Resource`.

### 9.3 resourceCreate

Creates a resource within an existing scene.

```json
{"id":"3","command":"resourceCreate","params":{"sceneId":"scene:1","name":"Building model","type":"IFC","description":"Reference geometry"}}
```

Returns: `Resource`.

Rules:

- The scene must exist.
- The name must be non-empty.
- The type must satisfy the ResourceType syntax.
- The description defaults to an empty string.
- The new resource contains no versions.
- The initial active version is `null`.

The resource type and scene ownership are immutable.

### 9.4 resourceUpdate

Updates resource descriptive metadata.

```json
{"id":"4","command":"resourceUpdate","params":{"id":"resource:1","name":"Updated building model","description":"Updated metadata"}}
```

Returns: `Resource`.

Only `name` and `description` are editable.

The command does not modify existing version descriptions, file metadata or provenance relationships.

### 9.5 resourceDelete

Deletes a resource that has no versions.

```json
{"id":"5","command":"resourceDelete","params":{"id":"resource:1"}}
```

Returns:

```json
{}
```

Deletion is rejected when:

- The resource contains at least one version, regardless of activation or sealing state.
- Native AAS references prevent safe deletion.

External files are not deleted.

### 9.6 resourceVerify

Verifies the registered physical files of a resource.

To verify every historical and current version:

```json
{"id":"6","command":"resourceVerify","params":{"id":"resource:1"}}
```

To verify one specific version:

```json
{"id":"6","command":"resourceVerify","params":{"id":"resource:1","versionId":"version:1"}}
```

Returns: `ResourceVerification`.

When supplied, `versionId` must belong to the selected resource.

File integrity failures are returned as verification statuses rather than as command failures.

The command does not modify registered file metadata, active versions, timestamps or dirty state.

### 9.7 resourceVerifyAll

Verifies every version of every selected resource.

```json
{"id":"7","command":"resourceVerifyAll","params":{}}
```

To restrict verification to a scene:

```json
{"id":"7","command":"resourceVerifyAll","params":{"sceneId":"scene:1"}}
```

Returns: `ProjectVerification`.

Inactive and unsealed versions are included.

The command does not stop at the first ordinary file integrity failure.

## 10. Version commands

| Command | Required parameters | Optional parameters | Result |
| --- | --- | --- | --- |
| versionGetAll | resourceId | None | Version array |
| versionGet | id | None | Version |
| versionCreate | resourceId, files | description, createdBy | Version |
| versionActivate | id | None | Version |

### 10.1 versionGetAll

Returns all versions of a resource, ordered by version number.

```json
{"id":"1","command":"versionGetAll","params":{"resourceId":"resource:1"}}
```

Returns: `Version[]`.

### 10.2 versionGet

Returns one version.

```json
{"id":"2","command":"versionGet","params":{"id":"version:1"}}
```

Returns: `Version`.

### 10.3 versionCreate

Registers a new immutable version.

| Parameter | Type | Required | Default |
| --- | --- | --- | --- |
| resourceId | Session identifier | Yes | None |
| files | Non-empty FileInput array | Yes | None |
| description | String | No | Empty string |
| createdBy | Non-empty string or null | No | null |

Request:

```json
{"id":"3","command":"versionCreate","params":{"resourceId":"resource:1","description":"Initial geometry","createdBy":"Engineering application","files":[{"path":"geometry/model-v1.ifc","contentType":"application/octet-stream","role":"MODEL"}]}}
```

Multi-file version example:

```json
{"id":"4","command":"versionCreate","params":{"resourceId":"resource:2","description":"Radiation simulation result","files":[{"path":"radiation/field.mhd","contentType":"text/plain","role":"HEADER"},{"path":"radiation/field.raw","contentType":"application/octet-stream","role":"VOLUME"}]}}
```

Returns: `Version`.

Creation performs the following operations:

1. Validates the resource and supplied parameters.
2. Resolves external file paths.
3. Rejects duplicate paths and detectable physical aliases within the version.
4. Reads every file and computes its SHA-256 digest.
5. Checks conflicts with previously registered file contents.
6. Assigns the next resource-local version number.
7. Registers the version in the native AAS environment.

New versions are inactive and unsealed.

Creation does not change the active version of the resource.

A rejected creation does not consume a version number.

### 10.4 versionActivate

Activates an existing version.

```json
{"id":"5","command":"versionActivate","params":{"id":"version:1"}}
```

Returns: `Version`.

Activation:

- Verifies all files belonging to the selected version.
- Requires its provenance targets to be sealed.
- Permanently seals the selected version.
- Replaces the active-version reference of its resource.

If another version was active, it becomes inactive but remains sealed.

An older sealed version can be reactivated.

An already active version is still physically verified when activation is requested again.

A failed activation preserves the previous active version and sealing state.

Activation does not require all operational dependencies to be currently active. An activated version may therefore be operationally outdated.

Activation does not recursively verify the physical files of its dependencies.

## 11. Relationship commands

| Command | Required parameters | Optional parameters | Result |
| --- | --- | --- | --- |
| relationshipGetAll | None | sourceId, targetId | Relationship array |
| relationshipGet | id | None | Relationship |
| relationshipCreate | sourceId, targetId, type | None | Relationship |
| relationshipUpdate | id | targetId, type | Relationship |
| relationshipDelete | id | None | Empty object |

### 11.1 relationshipGetAll

Returns all provenance relationships.

```json
{"id":"1","command":"relationshipGetAll","params":{}}
```

Filter by source version:

```json
{"id":"1","command":"relationshipGetAll","params":{"sourceId":"version:2"}}
```

Filter by target version:

```json
{"id":"1","command":"relationshipGetAll","params":{"targetId":"version:1"}}
```

Combine both filters:

```json
{"id":"1","command":"relationshipGetAll","params":{"sourceId":"version:2","targetId":"version:1"}}
```

Returns: `Relationship[]`.

When both filters are supplied, a relationship must satisfy both conditions.

### 11.2 relationshipGet

Returns one relationship.

```json
{"id":"2","command":"relationshipGet","params":{"id":"relationship:1"}}
```

Returns: `Relationship`.

### 11.3 relationshipCreate

Creates a semantic provenance relationship between two existing versions.

```json
{"id":"3","command":"relationshipCreate","params":{"sourceId":"version:2","targetId":"version:1","type":"http://www.w3.org/ns/prov#wasDerivedFrom"}}
```

Returns: `Relationship`.

Rules:

- Source and target must be distinct versions.
- Both versions must belong to the current project.
- The source must be unsealed.
- The target must be sealed.
- The relationship type must be a non-reserved absolute URI.
- The tuple `(sourceId, targetId, type)` must be unique.
- The resulting provenance graph must remain acyclic.

Relationships can connect versions belonging to different resources or scenes.

Relationships can also connect versions of the same resource.

Several relationship types can coexist between the same source and target.

### 11.4 relationshipUpdate

Updates an editable relationship.

```json
{"id":"4","command":"relationshipUpdate","params":{"id":"relationship:1","targetId":"version:3","type":"urn:aas-cli:relation:dependsOn"}}
```

Returns: `Relationship`.

Editable fields:

- `targetId`
- `type`

At least one editable field must be provided.

The source version and both relationship identifiers are immutable.

The resulting relationship must satisfy the same endpoint, uniqueness and graph constraints as creation.

### 11.5 relationshipDelete

Deletes an editable relationship.

```json
{"id":"5","command":"relationshipDelete","params":{"id":"relationship:1"}}
```

Returns:

```json
{}
```

Deletion is rejected if the source version is sealed or native AAS references prevent safe removal.

Source and target versions are preserved.

External files are not modified.

## 12. Provenance commands

| Command | Required parameters | Optional parameters | Result |
| --- | --- | --- | --- |
| provenanceGetAncestors | id | recursive | ProvenanceTraversal |
| provenanceGetDescendants | id | recursive | ProvenanceTraversal |
| provenanceGetOutdated | None | sceneId | OutdatedVersion array |

### 12.1 provenanceGetAncestors

Retrieves the dependencies of a version.

| Parameter | Type | Required | Default |
| --- | --- | --- | --- |
| id | Session identifier | Yes | None |
| recursive | Boolean | No | true |

Recursive traversal:

```json
{"id":"1","command":"provenanceGetAncestors","params":{"id":"version:3","recursive":true}}
```

Direct dependencies only:

```json
{"id":"1","command":"provenanceGetAncestors","params":{"id":"version:3","recursive":false}}
```

Returns: `ProvenanceTraversal`.

The traversal follows relationships from source to target.

### 12.2 provenanceGetDescendants

Retrieves versions that depend on the selected version.

| Parameter | Type | Required | Default |
| --- | --- | --- | --- |
| id | Session identifier | Yes | None |
| recursive | Boolean | No | true |

Recursive traversal:

```json
{"id":"2","command":"provenanceGetDescendants","params":{"id":"version:1","recursive":true}}
```

Direct dependents only:

```json
{"id":"2","command":"provenanceGetDescendants","params":{"id":"version:1","recursive":false}}
```

Returns: `ProvenanceTraversal`.

The traversal follows relationships in reverse, from target to source.

Both traversal commands:

- Include active and inactive versions.
- Include sealed and unsealed versions.
- Include historical revision relationships.
- Cross scene boundaries.
- Deduplicate discovered versions and traversed relationships.
- Exclude the root version from the returned version identifiers.

### 12.3 provenanceGetOutdated

Identifies active versions whose operational dependencies are no longer compatible with the current active-version selection.

```json
{"id":"3","command":"provenanceGetOutdated","params":{}}
```

To restrict the returned outdated versions to a scene:

```json
{"id":"3","command":"provenanceGetOutdated","params":{"sceneId":"scene:1"}}
```

Returns: `OutdatedVersion[]`.

The scene filter restricts the returned outdated versions, not the dependency traversal.

Dependencies belonging to other scenes are still considered.

Inactive versions are not returned as outdated.

The command does not mutate the project.

## 13. External file management

### 13.1 Project-relative paths

Resource files are resolved relative to the manifest directory.

For example, given:

```text
/projects/reactor/project.aas.json
```

The registered path:

```text
geometry/model.ifc
```

Resolves to:

```text
/projects/reactor/geometry/model.ifc
```

The process working directory is not used as the base for resolving resource files.

The working directory is relevant only when resolving a relative manifest path supplied to `create`, `load` or `save`.

### 13.2 Path restrictions

Resource paths must:

- Be relative.
- Use `/` as the separator.
- Be valid UTF-8.
- Reference regular files.
- Remain within the project directory.
- Be compatible with Windows, macOS and Linux path conventions.

The following are prohibited:

- Absolute paths.
- Windows drive paths.
- UNC paths.
- Remote URIs.
- Empty path segments.
- `.` and `..` path segments.
- Backslashes.
- ASCII control characters and DEL.
- Windows-prohibited filename characters.
- Segments ending with a space or period.
- Reserved Windows device names such as `CON`, `NUL`, `COM1` and `LPT1`.
- Symbolic links and Windows junction or reparse-point components.
- Paths referencing the manifest itself.

Invalid examples:

```text
/model.ifc
C:/project/model.ifc
../model.ifc
geometry/../model.ifc
geometry//model.ifc
geometry/./model.ifc
geometry\model.ifc
https://example.org/model.ifc
geometry/NUL.txt
```

Valid examples:

```text
geometry/model.ifc
geometry/Building A/model.ifc
geometry/Modèle #1 (100%).ifc
simulation/radiation/field.raw
```

The API accepts ordinary relative filesystem paths, not pre-encoded URI references.

During AAS serialization, URI-sensitive characters are encoded automatically.

### 13.3 File registration

Version creation requires every supplied file to exist and be readable.

The application reads each file and records its size and SHA-256 digest.

Zero-length files are supported.

The application does not:

- Copy files.
- Create physical version directories.
- Download files.
- Rename files.
- Delete files.
- Modify file contents.

The client must prepare external files before registering them.

### 13.4 Physical version retention

Historical versions must continue to reference their original physical file contents.

Recommended layout:

```text
geometry/
├── v1/
│   └── model.ifc
└── v2/
    └── model.ifc
```

Incorrect workflow:

```text
Version 1 -> geometry/model.ifc -> content A
Version 2 -> geometry/model.ifc -> content B
```

The second registration is rejected with `FILE_VERSION_CONFLICT`.

Several versions may reference the same path only when the expected file size and SHA-256 digest are identical.

Different paths can reference separate files containing identical bytes.

Within one version, duplicate paths and detectable aliases referring to the same physical file are rejected.

Conflicts with previously registered files are checked across the entire project, including historical versions and other scenes.

Physical alias detection depends on the availability of filesystem identity information.

### 13.5 SHA-256 calculation

Files are read incrementally in blocks.

The implementation does not need to load an entire external file into memory to compute its digest.

The stored size corresponds to the inspected file content.

When modification during reading is detected, the operation fails.

SHA-256 detects content changes but does not:

- Prevent physical modification.
- Restore lost files.
- Authenticate the file author.
- Establish digital signatures.
- Guarantee resistance to arbitrary concurrent filesystem manipulation.

### 13.6 Verification

File verification first inspects the file path and size.

If the observed size matches the expected size, the application computes and compares the SHA-256 digest.

Verification returns the registered and observed values when available.

Registered metadata is never rewritten to match externally modified content.

Clients must not automatically accept modified content as the original historical version.

Instead, new content should be stored at a new path and registered as a new version.

### 13.7 Manifest and file integrity independence

Loading and saving a structurally valid project do not require every external file to exist or match its recorded digest.

This allows a project manifest to be inspected and managed even when its external storage is temporarily unavailable.

Use `resourceVerify` or `resourceVerifyAll` to verify physical availability and integrity explicitly.

## 14. Version lifecycle

### 14.1 Version states

| State | Active | Sealed | Provenance editable |
| --- | --- | --- | --- |
| Newly created | false | false | Yes |
| Activated | true | true | No |
| Historical | false | true | No |
| Reactivated | true | true | No |

The combination `active: true` and `sealed: false` is invalid.

### 14.2 State transitions

```mermaid
stateDiagram-v2
    [*] --> Draft: versionCreate
    Draft --> Active: versionActivate
    Active --> Historical: Another version activated
    Historical --> Active: versionActivate
    Active --> Active: Successful reactivation
```

The first activation permanently seals the version.

There is no unsealing operation.

### 14.3 Immutable metadata

The following version attributes cannot be changed after registration:

- Persistent identifier.
- Owning resource.
- Version number.
- Description.
- Creation timestamp.
- Declared author.
- Registered file list.
- File metadata and digests.

Only provenance relationships originating from an unsealed version remain editable.

The active state may change through explicit activation.

### 14.4 Numbering

Each resource has an independent consecutive numbering sequence starting at 1.

Version numbers are assigned automatically.

There is no version deletion command.

A failed version creation does not consume a number.

Activating or reactivating a version does not change its number.

### 14.5 Dependency sealing

A version can depend only on previously sealed versions.

The required workflow is:

1. Register a dependency version.
2. Activate and seal it.
3. Register the dependent version.
4. Create its provenance relationships.
5. Activate and seal the dependent version.

The dependency does not need to remain active for the relationship to remain valid.

This allows historical dependencies to be preserved.

## 15. Provenance and obsolescence

### 15.1 Relationship direction

Every relationship is directed from the dependent artifact to its dependency.

Example:

```text
Dose assessment -> Radiation field -> Geometry model
```

The dose assessment has the radiation field and geometry as ancestors.

The geometry has the radiation field and dose assessment as descendants.

### 15.2 Semantic relationship types

The application supports extensible relationship types represented by absolute URIs.

Common examples:

| URI | Suggested meaning |
| --- | --- |
| `http://www.w3.org/ns/prov#wasDerivedFrom` | Derived artifact |
| `http://www.w3.org/ns/prov#wasRevisionOf` | Historical revision |
| `http://www.w3.org/ns/prov#wasGeneratedBy` | Client-declared generation relationship |
| `urn:aas-cli:relation:dependsOn` | Operational dependency |

These meanings are client conventions and do not imply full W3C PROV-O ontology validation.

All relationship endpoints are resource versions.

The application does not model PROV Activities or Agents as separate business entities.

### 15.3 Graph constraints

The provenance graph is directed and acyclic.

Reflexive relationships and duplicate relationship tuples are prohibited.

The lifecycle rule requiring an unsealed source and sealed target structurally prevents cycles from being created through ordinary valid API operations.

Native manifests are nevertheless explicitly checked for cycles during validation and loading.

Historical revision relationships participate in this graph validation.

### 15.4 Operational compatibility

An active version is outdated when at least one version reachable through operational dependency relationships is not the active version of its resource.

Consider:

```text
Radiation v1 -> Geometry v1
```

Initially:

```text
Geometry active version: v1
Radiation active version: v1
```

The radiation result is operationally compatible.

After activating Geometry v2:

```text
Geometry active version: v2
Radiation active version: v1
```

Radiation v1 becomes outdated because it requires Geometry v1.

The original relationship remains unchanged.

### 15.5 Transitive obsolescence

Obsolescence propagates through operational dependency chains.

```text
Dose v1
    -> Trajectory v1
        -> Radiation v1
            -> Geometry v1
```

Activating Geometry v2 makes all three downstream active versions outdated.

A downstream version can be outdated even when its immediate dependency remains active.

The reported reasons identify the actual required versions that differ from their resources' current active versions.

Repeated paths to the same required version do not duplicate reasons.

Different required versions of the same resource remain distinct reasons.

### 15.6 Historical revisions

The exact URI:

```text
http://www.w3.org/ns/prov#wasRevisionOf
```

is excluded from operational dependency traversal.

Example:

```text
Geometry v2 --wasRevisionOf--> Geometry v1
```

Geometry v2 does not become outdated merely because Geometry v1 is now inactive.

The relationship remains visible in ancestor and descendant queries.

Dependencies reachable exclusively through historical revision edges do not contribute to operational obsolescence.

If the same historical version is also reachable through an operational relationship, that operational path remains effective.

All other relationship types are treated as operational dependencies.

### 15.7 Compatibility restoration

Compatibility can be restored by:

- Reactivating the required historical version.
- Producing a new dependent artifact using the currently active dependencies.
- Activating a previously registered compatible dependent version.

The application does not automatically select compatible versions.

Compatibility restoration is a client-controlled operation.

### 15.8 Independence from file integrity

Operational obsolescence compares version identities.

File integrity compares physical file contents.

These mechanisms are independent.

| File integrity | Operational compatibility | Interpretation |
| --- | --- | --- |
| Valid | Compatible | Registered bytes match and dependencies are active |
| Valid | Outdated | Original bytes remain available but dependencies have changed |
| Invalid | Compatible | Dependency identities match but physical files fail verification |
| Invalid | Outdated | Both mechanisms report a problem |

Neither mechanism establishes scientific correctness, engineering safety or suitability for operational use.

## 16. Native AAS representation

### 16.1 Profile

The native document uses the AAS 3.1 metamodel and the `aas-cli` application profile version 1.0.0.

The profile is specific to this application.

It is not a standardized IDTA submodel template.

The profile semantic namespace is:

```text
urn:aas-cli:profile:1:
```

### 16.2 Asset Administration Shell

Each managed project contains exactly one Asset Administration Shell.

| AAS attribute | Value |
| --- | --- |
| id | Project aasId |
| idShort | Project |
| assetInformation.assetKind | Instance |
| assetInformation.globalAssetId | Project globalAssetId |

The shell references the three required profile submodels.

Additional supported native submodels may also be present.

### 16.3 Required submodels

| idShort | Semantic identifier |
| --- | --- |
| ProjectInformation | `urn:aas-cli:profile:1:ProjectInformation` |
| Scenes | `urn:aas-cli:profile:1:Scenes` |
| Provenance | `urn:aas-cli:profile:1:Provenance` |

Each submodel has a persistent native identifier.

The shell must reference each required submodel exactly once.

### 16.4 ProjectInformation

The ProjectInformation submodel contains the following native properties:

| idShort | Model type | Value type |
| --- | --- | --- |
| ProfileVersion | Property | xs:string |
| Name | Property | xs:string |
| Description | Property | xs:string |
| CreatedAt | Property | xs:dateTime |
| UpdatedAt | Property | xs:dateTime |

The profile version is `1.0.0`.

### 16.5 Scenes

The Scenes submodel contains managed scene collections.

Scene idShort format:

```text
Scene_<UUID without hyphens>
```

Scene semantic identifier:

```text
urn:aas-cli:profile:1:Scene
```

Each scene contains:

| idShort | Model type | Value type |
| --- | --- | --- |
| GlobalId | Property | xs:anyURI |
| Name | Property | xs:string |
| Description | Property | xs:string |
| CreatedAt | Property | xs:dateTime |
| UpdatedAt | Property | xs:dateTime |
| Resources | SubmodelElementCollection | None |

The `GlobalId` value must match the UUID encoded in the collection idShort.

### 16.6 Resources

Each Resources collection contains managed resource collections.

Resource idShort format:

```text
Resource_<UUID without hyphens>
```

Resource semantic identifier:

```text
urn:aas-cli:profile:1:Resource
```

Each resource contains:

| idShort | Model type | Value type |
| --- | --- | --- |
| GlobalId | Property | xs:anyURI |
| Name | Property | xs:string |
| Description | Property | xs:string |
| Type | Property | xs:string |
| CreatedAt | Property | xs:dateTime |
| UpdatedAt | Property | xs:dateTime |
| ActiveVersion | ReferenceElement | None |
| Versions | SubmodelElementCollection | None |

The ActiveVersion reference has no value when the resource has no active version.

Otherwise, it contains a native ModelReference to a sealed version belonging to the same resource.

### 16.7 Versions

Each Versions collection contains managed version collections.

Version idShort format:

```text
Version_<UUID without hyphens>
```

Version semantic identifier:

```text
urn:aas-cli:profile:1:Version
```

Each version contains:

| idShort | Model type | Value type |
| --- | --- | --- |
| GlobalId | Property | xs:anyURI |
| Number | Property | xs:positiveInteger |
| Description | Property | xs:string |
| CreatedAt | Property | xs:dateTime |
| CreatedBy | Property | xs:string |
| Sealed | Property | xs:boolean |
| Files | SubmodelElementCollection | None |

CreatedBy is optional.

The active state is derived from the owning resource's ActiveVersion reference.

It is not stored as an independent version property.

### 16.8 File entries

Each Files collection contains one or more managed file entry collections.

File entry idShorts are consecutive:

```text
File_1
File_2
File_3
```

File entry semantic identifier:

```text
urn:aas-cli:profile:1:FileEntry
```

Each file entry contains:

| idShort | Model type | Value type |
| --- | --- | --- |
| Content | File | None |
| Role | Property | xs:string |
| Size | Property | xs:unsignedLong |
| SHA256 | Property | xs:string |

Role is optional.

The native File element stores:

- `contentType`: the declared MIME type.
- `value`: the URI-encoded relative path.

Example:

```json
{
  "modelType": "File",
  "idShort": "Content",
  "contentType": "application/octet-stream",
  "value": "geometry/Building%20A/model%20%231.ifc"
}
```

The corresponding API path is:

```text
geometry/Building A/model #1.ifc
```

### 16.9 Provenance

The Provenance submodel contains a Relationships collection.

Managed relationships are native `RelationshipElement` instances.

Relationship idShort format:

```text
Relationship_<UUID without hyphens>
```

The relationship's persistent identifier is reconstructed from its idShort.

| Native attribute | Meaning |
| --- | --- |
| first | Source version ModelReference |
| second | Target version ModelReference |
| semanticId | Relationship type URI |

Relationship editability is derived from the sealing state of the source version.

It is not stored as an independent native property.

### 16.10 Native version references

A complete version ModelReference contains six keys:

```json
{
  "type": "ModelReference",
  "keys": [
    {
      "type": "Submodel",
      "value": "urn:uuid:77777777-7777-4777-8777-777777777777"
    },
    {
      "type": "SubmodelElementCollection",
      "value": "Scene_33333333333343338333333333333333"
    },
    {
      "type": "SubmodelElementCollection",
      "value": "Resources"
    },
    {
      "type": "SubmodelElementCollection",
      "value": "Resource_44444444444444448444444444444444"
    },
    {
      "type": "SubmodelElementCollection",
      "value": "Versions"
    },
    {
      "type": "SubmodelElementCollection",
      "value": "Version_55555555555545558555555555555555"
    }
  ]
}
```

All reference keys must resolve to the expected managed native elements.

Session identifiers are never used as native reference keys.

### 16.11 Native property encoding

Native AAS Property values use lexical string representations even when their declared value types are numeric or boolean.

Example:

```json
{
  "modelType": "Property",
  "idShort": "Number",
  "valueType": "xs:positiveInteger",
  "value": "1"
}
```

Example:

```json
{
  "modelType": "Property",
  "idShort": "Sealed",
  "valueType": "xs:boolean",
  "value": "true"
}
```

The JSONL API converts these values to their corresponding JSON types.

### 16.12 Additional native AAS content

The native AAS environment is authoritative.

The application preserves supported additional native AAS content during loading, business mutations and serialization.

This can include:

- Additional submodels.
- Additional native properties.
- Additional collections.
- Native descriptions.
- Additional supported native attributes and references.

Reserved profile identifiers and semantics must not be used by unrelated elements.

Unsupported fields that cannot be preserved are rejected rather than silently discarded.

Deletion operations check incoming native references before removing managed entities.

Preservation of additional content does not mean that the application provides business commands for editing arbitrary AAS elements.

## 17. Validation

### 17.1 Native metamodel validation

Native validation uses the Eclipse AAS Core 3.1 C++ SDK.

It checks applicable AAS metamodel constraints, including structural requirements and typed property values.

### 17.2 Profile validation

Profile validation checks application-specific constraints, including:

- Exactly one project shell.
- Required profile submodels and shell references.
- Supported profile version.
- Persistent identifier consistency.
- Managed collection structure.
- Required typed properties.
- Resource type syntax.
- Consecutive version numbering.
- Consecutive file entry numbering.
- Non-empty version file lists.
- Valid relative file path encoding.
- SHA-256 metadata syntax.
- Consistency of shared file paths.
- Active-version ownership and sealing.
- Relationship endpoint validity.
- Relationship uniqueness.
- Acyclic provenance.
- Reserved semantic identifier usage.

### 17.3 Validation behavior

Native and profile validation are performed during project loading and saving.

The `validate` command exposes validation explicitly.

A successful validation does not imply that external files are available or unchanged.

Physical verification must be requested independently.

The validation result is not guaranteed to enumerate every possible issue when an invalid structure prevents further inspection.

### 17.4 Independent validation

The produced documents use native AAS elements and can be inspected with compatible external AAS tooling.

The automated test suite verifies native JSON structure and uses the SDK's metamodel verification.

It does not currently include an independently implemented external AAS validator.

## 18. Persistence

### 18.1 Storage format

The application supports native AAS JSON manifests.

AASX and XML are not supported.

The recommended filename extension is:

```text
.aas.json
```

The application rejects `.aasx` and `.xml` manifest extensions and detects recognizable XML or ZIP content when loading.

### 18.2 Explicit saving

All business mutations initially affect the in-memory native AAS environment.

The `save` command is required to persist modifications.

Successful saving does not regenerate persistent identifiers or reset the project history.

Session identifiers remain valid after saving.

### 18.3 Atomic publication

Saving uses a temporary file in the destination directory.

The implementation:

1. Validates the native environment and destination.
2. Serializes the complete native document.
3. Creates an exclusive temporary file.
4. Writes the serialized document.
5. Flushes and closes the temporary file.
6. Publishes it using a platform-specific atomic filesystem operation.
7. Updates the current session path and dirty state only after successful publication.

Temporary filenames use a pattern similar to:

```text
.aas-cli-<UUID>.tmp
```

Ordinary failed saves preserve the existing destination and current project state.

Temporary files are cleaned up during ordinary error handling.

Abrupt process termination or filesystem failures can leave residual temporary files.

Atomic publication depends on the underlying filesystem and operating system.

It does not guarantee complete recovery from hardware failure or sudden power loss.

### 18.4 Save as

The manifest can be saved under a different name within the same directory.

Example:

```json
{"id":"1","command":"save","params":{"path":"project-copy.aas.json"}}
```

The original manifest remains available.

After successful saving, the new destination becomes the current manifest path.

The manifests contain independent snapshots of project metadata but may reference the same external physical files.

### 18.5 Directory constraints

Saving to another directory is rejected with `SAVE_DIRECTORY_MISMATCH`.

The restriction prevents relative resource paths from silently changing their meaning.

To relocate a project:

1. Save the project.
2. Close the session.
3. Copy or move the manifest and all required external files using the client application.
4. Preserve their relative directory layout.
5. Load the relocated manifest.

The CLI does not implement project directory relocation itself.

### 18.6 Overwrite protection

An established current manifest may be replaced without explicit overwrite permission.

An existing alternative destination requires `overwrite: true`.

A destination referencing a registered resource file is rejected even when overwrite permission is enabled.

### 18.7 Timestamp propagation

Project metadata updates modify the project timestamp.

Scene metadata updates modify the scene and project timestamps.

Resource metadata updates and version lifecycle mutations modify the owning resource, scene and project timestamps.

Relationship mutations update the source version's owning resource, scene and project timestamps.

Version creation timestamps remain immutable.

Saving, loading, read-only queries and idempotent updates do not independently advance modification timestamps.

## 19. Error codes

### 19.1 Protocol and parameters

| Code | Description |
| --- | --- |
| INVALID_JSON | Malformed JSONL input or invalid request root |
| UNKNOWN_COMMAND | Unsupported command name |
| INVALID_PARAMETERS | Missing, unexpected or invalid parameters |

### 19.2 Session management

| Code | Description |
| --- | --- |
| NO_MODEL_LOADED | Command requires an active project |
| UNSAVED_CHANGES | Operation would discard unsaved modifications |

### 19.3 AAS loading and validation

| Code | Description |
| --- | --- |
| AAS_PARSE_ERROR | Invalid JSON manifest or native AAS deserialization failure |
| AAS_VALIDATION_ERROR | Native AAS metamodel validation failure |
| UNSUPPORTED_METAMODEL | Native content cannot be supported or preserved |
| UNSUPPORTED_FORMAT | Unsupported manifest format |
| UNSUPPORTED_PROFILE | Unsupported or missing application profile |
| PROFILE_VALIDATION_ERROR | Application profile constraint violation |
| INVALID_REFERENCE | Invalid, unresolved or incompatible managed reference |

### 19.4 Files and persistence

| Code | Description |
| --- | --- |
| FILE_NOT_FOUND | Required file does not exist |
| FILE_ALREADY_EXISTS | Destination already exists |
| DIRECTORY_NOT_FOUND | Required directory does not exist |
| FILE_READ_ERROR | File cannot be accessed or read |
| INVALID_FILE_PATH | File path violates resolution or persistence constraints |
| FILE_VERSION_CONFLICT | Registered path or physical alias has incompatible expected contents |
| FILE_INTEGRITY_ERROR | Version activation failed physical integrity verification |
| FILE_CHANGED_DURING_READ | File modification detected during reading |
| SAVE_DIRECTORY_MISMATCH | Save destination changes the project directory |
| AAS_WRITE_ERROR | Manifest writing or publication failed |

### 19.5 Entity management

| Code | Description |
| --- | --- |
| ENTITY_NOT_FOUND | Referenced session entity does not exist |
| INVALID_ENTITY_TYPE | Identifier refers to an unexpected entity type |
| ENTITY_REFERENCED | Native incoming references prevent deletion |
| SCENE_NOT_EMPTY | Scene contains resources |
| RESOURCE_HAS_VERSIONS | Resource contains historical or current versions |

### 19.6 Provenance and version lifecycle

| Code | Description |
| --- | --- |
| INVALID_RELATION | Invalid relationship endpoints or relationship constraint |
| DUPLICATE_RELATION | Equivalent relationship already exists |
| PROVENANCE_CYCLE | Relationship graph contains or would contain a cycle |
| VERSION_SEALED | Operation would modify sealed provenance |
| DEPENDENCY_NOT_SEALED | Required target version is not sealed |

### 19.7 Unexpected failures

| Code | Description |
| --- | --- |
| INTERNAL_ERROR | Unexpected implementation or runtime failure |

### 19.8 Error details

Error details can include:

- Parameter names.
- Expected and actual parameter types.
- Entity identifiers.
- File paths.
- Expected and observed file sizes.
- Expected and observed SHA-256 digests.
- Validation issues.
- Native operating system error codes.
- Parser error identifiers and byte positions.

For malformed manifest JSON, parser diagnostics use structured numeric fields such as `parserErrorId` and, when available, `byte`.

This avoids returning malformed input bytes through the UTF-8 JSONL protocol.

Clients must not assume that every error exposes every diagnostic field.

### 19.9 Verification statuses versus error codes

File verification statuses belong to successful verification results.

For example:

```json
{
  "id": "1",
  "ok": true,
  "result": {
    "resourceId": "resource:1",
    "valid": false,
    "versions": [
      {
        "versionId": "version:1",
        "valid": false,
        "files": [
          {
            "path": "geometry/model.ifc",
            "status": "MISSING",
            "expectedSize": 128,
            "actualSize": null,
            "expectedSha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            "actualSha256": null
          }
        ]
      }
    ]
  }
}
```

The command succeeded, but the inspected resource failed integrity verification.

Attempting to activate that version produces a command failure with `FILE_INTEGRITY_ERROR`.

Clients must distinguish protocol success from business verification success.

## 20. Client integration example

The following Python example demonstrates a complete client workflow using a persistent process.

The same protocol can be implemented in C#, C++, JavaScript or other languages capable of managing subprocess streams.

Save the example as a standalone Python script if needed.

```python
import json
import subprocess
import sys
import tempfile

from pathlib import Path


class AasClient:

    def __init__(self, executable):
        self.request_id = 0

        self.process = subprocess.Popen(
            [str(Path(executable).resolve())],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8"
        )

    def call(self, command, **params):
        self.request_id += 1

        identifier = str(self.request_id)

        request = {
            "id": identifier,
            "command": command,
            "params": params
        }

        self.process.stdin.write(
            json.dumps(
                request,
                ensure_ascii=False
            ) + "\n"
        )

        self.process.stdin.flush()

        line = self.process.stdout.readline()

        if not line:
            raise RuntimeError(
                "CLI terminated unexpectedly"
            )

        response = json.loads(line)

        if response.get("id") != identifier:
            raise RuntimeError(
                "Unexpected response identifier"
            )

        if not response["ok"]:
            error = response["error"]

            raise RuntimeError(
                f"{error['code']}: {error['message']}"
            )

        return response["result"]

    def close(self):
        try:
            if self.process.stdin:
                self.process.stdin.close()

            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        finally:
            if self.process.stdout:
                self.process.stdout.close()

    def __enter__(self):
        return self

    def __exit__(self, exception_type, exception, traceback):
        self.close()


def main():
    if len(sys.argv) != 2:
        print(
            "Usage: python example.py <aas-cli executable>"
        )

        return 1

    with tempfile.TemporaryDirectory(
        prefix="aas-cli-example-"
    ) as directory:
        root = Path(directory).resolve()

        manifest = root / "project.aas.json"

        geometry_directory = root / "geometry"
        radiation_directory = root / "radiation"

        geometry_directory.mkdir()
        radiation_directory.mkdir()

        # These files are synthetic artifacts.
        # Their domain-specific contents are not interpreted by aas-cli.

        (geometry_directory / "model-v1.ifc").write_bytes(
            b"Initial geometry"
        )

        (radiation_directory / "field-v1.raw").write_bytes(
            b"Initial radiation field"
        )

        with AasClient(sys.argv[1]) as client:
            capabilities = client.call(
                "getCapabilities"
            )

            print(capabilities)

            project = client.call(
                "create",
                path=str(manifest),
                name="Decommissioning project"
            )

            scene = client.call(
                "sceneCreate",
                name="Reactor building"
            )

            geometry = client.call(
                "resourceCreate",
                sceneId=scene["id"],
                name="Building geometry",
                type="IFC"
            )

            radiation = client.call(
                "resourceCreate",
                sceneId=scene["id"],
                name="Radiation field",
                type="RADIATION_FIELD"
            )

            geometry_v1 = client.call(
                "versionCreate",
                resourceId=geometry["id"],
                files=[
                    {
                        "path": "geometry/model-v1.ifc",
                        "contentType": "application/octet-stream",
                        "role": "MODEL"
                    }
                ]
            )

            client.call(
                "versionActivate",
                id=geometry_v1["id"]
            )

            radiation_v1 = client.call(
                "versionCreate",
                resourceId=radiation["id"],
                files=[
                    {
                        "path": "radiation/field-v1.raw",
                        "contentType": "application/octet-stream",
                        "role": "VOLUME"
                    }
                ]
            )

            client.call(
                "relationshipCreate",
                sourceId=radiation_v1["id"],
                targetId=geometry_v1["id"],
                type="http://www.w3.org/ns/prov#wasDerivedFrom"
            )

            client.call(
                "versionActivate",
                id=radiation_v1["id"]
            )

            assert client.call(
                "provenanceGetOutdated"
            ) == []

            client.call(
                "save",
                path=str(manifest)
            )

            # Register a new geometry revision at a new physical path.

            (geometry_directory / "model-v2.ifc").write_bytes(
                b"Updated geometry"
            )

            geometry_v2 = client.call(
                "versionCreate",
                resourceId=geometry["id"],
                files=[
                    {
                        "path": "geometry/model-v2.ifc",
                        "contentType": "application/octet-stream",
                        "role": "MODEL"
                    }
                ]
            )

            client.call(
                "relationshipCreate",
                sourceId=geometry_v2["id"],
                targetId=geometry_v1["id"],
                type="http://www.w3.org/ns/prov#wasRevisionOf"
            )

            client.call(
                "versionActivate",
                id=geometry_v2["id"]
            )

            outdated = client.call(
                "provenanceGetOutdated"
            )

            print("Outdated versions:")
            print(json.dumps(outdated, indent=2))

            assert len(outdated) == 1

            assert outdated[0]["versionId"] == radiation_v1["id"]

            # Physical files remain valid despite obsolescence.

            verification = client.call(
                "resourceVerifyAll"
            )

            assert verification["valid"]

            validation = client.call(
                "validate"
            )

            assert validation["valid"]

            client.call(
                "save",
                path=str(manifest)
            )

            client.call(
                "exit"
            )

        # A new process must resolve new session identifiers.

        with AasClient(sys.argv[1]) as client:
            loaded = client.call(
                "load",
                path=str(manifest)
            )

            assert loaded["aasId"] == project["aasId"]

            resources = client.call(
                "resourceGetAll"
            )

            restored_geometry = next(
                resource
                for resource in resources
                if resource["globalId"] == geometry["globalId"]
            )

            versions = client.call(
                "versionGetAll",
                resourceId=restored_geometry["id"]
            )

            assert len(versions) == 2

            assert versions[0]["sealed"]
            assert versions[1]["active"]

            print(
                "Project successfully restored"
            )

            client.call(
                "exit"
            )

    return 0


if __name__ == "__main__":
    sys.exit(main())
```

Run the example:

```bash
python3 example.py ./build/aas-cli
```

The example creates its project and synthetic artifacts in a temporary directory, which is deleted automatically after execution.

It is intended to demonstrate the protocol rather than provide a production-ready transport client.

## 21. Integration guidelines

### 21.1 Process management

Client applications should:

- Start the executable as a persistent child process.
- Redirect stdin and stdout.
- Read stderr separately or allow it to inherit the parent diagnostic stream.
- Use UTF-8 encoding.
- Send one JSON object per line.
- Flush requests immediately.
- Wait for the corresponding response before submitting dependent operations.
- Validate response envelopes and correlation identifiers.
- Apply appropriate operation-specific timeouts.
- Handle unexpected process termination.

Large response payloads must be read without fixed-size assumptions.

When stderr is redirected to a pipe, the client must drain it independently to avoid blocking the child process.

### 21.2 Project lifecycle

Recommended workflow:

```text
Start process
    -> getCapabilities
    -> create or load
    -> Read and modify project
    -> validate
    -> save
    -> exit
```

A successful `save` is the persistence boundary.

The client should provide explicit confirmation before discarding unsaved changes.

### 21.3 Entity identity

Use session identifiers for immediate API calls.

Use persistent identifiers for:

- Application database mappings.
- Cross-session references.
- User interface selections that survive loading.
- Associations with independently managed artifacts.

After loading a project, retrieve current entities and rebuild the persistent-to-session identifier mapping.

### 21.4 External artifact lifecycle

Recommended registration workflow:

```text
Generate artifact
    -> Complete physical file writes
    -> Place files at immutable version-specific paths
    -> versionCreate
    -> relationshipCreate
    -> versionActivate
    -> save
```

Do not register files that are still being written by an external service.

Do not overwrite previously registered files with new content.

The client is responsible for preserving historical versions.

### 21.5 Obsolescence handling

After activating a new version, the client can query:

```json
{"id":"1","command":"provenanceGetOutdated","params":{}}
```

The returned data can be used to:

- Mark outdated simulation results.
- Inform users about incompatible dependency selections.
- Schedule external recomputation.
- Display historical dependency information.
- Identify which versions must be restored or regenerated.

The client must determine whether and how to recompute the affected artifacts.

### 21.6 DORADO SAFE Studio integration

A typical architecture separates responsibilities between:

- Digital twin client applications.
- Geometry processing tools such as `ifc-cli`.
- External simulation services.
- Storage and exchange infrastructure.
- `aas-cli` for native AAS metadata, versioning and provenance.

The storage infrastructure must preserve external physical artifacts and their directory layout.

`aas-cli` registers the resulting files and their relationships without implementing geometry processing or scientific simulation.

## 22. Limitations

The current implementation intentionally excludes:

- General-purpose editing of arbitrary AAS environments.
- AASX packaging.
- XML manifest serialization.
- Network or REST services.
- Distributed project synchronization.
- Multiple simultaneous project sessions in one process.
- Concurrent writer coordination.
- Authentication and authorization.
- External artifact downloads or uploads.
- Automatic physical file retention.
- Version deletion and garbage collection.
- Resource movement between scenes.
- Version metadata modification.
- Automatic scientific computation.
- Automatic recomputation of outdated artifacts.
- Full W3C PROV Activity and Agent modeling.
- Digital signatures and authenticated audit history.
- Transactional guarantees spanning the manifest and external storage.
- Real-time performance guarantees.

Native AAS validation, physical file integrity and operational dependency compatibility address different concerns.

None of these mechanisms alone establishes scientific correctness or operational safety.

The client application remains responsible for domain-specific validation, storage management, access control and operational decisions.