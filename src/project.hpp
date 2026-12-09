#pragma once

#include "file.hpp"
#include "profile.hpp"
#include "protocol.hpp"
#include "provenance.hpp"
#include "relationship.hpp"
#include "resource.hpp"
#include "scene.hpp"
#include "version.hpp"

#include <algorithm>
#include <array>
#include <cerrno>
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <limits>
#include <memory>
#include <optional>
#include <string>
#include <system_error>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#else
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>
#endif

namespace aas_editor {

class AasProject final {
public:
    using EnvironmentPtr = AasProfile::EnvironmentPtr;
    using CollectionPtr = AasProfile::CollectionPtr;
    using ReferencePtr = AasProfile::ReferencePtr;
    using ClassPtr = AasProfile::ClassPtr;
    using DataType = AasProfile::DataType;

    using SceneList = std::vector<const Scene*>;
    using ResourceList = std::vector<const Resource*>;
    using VersionList = std::vector<const Version*>;
    using RelationshipList = std::vector<const Relationship*>;

    AasProject() = default;

    AasProject(const AasProject&) = delete;
    AasProject& operator=(const AasProject&) = delete;

    AasProject(AasProject&&) = delete;
    AasProject& operator=(AasProject&&) = delete;

    ~AasProject() = default;

    // Session state

    bool isLoaded() const noexcept {
        return static_cast<bool>(state_);
    }

    bool isDirty() const noexcept {
        return state_ && state_->dirty;
    }

    void requireLoaded() const {
        if (!state_) {
            throw ProtocolException(
                "NO_MODEL_LOADED",
                "No AAS project is loaded"
            );
        }
    }

    void requireDiscardPermission(
        bool discardChanges
    ) const {
        if (isDirty() && !discardChanges) {
            throw ProtocolException(
                "UNSAVED_CHANGES",
                "Project contains unsaved changes",
                json{
                    {"path", FileManager::toUtf8(state_->path)}
                }
            );
        }
    }

    void requireExit(
        bool discardChanges = false
    ) const {
        requireDiscardPermission(discardChanges);
    }

    // Project creation

    json create(
        const std::string& path,
        const std::string& name,
        const std::string& description = "",
        bool discardChanges = false
    ) {
        validateDescriptiveInput(name, description);

        requireDiscardPermission(discardChanges);

        const fs::path destination =
            normalizeManifestPath(path);

        if (manifestExists(destination)) {
            throw ProtocolException(
                "FILE_ALREADY_EXISTS",
                "Project manifest already exists",
                json{
                    {"path", FileManager::toUtf8(destination)}
                }
            );
        }

        const std::string timestamp =
            AasProfile::nowUtc();

        const EnvironmentPtr environment =
            AasProfile::createProject(
                name,
                description,
                timestamp
            );

        // Build and validate the replacement session independently.

        auto candidate = buildState(
            environment,
            destination,
            true,
            false,
            nullptr
        );

        json result = serializeProject(*candidate);

        // Replace the previous session only after successful preparation.

        state_ = std::move(candidate);

        return result;
    }

    // Project loading

    json load(
        const std::string& path,
        bool discardChanges = false
    ) {
        requireDiscardPermission(discardChanges);

        const fs::path source =
            normalizeManifestPath(path);

        if (!manifestExists(source)) {
            throw ProtocolException(
                "FILE_NOT_FOUND",
                "Project manifest does not exist",
                json{
                    {"path", FileManager::toUtf8(source)}
                }
            );
        }

        const json document =
            readManifest(source);

        const EnvironmentPtr environment =
            AasProfile::deserialize(document);

        // Loading does not inspect or hash external resource files.

        auto candidate = buildState(
            environment,
            source,
            false,
            true,
            nullptr
        );

        json result = serializeProject(*candidate);

        // Failed loading never invalidates the previous session.

        state_ = std::move(candidate);

        return result;
    }

    // Project saving

    json save(
        const std::string& path,
        bool overwrite = false
    ) {
        State& current = requireState();

        fs::path destination =
            normalizeManifestPath(path);

        if (
            !pathsEqual(
                destination.parent_path(),
                current.path.parent_path()
            )
        ) {
            throw ProtocolException(
                "SAVE_DIRECTORY_MISMATCH",
                "Manifest destination must use the current project directory",
                json{
                    {
                        "currentDirectory",
                        FileManager::toUtf8(
                            current.path.parent_path()
                        )
                    },
                    {
                        "destinationDirectory",
                        FileManager::toUtf8(
                            destination.parent_path()
                        )
                    }
                }
            );
        }

        const bool sameDestination =
            pathsEqual(
                destination,
                current.path
            );

        const bool allowReplacement =
            overwrite ||
            (
                sameDestination &&
                current.manifestEstablished
            );

        const bool destinationExists =
            manifestExists(destination);

        if (
            destinationExists &&
            !allowReplacement
        ) {
            throw ProtocolException(
                "FILE_ALREADY_EXISTS",
                "Manifest destination already exists",
                json{
                    {"path", FileManager::toUtf8(destination)}
                }
            );
        }

        // Validate the native environment without rebuilding it
        // from the simplified API representations.

        const auto definition =
            AasProfile::validateOrThrow(
                current.environment
            );

        // Prevent overwriting a managed resource file,
        // including files referenced by inactive versions.

        validateManifestReferences(
            definition,
            destination,
            true
        );

        const std::string document =
            AasProfile::serialize(
                current.environment
            ).dump(
                2,
                ' ',
                false,
                json::error_handler_t::strict
            ) + "\n";

        // Prepare the result before publishing the new manifest.

        json result =
            serializeProject(current);

        result["path"] =
            FileManager::toUtf8(destination);

        result["dirty"] = false;

        writeManifestAtomically(
            destination,
            document,
            allowReplacement
        );

        // Update the session only after successful publication.

        current.path.swap(destination);

        current.manifestEstablished = true;
        current.dirty = false;

        return result;
    }

    // Project validation

    json validate() const {
        const State& current =
            requireState();

        json result =
            AasProfile::validate(
                current.environment
            );

        if (!result.at("valid").get<bool>()) {
            return result;
        }

        try {
            const auto definition =
                AasProfile::inspect(
                    current.environment
                );

            validateManifestReferences(
                definition,
                current.path,
                false
            );
        } catch (const ProtocolException& error) {
            result["valid"] = false;

            result["issues"].push_back(
                json{
                    {"code", error.code()},
                    {"message", error.what()},
                    {
                        "path",
                        error.details().contains("path")
                            ? error.details().at("path")
                            : json(nullptr)
                    }
                }
            );
        }

        return result;
    }

    // Project metadata

    json projectGet() const {
        return serializeProject(
            requireState()
        );
    }

    json projectUpdate(
        const std::optional<std::string>& name,
        const std::optional<std::string>& description
    ) {
        State& current =
            requireState();

        validateUpdateInput(
            name,
            description
        );

        const auto information =
            current.definition.projectInformation;

        const auto nameProperty =
            AasProfile::getProperty(
                information,
                AasProfile::nameIdShort,
                DataType::kString
            );

        const auto descriptionProperty =
            AasProfile::getProperty(
                information,
                AasProfile::descriptionIdShort,
                DataType::kString
            );

        std::optional<std::wstring> newName;
        std::optional<std::wstring> newDescription;

        if (name.has_value()) {
            newName = AasProfile::toWide(*name);
        }

        if (description.has_value()) {
            newDescription = AasProfile::toWide(*description);
        }

        const bool nameChanged =
            newName.has_value() &&
            *nameProperty->value() != *newName;

        const bool descriptionChanged =
            newDescription.has_value() &&
            *descriptionProperty->value() != *newDescription;

        if (!nameChanged && !descriptionChanged) {
            return serializeProject(current);
        }

        const std::string timestamp =
            getMutationTimestamp();

        mutate([&]() {
            if (nameChanged) {
                nameProperty->set_value(
                    std::move(*newName)
                );
            }

            if (descriptionChanged) {
                descriptionProperty->set_value(
                    std::move(*newDescription)
                );
            }

            touchProject(timestamp);
        });

        return projectGet();
    }

    // Scene commands

    json sceneGetAll() const {
        const State& current =
            requireState();

        const SceneList scenes =
            orderedEntities(current.scenes);

        const ResourceList resources =
            orderedEntities(current.resources);

        json result = json::array();

        for (const Scene* scene : scenes) {
            result.push_back(
                scene->toJson(resources)
            );
        }

        return result;
    }

    json sceneGet(
        const std::string& id
    ) const {
        const State& current =
            requireState();

        return requireScene(id).toJson(
            orderedEntities(current.resources)
        );
    }

    json sceneCreate(
        const std::string& name,
        const std::string& description = ""
    ) {
        State& current =
            requireState();

        validateDescriptiveInput(
            name,
            description
        );

        const std::string globalId =
            generateUniqueGlobalId();

        const std::string timestamp =
            getMutationTimestamp();

        const auto scenes =
            current.definition.scenes;

        const auto element =
            Scene::create(
                scenes,
                globalId,
                name,
                description,
                timestamp
            );

        mutate([&]() {
            AasProfile::addElement(
                scenes,
                element
            );

            touchProject(timestamp);
        });

        return sceneGet(
            getSessionId(globalId)
        );
    }

    json sceneUpdate(
        const std::string& id,
        const std::optional<std::string>& name,
        const std::optional<std::string>& description
    ) {
        validateUpdateInput(
            name,
            description
        );

        Scene& scene =
            requireScene(id);

        const bool changed =
            descriptiveValuesChanged(
                scene.getName(),
                scene.getDescription(),
                name,
                description
            );

        if (!changed) {
            return sceneGet(id);
        }

        const std::string timestamp =
            getMutationTimestamp(&scene);

        mutate([&]() {
            scene.update(
                name,
                description
            );

            touchScene(
                scene,
                timestamp
            );
        });

        return sceneGet(id);
    }

    json sceneDelete(
        const std::string& id
    ) {
        State& current =
            requireState();

        Scene& scene =
            requireScene(id);

        scene.requireDeletable();

        requireUnreferenced(
            id,
            scene.getReference(),
            scene.getElement()
        );

        const auto parent =
            current.definition.scenes;

        const auto element =
            scene.getElement();

        const std::string timestamp =
            getMutationTimestamp(&scene);

        mutate([&]() {
            removeRequiredElement(
                parent,
                element
            );

            touchProject(timestamp);
        });

        return json::object();
    }

    // Resource commands

    json resourceGetAll(
        const std::optional<std::string>& sceneId =
            std::nullopt
    ) const {
        const State& current =
            requireState();

        const ResourceList resources =
            selectResources(sceneId);

        const VersionList versions =
            orderedEntities(current.versions);

        json result = json::array();

        for (const Resource* resource : resources) {
            result.push_back(
                resource->toJson(versions)
            );
        }

        return result;
    }

    json resourceGet(
        const std::string& id
    ) const {
        const State& current =
            requireState();

        return requireResource(id).toJson(
            orderedEntities(current.versions)
        );
    }

    json resourceCreate(
        const std::string& sceneId,
        const std::string& name,
        const std::string& type,
        const std::string& description = ""
    ) {
        Scene& scene =
            requireScene(sceneId);

        validateDescriptiveInput(
            name,
            description
        );

        if (!AasProfile::isResourceType(type)) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Invalid resource type",
                json{
                    {"field", "type"},
                    {"value", type}
                }
            );
        }

        const std::string globalId =
            generateUniqueGlobalId();

        const std::string timestamp =
            getMutationTimestamp(&scene);

        const auto resources =
            scene.getResourcesElement();

        const auto element =
            Resource::create(
                scene.getElement(),
                globalId,
                name,
                description,
                type,
                timestamp
            );

        mutate([&]() {
            AasProfile::addElement(
                resources,
                element
            );

            touchScene(
                scene,
                timestamp
            );
        });

        return resourceGet(
            getSessionId(globalId)
        );
    }

    json resourceUpdate(
        const std::string& id,
        const std::optional<std::string>& name,
        const std::optional<std::string>& description
    ) {
        validateUpdateInput(
            name,
            description
        );

        Resource& resource =
            requireResource(id);

        const bool changed =
            descriptiveValuesChanged(
                resource.getName(),
                resource.getDescription(),
                name,
                description
            );

        if (!changed) {
            return resourceGet(id);
        }

        Scene& scene =
            requireScene(
                resource.getSceneId()
            );

        const std::string timestamp =
            getMutationTimestamp(
                &scene,
                &resource
            );

        mutate([&]() {
            resource.update(
                name,
                description
            );

            touchResource(
                resource,
                scene,
                timestamp
            );
        });

        return resourceGet(id);
    }

    json resourceDelete(
        const std::string& id
    ) {
        Resource& resource =
            requireResource(id);

        resource.requireDeletable();

        requireUnreferenced(
            id,
            resource.getReference(),
            resource.getElement()
        );

        Scene& scene =
            requireScene(
                resource.getSceneId()
            );

        const auto parent =
            scene.getResourcesElement();

        const auto element =
            resource.getElement();

        const std::string timestamp =
            getMutationTimestamp(
                &scene,
                &resource
            );

        mutate([&]() {
            removeRequiredElement(
                parent,
                element
            );

            touchScene(
                scene,
                timestamp
            );
        });

        return json::object();
    }

    json resourceVerify(
        const std::string& id,
        const std::optional<std::string>& versionId =
            std::nullopt
    ) const {
        const State& current =
            requireState();

        const Resource& resource =
            requireResource(id);

        if (versionId.has_value()) {
            const Version& version =
                requireVersion(*versionId);

            resource.requireOwnedVersion(version);
        }

        return resource.verify(
            current.path,
            orderedEntities(current.versions),
            versionId
        ).toJson();
    }

    json resourceVerifyAll(
        const std::optional<std::string>& sceneId =
            std::nullopt
    ) const {
        const State& current =
            requireState();

        const ResourceList resources =
            selectResources(sceneId);

        const VersionList versions =
            orderedEntities(current.versions);

        json results = json::array();

        bool valid = true;

        for (const Resource* resource : resources) {
            const ResourceVerification verification =
                resource->verify(
                    current.path,
                    versions
                );

            if (!verification.isValid()) {
                valid = false;
            }

            results.push_back(
                verification.toJson()
            );
        }

        return json{
            {"valid", valid},
            {"resources", std::move(results)}
        };
    }

    // Version commands

    json versionGetAll(
        const std::string& resourceId
    ) const {
        const State& current =
            requireState();

        const Resource& resource =
            requireResource(resourceId);

        const auto versions =
            resource.getVersions(
                orderedEntities(current.versions)
            );

        json result = json::array();

        for (const Version* version : versions) {
            result.push_back(
                version->toJson()
            );
        }

        return result;
    }

    json versionGet(
        const std::string& id
    ) const {
        return requireVersion(id).toJson();
    }

    json versionCreate(
        const std::string& resourceId,
        const std::vector<FileInput>& files,
        const std::string& description = "",
        const std::optional<std::string>& createdBy =
            std::nullopt
    ) {
        State& current =
            requireState();

        Resource& resource =
            requireResource(resourceId);

        Scene& scene =
            requireScene(
                resource.getSceneId()
            );

        const std::string globalId =
            generateUniqueGlobalId();

        const std::string timestamp =
            getMutationTimestamp(
                &scene,
                &resource
            );

        const auto existingFiles =
            getAllRegisteredFiles();

        // All file reads, metadata validation and conflict detection
        // happen before insertion into the native model.

        const auto element =
            Version::prepareCreation(
                current.path,
                resource.getElement(),
                globalId,
                description,
                createdBy,
                timestamp,
                files,
                existingFiles
            );

        const auto parent =
            resource.getVersionsElement();

        mutate([&]() {
            AasProfile::addElement(
                parent,
                element
            );

            touchResource(
                resource,
                scene,
                timestamp
            );
        });

        return versionGet(
            getSessionId(globalId)
        );
    }

    json versionActivate(
        const std::string& id
    ) {
        State& current =
            requireState();

        const Version& version =
            requireVersion(id);

        Resource& resource =
            requireResource(
                version.getResourceId()
            );

        Scene& scene =
            requireScene(
                resource.getSceneId()
            );

        resource.requireOwnedVersion(version);

        // Activation always verifies physical file integrity,
        // even when the version is already active.

        version.requireValidFiles(
            current.path
        );

        current.provenance->requireSealedDependencies(
            id
        );

        if (version.isActive()) {
            if (!version.isSealed()) {
                throw ProtocolException(
                    "PROFILE_VALIDATION_ERROR",
                    "Active version must be sealed",
                    json{
                        {"versionId", id}
                    }
                );
            }

            return version.toJson();
        }

        const auto element =
            version.getElement();

        const auto activeVersion =
            resource.getActiveVersionElement();

        const auto reference =
            cloneReference(
                version.getReference()
            );

        const auto sealedProperty =
            AasProfile::getProperty(
                element,
                AasProfile::sealedIdShort,
                DataType::kBoolean
            );

        const std::string timestamp =
            getMutationTimestamp(
                &scene,
                &resource
            );

        // Once sealed, a version can never become unsealed again.
        // Previously active versions retain their original sealed state.

        mutate([&]() {
            sealedProperty->set_value(
                std::wstring(L"true")
            );

            AasProfile::setReferenceValue(
                activeVersion,
                reference
            );

            touchResource(
                resource,
                scene,
                timestamp
            );
        });

        return versionGet(id);
    }

    // Relationship commands

    json relationshipGetAll(
        const std::optional<std::string>& sourceId =
            std::nullopt,
        const std::optional<std::string>& targetId =
            std::nullopt
    ) const {
        const State& current =
            requireState();

        if (sourceId.has_value()) {
            static_cast<void>(
                requireVersion(*sourceId)
            );
        }

        if (targetId.has_value()) {
            static_cast<void>(
                requireVersion(*targetId)
            );
        }

        const auto relationships =
            current.provenance->getRelationships(
                sourceId,
                targetId
            );

        json result = json::array();

        for (
            const Relationship* relationship :
            relationships
        ) {
            result.push_back(
                relationship->toJson()
            );
        }

        return result;
    }

    json relationshipGet(
        const std::string& id
    ) const {
        return requireRelationship(id).toJson();
    }

    json relationshipCreate(
        const std::string& sourceId,
        const std::string& targetId,
        const std::string& type
    ) {
        State& current =
            requireState();

        const Version& source =
            requireVersion(sourceId);

        const Version& target =
            requireVersion(targetId);

        current.provenance->validateRelationshipCreation(
            source,
            target,
            type
        );

        Resource& sourceResource =
            requireResource(
                source.getResourceId()
            );

        Scene& sourceScene =
            requireScene(
                sourceResource.getSceneId()
            );

        const std::string globalId =
            generateUniqueGlobalId();

        const auto relationship =
            Relationship::create(
                current.definition.provenance,
                globalId,
                source,
                target,
                type
            );

        const auto parent =
            current.definition.relationships;

        const std::string timestamp =
            getMutationTimestamp(
                &sourceScene,
                &sourceResource
            );

        mutate([&]() {
            AasProfile::addElement(
                parent,
                relationship
            );

            touchResource(
                sourceResource,
                sourceScene,
                timestamp
            );
        });

        return relationshipGet(
            getSessionId(globalId)
        );
    }

    json relationshipUpdate(
        const std::string& id,
        const std::optional<std::string>& targetId,
        const std::optional<std::string>& type
    ) {
        State& current =
            requireState();

        Relationship& relationship =
            requireRelationship(id);

        if (
            !targetId.has_value() &&
            !type.has_value()
        ) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "At least one editable relationship field must be provided",
                json{
                    {"relationshipId", id}
                }
            );
        }

        const Version* target =
            targetId.has_value()
                ? &requireVersion(*targetId)
                : nullptr;

        current.provenance->validateRelationshipUpdate(
            relationship,
            target,
            type
        );

        const bool targetChanged =
            target &&
            target->getId() != relationship.getTargetId();

        const bool typeChanged =
            type.has_value() &&
            *type != relationship.getType();

        if (!targetChanged && !typeChanged) {
            return relationship.toJson();
        }

        const Version& source =
            requireVersion(
                relationship.getSourceId()
            );

        Resource& sourceResource =
            requireResource(
                source.getResourceId()
            );

        Scene& sourceScene =
            requireScene(
                sourceResource.getSceneId()
            );

        const std::string timestamp =
            getMutationTimestamp(
                &sourceScene,
                &sourceResource
            );

        mutate([&]() {
            relationship.update(
                target,
                type
            );

            touchResource(
                sourceResource,
                sourceScene,
                timestamp
            );
        });

        return relationshipGet(id);
    }

    json relationshipDelete(
        const std::string& id
    ) {
        State& current =
            requireState();

        Relationship& relationship =
            requireRelationship(id);

        relationship.requireDeletable();

        requireUnreferenced(
            id,
            relationship.getReference(),
            relationship.getElement()
        );

        const Version& source =
            requireVersion(
                relationship.getSourceId()
            );

        Resource& sourceResource =
            requireResource(
                source.getResourceId()
            );

        Scene& sourceScene =
            requireScene(
                sourceResource.getSceneId()
            );

        const auto parent =
            current.definition.relationships;

        const auto element =
            relationship.getElement();

        const std::string timestamp =
            getMutationTimestamp(
                &sourceScene,
                &sourceResource
            );

        mutate([&]() {
            removeRequiredElement(
                parent,
                element
            );

            touchResource(
                sourceResource,
                sourceScene,
                timestamp
            );
        });

        return json::object();
    }

    // Provenance commands

    json provenanceGetAncestors(
        const std::string& id,
        bool recursive = true
    ) const {
        const State& current =
            requireState();

        static_cast<void>(
            requireVersion(id)
        );

        return current.provenance->getAncestors(
            id,
            recursive
        ).toJson();
    }

    json provenanceGetDescendants(
        const std::string& id,
        bool recursive = true
    ) const {
        const State& current =
            requireState();

        static_cast<void>(
            requireVersion(id)
        );

        return current.provenance->getDescendants(
            id,
            recursive
        ).toJson();
    }

    json provenanceGetOutdated(
        const std::optional<std::string>& sceneId =
            std::nullopt
    ) const {
        const State& current =
            requireState();

        if (sceneId.has_value()) {
            static_cast<void>(
                requireScene(*sceneId)
            );
        }

        // The provenance graph always contains the entire project.
        // The scene filter applies only to returned outdated versions.

        return current.provenance->getOutdatedJson(
            orderedEntities(current.resources),
            sceneId
        );
    }

private:
    // Entity index types

    template<typename Entity>
    using EntityIndex = std::unordered_map<
        std::string,
        std::unique_ptr<Entity>
    >;

    // Loaded project state

    struct State {
        EnvironmentPtr environment;

        AasProfile::ProjectDefinition definition;

        fs::path path;

        bool dirty = false;

        // Distinguishes a loaded or saved manifest from a path
        // that has only been reserved by the create command.

        bool manifestEstablished = false;

        EntityIndex<Scene> scenes;
        EntityIndex<Resource> resources;
        EntityIndex<Version> versions;
        EntityIndex<Relationship> relationships;

        std::unordered_map<
            std::string,
            std::string
        > globalToSession;

        std::unordered_map<
            std::string,
            std::string
        > sessionToGlobal;

        std::unordered_map<
            std::string,
            std::string
        > sessionTypes;

        // Declared last so the graph is destroyed before its indexes.

        std::unique_ptr<Provenance> provenance;
    };

    std::unique_ptr<State> state_;

    // Counters survive every session replacement and invalidation.

    std::unordered_map<
        std::string,
        std::uint64_t
    > sessionCounters_;

    // Prevent persistent identifier reuse within the process.

    std::unordered_set<
        std::string
    > issuedGlobalIds_;

    // Session access

    State& requireState() {
        requireLoaded();

        return *state_;
    }

    const State& requireState() const {
        requireLoaded();

        return *state_;
    }

    // Session identifier generation

    std::string generateSessionId(
        const std::string& type
    ) {
        auto& counter =
            sessionCounters_[type];

        if (
            counter ==
            (std::numeric_limits<std::uint64_t>::max)()
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Session identifier limit reached",
                json{
                    {"type", type}
                }
            );
        }

        ++counter;

        return type + ":" + std::to_string(counter);
    }

    std::string generateUniqueGlobalId() {
        for (std::size_t attempt = 0; attempt < 128; ++attempt) {
            const std::string identifier =
                AasProfile::generateGlobalId();

            if (
                issuedGlobalIds_.insert(
                    identifier
                ).second
            ) {
                return identifier;
            }
        }

        throw ProtocolException(
            "INTERNAL_ERROR",
            "Unable to allocate a unique persistent identifier"
        );
    }

    std::string registerEntity(
        State& state,
        const std::string& globalId,
        const std::string& type,
        const State* previous
    ) {
        std::string sessionId;

        // Existing objects retain their session identifiers during
        // index reconstruction, but not during create or load.

        if (previous) {
            const auto existing =
                previous->globalToSession.find(
                    globalId
                );

            if (
                existing !=
                previous->globalToSession.end()
            ) {
                sessionId = existing->second;

                const auto existingType =
                    previous->sessionTypes.find(
                        sessionId
                    );

                if (
                    existingType ==
                        previous->sessionTypes.end() ||
                    existingType->second != type
                ) {
                    throw ProtocolException(
                        "INTERNAL_ERROR",
                        "Persistent entity type changed unexpectedly",
                        json{
                            {"globalId", globalId}
                        }
                    );
                }
            }
        }

        if (sessionId.empty()) {
            sessionId =
                generateSessionId(type);
        }

        if (
            !state.globalToSession.emplace(
                globalId,
                sessionId
            ).second
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Duplicate persistent identifier in session index",
                json{
                    {"globalId", globalId}
                }
            );
        }

        if (
            !state.sessionToGlobal.emplace(
                sessionId,
                globalId
            ).second
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Duplicate session identifier",
                json{
                    {"id", sessionId}
                }
            );
        }

        if (
            !state.sessionTypes.emplace(
                sessionId,
                type
            ).second
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Duplicate session entity type entry",
                json{
                    {"id", sessionId}
                }
            );
        }

        issuedGlobalIds_.insert(
            globalId
        );

        return sessionId;
    }

    std::string getSessionId(
        const std::string& globalId
    ) const {
        return resolveSessionId(
            requireState(),
            globalId
        );
    }

    static std::string resolveSessionId(
        const State& state,
        const std::string& globalId
    ) {
        const auto iterator =
            state.globalToSession.find(
                globalId
            );

        if (
            iterator ==
            state.globalToSession.end()
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Persistent identifier is missing from the session index",
                json{
                    {"globalId", globalId}
                }
            );
        }

        return iterator->second;
    }

    // Native identifier registration

    void registerNativeIdentifiers(
        const EnvironmentPtr& environment
    ) {
        const ClassPtr root =
            environment;

        for (
            const auto& element :
            aas::iteration::Descent(root)
        ) {
            const auto identifiable =
                std::dynamic_pointer_cast<
                    aas::types::IIdentifiable
                >(element);

            if (identifiable) {
                issuedGlobalIds_.insert(
                    AasProfile::toUtf8(
                        identifiable->id()
                    )
                );
            }
        }

        const auto shell =
            AasProfile::getProjectShell(
                environment
            );

        const auto& asset =
            shell->asset_information();

        if (
            asset &&
            asset->global_asset_id().has_value()
        ) {
            issuedGlobalIds_.insert(
                AasProfile::toUtf8(
                    *asset->global_asset_id()
                )
            );
        }
    }

    // Session construction

    std::unique_ptr<State> buildState(
        const EnvironmentPtr& environment,
        const fs::path& path,
        bool dirty,
        bool manifestEstablished,
        const State* previous
    ) {
        auto result =
            std::make_unique<State>();

        result->environment =
            environment;

        result->definition =
            AasProfile::validateOrThrow(
                environment
            );

        result->path = path;

        result->dirty = dirty;

        result->manifestEstablished =
            manifestEstablished;

        validateManifestReferences(
            result->definition,
            path,
            false
        );

        registerNativeIdentifiers(
            environment
        );

        reserveIndexes(
            *result
        );

        buildSceneIndex(
            *result,
            previous
        );

        buildResourceIndex(
            *result,
            previous
        );

        buildVersionIndex(
            *result,
            previous
        );

        buildRelationshipIndex(
            *result,
            previous
        );

        result->provenance =
            std::make_unique<Provenance>(
                orderedEntities(result->versions),
                orderedEntities(result->relationships)
            );

        result->provenance->requireAcyclic();

        return result;
    }

    static void reserveIndexes(
        State& state
    ) {
        const auto sceneCount =
            state.definition.sceneDefinitions.size();

        const auto resourceCount =
            state.definition.resourceDefinitions.size();

        const auto versionCount =
            state.definition.versionDefinitions.size();

        const auto relationshipCount =
            state.definition.relationshipDefinitions.size();

        const auto total =
            sceneCount +
            resourceCount +
            versionCount +
            relationshipCount;

        state.scenes.reserve(sceneCount);
        state.resources.reserve(resourceCount);
        state.versions.reserve(versionCount);
        state.relationships.reserve(relationshipCount);

        state.globalToSession.reserve(total);
        state.sessionToGlobal.reserve(total);
        state.sessionTypes.reserve(total);
    }

    void buildSceneIndex(
        State& state,
        const State* previous
    ) {
        for (
            const auto& definition :
            state.definition.sceneDefinitions
        ) {
            const std::string id =
                registerEntity(
                    state,
                    definition.globalId,
                    "scene",
                    previous
                );

            auto scene =
                std::make_unique<Scene>(
                    id,
                    definition,
                    state.definition.scenes
                );

            state.scenes.emplace(
                id,
                std::move(scene)
            );
        }
    }

    void buildResourceIndex(
        State& state,
        const State* previous
    ) {
        for (
            const auto& definition :
            state.definition.resourceDefinitions
        ) {
            const std::string sceneId =
                resolveSessionId(
                    state,
                    definition.sceneGlobalId
                );

            const Scene& scene =
                getIndexedEntity(
                    state,
                    state.scenes,
                    sceneId,
                    "scene"
                );

            const std::string id =
                registerEntity(
                    state,
                    definition.globalId,
                    "resource",
                    previous
                );

            auto resource =
                std::make_unique<Resource>(
                    id,
                    sceneId,
                    definition,
                    scene.getElement(),
                    state.definition.scenes
                );

            state.resources.emplace(
                id,
                std::move(resource)
            );
        }
    }

    void buildVersionIndex(
        State& state,
        const State* previous
    ) {
        for (
            const auto& definition :
            state.definition.versionDefinitions
        ) {
            const std::string resourceId =
                resolveSessionId(
                    state,
                    definition.resourceGlobalId
                );

            const Resource& resource =
                getIndexedEntity(
                    state,
                    state.resources,
                    resourceId,
                    "resource"
                );

            const std::string id =
                registerEntity(
                    state,
                    definition.globalId,
                    "version",
                    previous
                );

            auto version =
                std::make_unique<Version>(
                    id,
                    resourceId,
                    definition,
                    resource.getElement()
                );

            state.versions.emplace(
                id,
                std::move(version)
            );
        }
    }

    void buildRelationshipIndex(
        State& state,
        const State* previous
    ) {
        for (
            const auto& definition :
            state.definition.relationshipDefinitions
        ) {
            const std::string sourceId =
                resolveSessionId(
                    state,
                    definition.sourceGlobalId
                );

            const std::string targetId =
                resolveSessionId(
                    state,
                    definition.targetGlobalId
                );

            const Version& source =
                getIndexedEntity(
                    state,
                    state.versions,
                    sourceId,
                    "version"
                );

            const Version& target =
                getIndexedEntity(
                    state,
                    state.versions,
                    targetId,
                    "version"
                );

            const std::string id =
                registerEntity(
                    state,
                    definition.globalId,
                    "relationship",
                    previous
                );

            auto relationship =
                std::make_unique<Relationship>(
                    id,
                    definition,
                    source,
                    target,
                    state.definition.provenance
                );

            state.relationships.emplace(
                id,
                std::move(relationship)
            );
        }
    }

    // Indexed entity access

    template<typename Entity>
    static Entity& getIndexedEntity(
        const State& state,
        const EntityIndex<Entity>& index,
        const std::string& id,
        const std::string& expectedType
    ) {
        const auto iterator =
            index.find(id);

        if (iterator != index.end()) {
            if (!iterator->second) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Entity index contains a null entry",
                    json{
                        {"id", id}
                    }
                );
            }

            return *iterator->second;
        }

        const auto actualType =
            state.sessionTypes.find(id);

        if (
            actualType !=
            state.sessionTypes.end()
        ) {
            throw ProtocolException(
                "INVALID_ENTITY_TYPE",
                "Entity does not have the expected type",
                json{
                    {"id", id},
                    {"expectedType", expectedType},
                    {"actualType", actualType->second}
                }
            );
        }

        throw ProtocolException(
            "ENTITY_NOT_FOUND",
            "Entity not found in the current session",
            json{
                {"id", id},
                {"expectedType", expectedType}
            }
        );
    }

    Scene& requireScene(
        const std::string& id
    ) {
        State& current =
            requireState();

        return getIndexedEntity(
            current,
            current.scenes,
            id,
            "scene"
        );
    }

    const Scene& requireScene(
        const std::string& id
    ) const {
        const State& current =
            requireState();

        return getIndexedEntity(
            current,
            current.scenes,
            id,
            "scene"
        );
    }

    Resource& requireResource(
        const std::string& id
    ) {
        State& current =
            requireState();

        return getIndexedEntity(
            current,
            current.resources,
            id,
            "resource"
        );
    }

    const Resource& requireResource(
        const std::string& id
    ) const {
        const State& current =
            requireState();

        return getIndexedEntity(
            current,
            current.resources,
            id,
            "resource"
        );
    }

    const Version& requireVersion(
        const std::string& id
    ) const {
        const State& current =
            requireState();

        return getIndexedEntity(
            current,
            current.versions,
            id,
            "version"
        );
    }

    Relationship& requireRelationship(
        const std::string& id
    ) {
        State& current =
            requireState();

        return getIndexedEntity(
            current,
            current.relationships,
            id,
            "relationship"
        );
    }

    const Relationship& requireRelationship(
        const std::string& id
    ) const {
        const State& current =
            requireState();

        return getIndexedEntity(
            current,
            current.relationships,
            id,
            "relationship"
        );
    }

    // Deterministic entity ordering

    template<typename Entity>
    static std::vector<const Entity*> orderedEntities(
        const EntityIndex<Entity>& index
    ) {
        std::vector<const Entity*> result;

        result.reserve(index.size());

        for (const auto& item : index) {
            if (!item.second) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Entity index contains a null entry",
                    json{
                        {"id", item.first}
                    }
                );
            }

            result.push_back(
                item.second.get()
            );
        }

        std::sort(
            result.begin(),
            result.end(),
            [](const Entity* first,
               const Entity* second) {
                return
                    first->getGlobalId() <
                    second->getGlobalId();
            }
        );

        return result;
    }

    ResourceList selectResources(
        const std::optional<std::string>& sceneId
    ) const {
        const State& current =
            requireState();

        const ResourceList resources =
            orderedEntities(
                current.resources
            );

        if (!sceneId.has_value()) {
            return resources;
        }

        const Scene& scene =
            requireScene(*sceneId);

        return scene.getResources(
            resources
        );
    }

    // Mutation coordination

    template<typename Mutation>
    void mutate(
        Mutation&& mutation
    ) {
        State& current =
            requireState();

        try {
            // Callers must complete business validation and external
            // file operations before entering this mutation boundary.

            std::forward<Mutation>(
                mutation
            )();

            // Reinspect the same native environment and rebuild its
            // simplified indexes while preserving existing session IDs.

            auto replacement =
                buildState(
                    current.environment,
                    current.path,
                    true,
                    current.manifestEstablished,
                    &current
                );

            state_ =
                std::move(replacement);
        } catch (const ProtocolException& error) {
            // Once mutation has started, coherence cannot be guaranteed
            // if an unexpected exception interrupts the operation.

            state_.reset();

            throw ProtocolException(
                "INTERNAL_ERROR",
                "Project session invalidated after a failed mutation",
                json{
                    {"sessionInvalidated", true},
                    {"causeCode", error.code()},
                    {"cause", error.what()},
                    {"causeDetails", error.details()}
                }
            );
        } catch (const std::exception& error) {
            state_.reset();

            throw ProtocolException(
                "INTERNAL_ERROR",
                "Project session invalidated after a failed mutation",
                json{
                    {"sessionInvalidated", true},
                    {"cause", error.what()}
                }
            );
        } catch (...) {
            state_.reset();

            throw ProtocolException(
                "INTERNAL_ERROR",
                "Project session invalidated after an unknown mutation failure",
                json{
                    {"sessionInvalidated", true}
                }
            );
        }
    }

    // Descriptive input validation

    static void validateDescriptiveInput(
        const std::string& name,
        const std::string& description
    ) {
        if (
            name.empty() ||
            !AasProfile::isSerializableString(name)
        ) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Name must be a non-empty serializable string",
                json{
                    {"field", "name"}
                }
            );
        }

        if (
            !AasProfile::isSerializableString(
                description
            )
        ) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Invalid description",
                json{
                    {"field", "description"}
                }
            );
        }
    }

    static void validateUpdateInput(
        const std::optional<std::string>& name,
        const std::optional<std::string>& description
    ) {
        if (
            !name.has_value() &&
            !description.has_value()
        ) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "At least one editable field must be provided"
            );
        }

        if (name.has_value()) {
            if (
                name->empty() ||
                !AasProfile::isSerializableString(
                    *name
                )
            ) {
                throw ProtocolException(
                    "INVALID_PARAMETERS",
                    "Name must be a non-empty serializable string",
                    json{
                        {"field", "name"}
                    }
                );
            }
        }

        if (
            description.has_value() &&
            !AasProfile::isSerializableString(
                *description
            )
        ) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Invalid description",
                json{
                    {"field", "description"}
                }
            );
        }
    }

    static bool descriptiveValuesChanged(
        const std::string& currentName,
        const std::string& currentDescription,
        const std::optional<std::string>& name,
        const std::optional<std::string>& description
    ) {
        return
            (
                name.has_value() &&
                *name != currentName
            ) ||
            (
                description.has_value() &&
                *description != currentDescription
            );
    }

    // Modification timestamp coordination

    std::string getMutationTimestamp(
        const Scene* scene = nullptr,
        const Resource* resource = nullptr
    ) const {
        const State& current =
            requireState();

        std::string timestamp =
            AasProfile::nowUtc();

        const std::string projectTimestamp =
            AasProfile::readProperty(
                current.definition.projectInformation,
                AasProfile::updatedAtIdShort,
                DataType::kDateTime
            );

        timestamp =
            std::max(
                timestamp,
                projectTimestamp
            );

        if (scene) {
            timestamp =
                std::max(
                    timestamp,
                    scene->getUpdatedAt()
                );
        }

        if (resource) {
            timestamp =
                std::max(
                    timestamp,
                    resource->getUpdatedAt()
                );
        }

        // Avoid moving persisted timestamps backwards if the
        // operating system clock has been adjusted.

        return timestamp;
    }

    void touchProject(
        const std::string& timestamp
    ) {
        State& current =
            requireState();

        AasProfile::writeProperty(
            current.definition.projectInformation,
            AasProfile::updatedAtIdShort,
            timestamp,
            DataType::kDateTime
        );
    }

    void touchScene(
        Scene& scene,
        const std::string& timestamp
    ) {
        scene.setUpdatedAt(timestamp);

        touchProject(timestamp);
    }

    void touchResource(
        Resource& resource,
        Scene& scene,
        const std::string& timestamp
    ) {
        resource.setUpdatedAt(timestamp);

        touchScene(
            scene,
            timestamp
        );
    }

    // Reference protection

    void requireUnreferenced(
        const std::string& id,
        const ReferencePtr& reference,
        const ClassPtr& excludedSubtree
    ) const {
        const State& current =
            requireState();

        if (
            AasProfile::hasIncomingReference(
                current.environment,
                reference,
                excludedSubtree
            )
        ) {
            throw ProtocolException(
                "ENTITY_REFERENCED",
                "Entity cannot be deleted because a native reference depends on it",
                json{
                    {"id", id}
                }
            );
        }
    }

    template<typename ParentPtr>
    static void removeRequiredElement(
        const ParentPtr& parent,
        const AasProfile::ElementPtr& element
    ) {
        if (
            !AasProfile::removeElement(
                parent,
                element
            )
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Native element could not be removed from its owner"
            );
        }
    }

    static ReferencePtr cloneReference(
        const ReferencePtr& reference
    ) {
        if (
            !reference ||
            reference->type() !=
                AasProfile::ReferenceType::kModelReference
        ) {
            throw ProtocolException(
                "INVALID_REFERENCE",
                "Expected a model reference"
            );
        }

        AasProfile::KeyList keys;

        keys.reserve(
            reference->keys().size()
        );

        for (const auto& key : reference->keys()) {
            if (!key) {
                throw ProtocolException(
                    "INVALID_REFERENCE",
                    "Model reference contains a null key"
                );
            }

            keys.push_back(
                AasProfile::createKey(
                    key->type(),
                    AasProfile::toUtf8(
                        key->value()
                    )
                )
            );
        }

        return AasProfile::createModelReference(
            keys
        );
    }

    // Registered resource file access

    std::vector<FileInfo> getAllRegisteredFiles() const {
        const State& current =
            requireState();

        std::vector<FileInfo> result;

        for (
            const Version* version :
            orderedEntities(current.versions)
        ) {
            auto files =
                version->getFiles();

            for (auto& file : files) {
                result.push_back(
                    std::move(file)
                );
            }
        }

        return result;
    }

    // Project JSON representation

    static json serializeProject(
        const State& state
    ) {
        const auto& shell =
            state.definition.shell;

        const auto& information =
            state.definition.projectInformation;

        const auto& asset =
            shell->asset_information();

        json sceneIds = json::array();

        for (
            const Scene* scene :
            orderedEntities(state.scenes)
        ) {
            sceneIds.push_back(
                scene->getId()
            );
        }

        return json{
            {
                "aasId",
                AasProfile::toUtf8(
                    shell->id()
                )
            },
            {
                "globalAssetId",
                AasProfile::toUtf8(
                    *asset->global_asset_id()
                )
            },
            {
                "name",
                AasProfile::readProperty(
                    information,
                    AasProfile::nameIdShort
                )
            },
            {
                "description",
                AasProfile::readProperty(
                    information,
                    AasProfile::descriptionIdShort
                )
            },
            {
                "createdAt",
                AasProfile::readProperty(
                    information,
                    AasProfile::createdAtIdShort,
                    DataType::kDateTime
                )
            },
            {
                "updatedAt",
                AasProfile::readProperty(
                    information,
                    AasProfile::updatedAtIdShort,
                    DataType::kDateTime
                )
            },
            {
                "sceneIds",
                std::move(sceneIds)
            },
            {
                "path",
                FileManager::toUtf8(
                    state.path
                )
            },
            {"dirty", state.dirty}
        };
    }

    // Manifest path handling

    static fs::path normalizeManifestPath(
        const std::string& path
    ) {
        if (
            path.empty() ||
            path.find('\0') != std::string::npos
        ) {
            throw ProtocolException(
                "INVALID_FILE_PATH",
                "Manifest path must be a non-empty filesystem path",
                json{
                    {"path", path}
                }
            );
        }

        fs::path input;

        try {
            input =
                FileManager::fromUtf8(path);
        } catch (const std::exception&) {
            throw ProtocolException(
                "INVALID_FILE_PATH",
                "Invalid UTF-8 manifest path",
                json{
                    {"path", path}
                }
            );
        }

        if (
            input.filename().empty() ||
            input.filename() == "." ||
            input.filename() == ".."
        ) {
            throw ProtocolException(
                "INVALID_FILE_PATH",
                "Manifest path must reference a file",
                json{
                    {"path", path}
                }
            );
        }

        const fs::path root =
            FileManager::getProjectRoot(input);

        const fs::path result =
            root / input.filename();

        std::string extension =
            FileManager::toUtf8(
                result.extension()
            );

        for (char& character : extension) {
            if (
                character >= 'A' &&
                character <= 'Z'
            ) {
                character = static_cast<char>(
                    character - 'A' + 'a'
                );
            }
        }

        if (
            extension == ".aasx" ||
            extension == ".xml"
        ) {
            throw ProtocolException(
                "UNSUPPORTED_FORMAT",
                "Only JSON AAS manifests are supported",
                json{
                    {"path", path}
                }
            );
        }

        return result;
    }

    static bool manifestExists(
        const fs::path& path
    ) {
        std::error_code error;

        const fs::file_status status =
            fs::symlink_status(
                path,
                error
            );

        if (error) {
            if (
                error ==
                std::make_error_condition(
                    std::errc::no_such_file_or_directory
                )
            ) {
                return false;
            }

            throw ProtocolException(
                "FILE_READ_ERROR",
                "Cannot inspect manifest path",
                json{
                    {"path", FileManager::toUtf8(path)},
                    {"reason", error.message()}
                }
            );
        }

        if (
            status.type() ==
            fs::file_type::not_found
        ) {
            return false;
        }

        if (
            fs::is_symlink(status) ||
            !fs::is_regular_file(status)
        ) {
            throw ProtocolException(
                "INVALID_FILE_PATH",
                "Manifest must reference a regular non-symbolic-link file",
                json{
                    {"path", FileManager::toUtf8(path)}
                }
            );
        }

#ifdef _WIN32
        const DWORD attributes =
            GetFileAttributesW(
                path.c_str()
            );

        if (
            attributes ==
            INVALID_FILE_ATTRIBUTES
        ) {
            throw ProtocolException(
                "FILE_READ_ERROR",
                "Cannot inspect manifest file attributes",
                json{
                    {"path", FileManager::toUtf8(path)},
                    {"nativeCode", GetLastError()}
                }
            );
        }

        if (
            attributes &
            FILE_ATTRIBUTE_REPARSE_POINT
        ) {
            throw ProtocolException(
                "INVALID_FILE_PATH",
                "Manifest cannot be a Windows reparse point",
                json{
                    {"path", FileManager::toUtf8(path)}
                }
            );
        }
#endif

        return true;
    }

    // Path comparison

    static bool pathsEqual(
        const fs::path& first,
        const fs::path& second
    ) {
#ifdef _WIN32
        const std::wstring left =
            first.lexically_normal().native();

        const std::wstring right =
            second.lexically_normal().native();

        const auto maximum =
            static_cast<std::size_t>(
                (std::numeric_limits<int>::max)()
            );

        if (
            left.size() > maximum ||
            right.size() > maximum
        ) {
            return false;
        }

        return CompareStringOrdinal(
            left.c_str(),
            static_cast<int>(left.size()),
            right.c_str(),
            static_cast<int>(right.size()),
            TRUE
        ) == CSTR_EQUAL;
#else
        return
            first.lexically_normal() ==
            second.lexically_normal();
#endif
    }

    // Manifest and resource path conflict protection

    static void validateManifestReferences(
        const AasProfile::ProjectDefinition& definition,
        const fs::path& manifestPath,
        bool inspectPhysicalAliases
    ) {
        const fs::path root =
            manifestPath.parent_path();

        for (
            const auto& version :
            definition.versionDefinitions
        ) {
            const auto files =
                FileManager::readFileEntries(
                    version.element
                );

            for (const auto& file : files) {
                const fs::path resourcePath =
                    (
                        root /
                        FileManager::fromUtf8(file.path)
                    ).lexically_normal();

                bool sameFile =
                    pathsEqual(
                        resourcePath,
                        manifestPath
                    );

                if (
                    !sameFile &&
                    inspectPhysicalAliases
                ) {
                    std::error_code error;

                    const bool equivalent =
                        fs::equivalent(
                            resourcePath,
                            manifestPath,
                            error
                        );

                    sameFile =
                        !error && equivalent;
                }

                if (sameFile) {
                    throw ProtocolException(
                        "INVALID_FILE_PATH",
                        "Manifest path conflicts with a registered resource file",
                        json{
                            {"path", file.path},
                            {
                                "manifestPath",
                                FileManager::toUtf8(
                                    manifestPath
                                )
                            },
                            {
                                "versionGlobalId",
                                version.globalId
                            }
                        }
                    );
                }
            }
        }
    }

    // Manifest reading

    static json readManifest(
        const fs::path& path
    ) {
        std::ifstream stream(
            path,
            std::ios::binary
        );

        if (!stream.is_open()) {
            throw ProtocolException(
                "FILE_READ_ERROR",
                "Cannot open project manifest",
                json{
                    {"path", FileManager::toUtf8(path)}
                }
            );
        }

        std::string content;

        std::vector<char> buffer(
            64 * 1024
        );

        while (true) {
            stream.read(
                buffer.data(),
                static_cast<std::streamsize>(
                    buffer.size()
                )
            );

            const std::streamsize count =
                stream.gcount();

            if (count > 0) {
                content.append(
                    buffer.data(),
                    static_cast<std::size_t>(
                        count
                    )
                );
            }

            if (stream.bad()) {
                throw ProtocolException(
                    "FILE_READ_ERROR",
                    "Cannot read project manifest",
                    json{
                        {"path", FileManager::toUtf8(path)}
                    }
                );
            }

            if (stream.eof()) {
                break;
            }

            if (stream.fail()) {
                throw ProtocolException(
                    "FILE_READ_ERROR",
                    "Manifest read operation failed",
                    json{
                        {"path", FileManager::toUtf8(path)}
                    }
                );
            }
        }

        std::size_t offset = 0;

        if (
            content.size() >= 3 &&
            static_cast<unsigned char>(content[0]) == 0xEF &&
            static_cast<unsigned char>(content[1]) == 0xBB &&
            static_cast<unsigned char>(content[2]) == 0xBF
        ) {
            offset = 3;
        }

        const std::size_t first =
            content.find_first_not_of(
                " \t\r\n",
                offset
            );

        const bool xmlDocument =
            first != std::string::npos &&
            content[first] == '<';

        const bool zipDocument =
            content.size() >= 4 &&
            content[0] == 'P' &&
            content[1] == 'K' &&
            (
                (
                    content[2] == '\x03' &&
                    content[3] == '\x04'
                ) ||
                (
                    content[2] == '\x05' &&
                    content[3] == '\x06'
                ) ||
                (
                    content[2] == '\x07' &&
                    content[3] == '\x08'
                )
            );

        if (xmlDocument || zipDocument) {
            throw ProtocolException(
                "UNSUPPORTED_FORMAT",
                "Only JSON AAS manifests are supported",
                json{
                    {"path", FileManager::toUtf8(path)}
                }
            );
        }

        return parseManifestJson(
            content,
            path
        );
    }

    // Strict manifest JSON parsing

    static json parseManifestJson(
        const std::string& content,
        const fs::path& path
    ) {
        std::vector<
            std::unordered_set<std::string>
        > objectKeys;

        bool duplicateFound = false;

        std::string duplicateKey;

        const json::parser_callback_t callback = [
            &objectKeys,
            &duplicateFound,
            &duplicateKey
        ](
            int,
            json::parse_event_t event,
            json& value
        ) -> bool {
            switch (event) {
                case json::parse_event_t::object_start:
                    objectKeys.emplace_back();
                    break;

                case json::parse_event_t::key: {
                    if (objectKeys.empty()) {
                        throw ProtocolException(
                            "INTERNAL_ERROR",
                            "Unexpected JSON parser state"
                        );
                    }

                    const auto& key =
                        value.get_ref<const std::string&>();

                    if (
                        !objectKeys.back().insert(key).second &&
                        !duplicateFound
                    ) {
                        duplicateFound = true;
                        duplicateKey = key;
                    }

                    break;
                }

                case json::parse_event_t::object_end:
                    if (objectKeys.empty()) {
                        throw ProtocolException(
                            "INTERNAL_ERROR",
                            "Unexpected JSON parser state"
                        );
                    }

                    objectKeys.pop_back();

                    break;

                case json::parse_event_t::array_start:
                case json::parse_event_t::array_end:
                case json::parse_event_t::value:
                    break;
            }

            return true;
        };

        json document;

        try {
            document =
                json::parse(
                    content,
                    callback,
                    true,
                    false
                );
                } catch (const json::parse_error& error) {
                    throw ProtocolException(
                        "AAS_PARSE_ERROR",
                        "Manifest contains invalid JSON",
                        json{
                            {"path", FileManager::toUtf8(path)},
                            {"byte", error.byte},
                            {"parserErrorId", error.id}
                        }
                    );
                } catch (const json::exception& error) {
                    throw ProtocolException(
                        "AAS_PARSE_ERROR",
                        "Manifest contains invalid JSON",
                        json{
                            {"path", FileManager::toUtf8(path)},
                            {"parserErrorId", error.id}
                        }
                    );
                }

        if (duplicateFound) {
            throw ProtocolException(
                "AAS_PARSE_ERROR",
                "Manifest contains duplicate JSON object keys",
                json{
                    {"path", FileManager::toUtf8(path)},
                    {"field", duplicateKey}
                }
            );
        }

        if (!document.is_object()) {
            throw ProtocolException(
                "AAS_PARSE_ERROR",
                "AAS manifest root must be a JSON object",
                json{
                    {"path", FileManager::toUtf8(path)}
                }
            );
        }

        return document;
    }

    // Native atomic manifest writer

    class TemporaryManifest final {
    public:
        explicit TemporaryManifest(
            const fs::path& destination
        )
            : destination_(destination) {
            create();
        }

        TemporaryManifest(
            const TemporaryManifest&
        ) = delete;

        TemporaryManifest& operator=(
            const TemporaryManifest&
        ) = delete;

        TemporaryManifest(
            TemporaryManifest&&
        ) = delete;

        TemporaryManifest& operator=(
            TemporaryManifest&&
        ) = delete;

        ~TemporaryManifest() {
            closeWithoutThrow();

            if (ownsTemporaryFile_) {
                std::error_code ignored;

                fs::remove(
                    temporaryPath_,
                    ignored
                );
            }
        }

        // Write the complete manifest to the exclusive temporary file.

        void write(
            const std::string& content
        ) {
            constexpr std::size_t blockSize =
                1024 * 1024;

            std::size_t offset = 0;

            while (offset < content.size()) {
                const std::size_t remaining =
                    content.size() - offset;

                const std::size_t count =
                    std::min(
                        remaining,
                        blockSize
                    );

#ifdef _WIN32
                DWORD written = 0;

                const BOOL success =
                    WriteFile(
                        handle_,
                        content.data() + offset,
                        static_cast<DWORD>(count),
                        &written,
                        nullptr
                    );

                if (!success) {
                    failWindows(
                        GetLastError(),
                        "Cannot write temporary manifest"
                    );
                }

                if (written == 0) {
                    fail(
                        "Temporary manifest write made no progress"
                    );
                }

                offset +=
                    static_cast<std::size_t>(
                        written
                    );
#else
                ssize_t written;

                do {
                    written =
                        ::write(
                            descriptor_,
                            content.data() + offset,
                            count
                        );
                } while (
                    written < 0 &&
                    errno == EINTR
                );

                if (written < 0) {
                    failPosix(
                        errno,
                        "Cannot write temporary manifest"
                    );
                }

                if (written == 0) {
                    fail(
                        "Temporary manifest write made no progress"
                    );
                }

                offset +=
                    static_cast<std::size_t>(
                        written
                    );
#endif
            }
        }

        // Flush and close before publishing.

        void finish() {
#ifdef _WIN32
            if (
                !FlushFileBuffers(
                    handle_
                )
            ) {
                failWindows(
                    GetLastError(),
                    "Cannot flush temporary manifest"
                );
            }

            const HANDLE handle =
                handle_;

            handle_ =
                INVALID_HANDLE_VALUE;

            if (!CloseHandle(handle)) {
                failWindows(
                    GetLastError(),
                    "Cannot close temporary manifest"
                );
            }
#else
            int result;

            do {
                result =
                    ::fsync(
                        descriptor_
                    );
            } while (
                result != 0 &&
                errno == EINTR
            );

            if (result != 0) {
                failPosix(
                    errno,
                    "Cannot flush temporary manifest"
                );
            }

            const int descriptor =
                descriptor_;

            descriptor_ = -1;

            if (
                ::close(descriptor) != 0
            ) {
                failPosix(
                    errno,
                    "Cannot close temporary manifest"
                );
            }
#endif
        }

        // Atomically publish the completed manifest.

        void publish(
            bool allowReplacement
        ) {
#ifdef _WIN32
            DWORD flags =
                MOVEFILE_WRITE_THROUGH;

            if (allowReplacement) {
                flags |=
                    MOVEFILE_REPLACE_EXISTING;
            }

            if (
                !MoveFileExW(
                    temporaryPath_.c_str(),
                    destination_.c_str(),
                    flags
                )
            ) {
                const DWORD error =
                    GetLastError();

                if (
                    !allowReplacement &&
                    (
                        error == ERROR_ALREADY_EXISTS ||
                        error == ERROR_FILE_EXISTS
                    )
                ) {
                    throw ProtocolException(
                        "FILE_ALREADY_EXISTS",
                        "Manifest destination already exists",
                        json{
                            {
                                "path",
                                FileManager::toUtf8(
                                    destination_
                                )
                            }
                        }
                    );
                }

                failWindows(
                    error,
                    "Cannot atomically publish manifest"
                );
            }

            ownsTemporaryFile_ = false;
#else
            if (allowReplacement) {
                // POSIX rename atomically replaces an existing file
                // without first removing the original destination.

                if (
                    ::rename(
                        temporaryPath_.c_str(),
                        destination_.c_str()
                    ) != 0
                ) {
                    failPosix(
                        errno,
                        "Cannot atomically replace manifest"
                    );
                }

                ownsTemporaryFile_ = false;

                return;
            }

            // Hard-link publication provides atomic no-overwrite
            // semantics on filesystems supporting POSIX hard links.

            if (
                ::link(
                    temporaryPath_.c_str(),
                    destination_.c_str()
                ) != 0
            ) {
                const int error = errno;

                if (error == EEXIST) {
                    throw ProtocolException(
                        "FILE_ALREADY_EXISTS",
                        "Manifest destination already exists",
                        json{
                            {
                                "path",
                                FileManager::toUtf8(
                                    destination_
                                )
                            }
                        }
                    );
                }

                failPosix(
                    error,
                    "Cannot atomically publish manifest without replacement"
                );
            }

            // Publication has succeeded. Failure to remove the
            // temporary name must not turn it into a failed save.

            if (
                ::unlink(
                    temporaryPath_.c_str()
                ) == 0
            ) {
                ownsTemporaryFile_ = false;
            }
#endif
        }

    private:
        fs::path destination_;

        fs::path temporaryPath_;

        bool ownsTemporaryFile_ = false;

#ifdef _WIN32
        HANDLE handle_ =
            INVALID_HANDLE_VALUE;
#else
        int descriptor_ = -1;
#endif

        // Exclusive temporary file creation

        void create() {
            constexpr std::size_t maximumAttempts =
                128;

            for (
                std::size_t attempt = 0;
                attempt < maximumAttempts;
                ++attempt
            ) {
                const std::string uuid =
                    AasProfile::generateGlobalId().substr(9);

                temporaryPath_ =
                    destination_.parent_path() /
                    FileManager::fromUtf8(
                        ".aas-cli-" + uuid + ".tmp"
                    );

#ifdef _WIN32
                handle_ =
                    CreateFileW(
                        temporaryPath_.c_str(),
                        GENERIC_WRITE,
                        0,
                        nullptr,
                        CREATE_NEW,
                        FILE_ATTRIBUTE_NORMAL |
                            FILE_FLAG_OPEN_REPARSE_POINT,
                        nullptr
                    );

                if (
                    handle_ !=
                    INVALID_HANDLE_VALUE
                ) {
                    ownsTemporaryFile_ = true;

                    return;
                }

                const DWORD error =
                    GetLastError();

                if (
                    error == ERROR_ALREADY_EXISTS ||
                    error == ERROR_FILE_EXISTS
                ) {
                    continue;
                }

                failWindows(
                    error,
                    "Cannot create temporary manifest"
                );
#else
                int flags =
                    O_WRONLY |
                    O_CREAT |
                    O_EXCL;

#ifdef O_CLOEXEC
                flags |= O_CLOEXEC;
#endif

#ifdef O_NOFOLLOW
                flags |= O_NOFOLLOW;
#endif

                do {
                    descriptor_ =
                        ::open(
                            temporaryPath_.c_str(),
                            flags,
                            S_IRUSR | S_IWUSR
                        );
                } while (
                    descriptor_ < 0 &&
                    errno == EINTR
                );

                if (descriptor_ >= 0) {
                    ownsTemporaryFile_ = true;

                    return;
                }

                const int error = errno;

                if (error == EEXIST) {
                    continue;
                }

                failPosix(
                    error,
                    "Cannot create temporary manifest"
                );
#endif
            }

            fail(
                "Unable to allocate a unique temporary manifest"
            );
        }

        // Non-throwing handle cleanup

        void closeWithoutThrow() noexcept {
#ifdef _WIN32
            if (
                handle_ !=
                INVALID_HANDLE_VALUE
            ) {
                CloseHandle(
                    handle_
                );

                handle_ =
                    INVALID_HANDLE_VALUE;
            }
#else
            if (descriptor_ >= 0) {
                ::close(
                    descriptor_
                );

                descriptor_ = -1;
            }
#endif
        }

        // Error reporting

        [[noreturn]] void fail(
            const std::string& message
        ) const {
            throw ProtocolException(
                "AAS_WRITE_ERROR",
                message,
                json{
                    {
                        "path",
                        FileManager::toUtf8(
                            destination_
                        )
                    }
                }
            );
        }

#ifdef _WIN32
        [[noreturn]] void failWindows(
            DWORD error,
            const std::string& message
        ) const {
            const std::error_code nativeError(
                static_cast<int>(error),
                std::system_category()
            );

            throw ProtocolException(
                "AAS_WRITE_ERROR",
                message,
                json{
                    {
                        "path",
                        FileManager::toUtf8(
                            destination_
                        )
                    },
                    {"reason", nativeError.message()},
                    {"nativeCode", error}
                }
            );
        }
#else
        [[noreturn]] void failPosix(
            int error,
            const std::string& message
        ) const {
            const std::error_code nativeError(
                error,
                std::generic_category()
            );

            throw ProtocolException(
                "AAS_WRITE_ERROR",
                message,
                json{
                    {
                        "path",
                        FileManager::toUtf8(
                            destination_
                        )
                    },
                    {"reason", nativeError.message()},
                    {"nativeCode", error}
                }
            );
        }
#endif
    };

    // Atomic manifest persistence

    static void writeManifestAtomically(
        const fs::path& destination,
        const std::string& content,
        bool allowReplacement
    ) {
        TemporaryManifest temporary(
            destination
        );

        temporary.write(content);

        temporary.finish();

        // Recheck the destination after writing the temporary file.

        if (
            manifestExists(destination) &&
            !allowReplacement
        ) {
            throw ProtocolException(
                "FILE_ALREADY_EXISTS",
                "Manifest destination already exists",
                json{
                    {"path", FileManager::toUtf8(destination)}
                }
            );
        }

        temporary.publish(
            allowReplacement
        );
    }
};

} // namespace aas_editor