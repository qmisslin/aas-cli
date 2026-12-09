#pragma once

#include "profile.hpp"
#include "protocol.hpp"
#include "version.hpp"

#include <algorithm>
#include <filesystem>
#include <optional>
#include <string>
#include <unordered_set>
#include <utility>
#include <vector>

namespace aas_editor {

// Resource verification result

struct ResourceVerification {
    std::string resourceId;
    std::vector<VersionVerification> versions;

    bool isValid() const noexcept {
        for (const auto& version : versions) {
            if (!version.isValid()) {
                return false;
            }
        }

        return true;
    }

    json toJson() const {
        json results = json::array();

        for (const auto& version : versions) {
            results.push_back(
                version.toJson()
            );
        }

        return json{
            {"resourceId", resourceId},
            {"valid", isValid()},
            {"versions", std::move(results)}
        };
    }
};

// Indexed scene resource

class Resource final {
public:
    using CollectionPtr = AasProfile::CollectionPtr;
    using SubmodelPtr = AasProfile::SubmodelPtr;
    using ReferencePtr = AasProfile::ReferencePtr;
    using ReferenceElementPtr = AasProfile::ReferenceElementPtr;
    using DataType = AasProfile::DataType;

    using VersionList = std::vector<const Version*>;

    Resource(
        std::string id,
        std::string sceneId,
        const AasProfile::ResourceDefinition& definition,
        CollectionPtr scene,
        const SubmodelPtr& scenes
    )
        : id_(std::move(id)),
          sceneId_(std::move(sceneId)),
          globalId_(definition.globalId),
          sceneGlobalId_(definition.sceneGlobalId),
          element_(definition.element),
          scene_(std::move(scene)) {
        validateBinding();

        if (!scenes) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Scenes submodel is null"
            );
        }

        reference_ = AasProfile::createResourceReference(
            scenes,
            scene_,
            element_
        );
    }

    // Session identifiers

    const std::string& getId() const noexcept {
        return id_;
    }

    const std::string& getSceneId() const noexcept {
        return sceneId_;
    }

    // Persistent identifiers

    const std::string& getGlobalId() const noexcept {
        return globalId_;
    }

    const std::string& getSceneGlobalId() const noexcept {
        return sceneGlobalId_;
    }

    // Native AAS access

    const CollectionPtr& getElement() const noexcept {
        return element_;
    }

    const CollectionPtr& getSceneElement() const noexcept {
        return scene_;
    }

    const ReferencePtr& getReference() const noexcept {
        return reference_;
    }

    std::string getIdShort() const {
        return AasProfile::getIdShort(
            element_
        );
    }

    CollectionPtr getVersionsElement() const {
        return AasProfile::getCollection(
            element_,
            AasProfile::versionsIdShort
        );
    }

    ReferenceElementPtr getActiveVersionElement() const {
        return AasProfile::getReferenceElement(
            element_,
            AasProfile::activeVersionIdShort
        );
    }

    ReferencePtr getActiveVersionReference() const {
        return AasProfile::readActiveVersionReference(
            element_
        );
    }

    // Resource metadata

    std::string getName() const {
        return AasProfile::readProperty(
            element_,
            AasProfile::nameIdShort
        );
    }

    std::string getDescription() const {
        return AasProfile::readProperty(
            element_,
            AasProfile::descriptionIdShort
        );
    }

    std::string getType() const {
        return AasProfile::readProperty(
            element_,
            AasProfile::typeIdShort
        );
    }

    std::string getCreatedAt() const {
        return AasProfile::readProperty(
            element_,
            AasProfile::createdAtIdShort,
            DataType::kDateTime
        );
    }

    std::string getUpdatedAt() const {
        return AasProfile::readProperty(
            element_,
            AasProfile::updatedAtIdShort,
            DataType::kDateTime
        );
    }

    // Ownership checks

    bool belongsToScene(
        const std::string& sceneId
    ) const noexcept {
        return sceneId_ == sceneId;
    }

    bool belongsToSceneGlobalId(
        const std::string& globalId
    ) const noexcept {
        return sceneGlobalId_ == globalId;
    }

    bool ownsVersion(
        const Version& version
    ) const noexcept {
        return
            version.getResourceId() == id_ &&
            version.getResourceGlobalId() == globalId_ &&
            version.getSceneGlobalId() == sceneGlobalId_ &&
            version.getResourceElement() == element_;
    }

    void requireOwnedVersion(
        const Version& version
    ) const {
        if (!ownsVersion(version)) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Version does not belong to the specified resource",
                json{
                    {"resourceId", id_},
                    {"versionId", version.getId()}
                }
            );
        }
    }

    // Native versions

    std::vector<CollectionPtr> getNativeVersions() const {
        std::vector<CollectionPtr> result;

        const auto versions =
            getVersionsElement();

        for (
            const auto& element :
            AasProfile::getElements(versions)
        ) {
            if (!AasProfile::isVersionElement(element)) {
                continue;
            }

            result.push_back(
                AasProfile::requireManagedCollection(
                    element,
                    AasProfile::versionPrefix,
                    AasProfile::versionSemanticName
                )
            );
        }

        std::sort(
            result.begin(),
            result.end(),
            [](const CollectionPtr& first,
               const CollectionPtr& second) {
                return
                    AasProfile::readUnsignedInteger(
                        first,
                        AasProfile::numberIdShort,
                        DataType::kPositiveInteger
                    ) <
                    AasProfile::readUnsignedInteger(
                        second,
                        AasProfile::numberIdShort,
                        DataType::kPositiveInteger
                    );
            }
        );

        return result;
    }

    std::size_t getVersionCount() const {
        std::size_t count = 0;

        for (
            const auto& element :
            AasProfile::getElements(
                getVersionsElement()
            )
        ) {
            if (AasProfile::isVersionElement(element)) {
                ++count;
            }
        }

        return count;
    }

    bool hasVersions() const {
        return getVersionCount() != 0;
    }

    bool hasActiveVersion() const {
        return static_cast<bool>(
            getActiveVersionReference()
        );
    }

    std::uint64_t getNextVersionNumber() const {
        return Version::getNextNumber(
            getVersionsElement()
        );
    }

    // Indexed version access

    VersionList getVersions(
        const VersionList& indexedVersions
    ) const {
        VersionList result;

        std::unordered_set<std::string> identifiers;

        std::unordered_set<
            const aas::types::ISubmodelElementCollection*
        > nativeElements;

        for (const Version* version : indexedVersions) {
            if (!version) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Version index contains a null entry"
                );
            }

            if (
                version->getResourceId() != id_ &&
                version->getResourceGlobalId() != globalId_
            ) {
                continue;
            }

            if (!ownsVersion(*version)) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Version ownership index is inconsistent",
                    json{
                        {"resourceId", id_},
                        {"versionId", version->getId()}
                    }
                );
            }

            if (
                !identifiers.insert(
                    version->getId()
                ).second
            ) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Duplicate version identifier in index",
                    json{
                        {"versionId", version->getId()}
                    }
                );
            }

            if (
                !nativeElements.insert(
                    version->getElement().get()
                ).second
            ) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Duplicate native version in index",
                    json{
                        {"versionId", version->getId()}
                    }
                );
            }

            result.push_back(version);
        }

        const auto nativeVersions =
            getNativeVersions();

        if (
            result.size() !=
            nativeVersions.size()
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Version index does not match the native resource",
                json{
                    {"resourceId", id_},
                    {"indexedCount", result.size()},
                    {"nativeCount", nativeVersions.size()}
                }
            );
        }

        for (const auto& version : nativeVersions) {
            if (
                nativeElements.count(
                    version.get()
                ) == 0
            ) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Native version is missing from the index",
                    json{
                        {"resourceId", id_},
                        {
                            "globalId",
                            AasProfile::readGlobalId(
                                version,
                                AasProfile::versionPrefix
                            )
                        }
                    }
                );
            }
        }

        std::sort(
            result.begin(),
            result.end(),
            [](const Version* first,
               const Version* second) {
                return
                    first->getNumber() <
                    second->getNumber();
            }
        );

        return result;
    }

    std::vector<std::string> getVersionIds(
        const VersionList& indexedVersions
    ) const {
        const auto versions =
            getVersions(indexedVersions);

        std::vector<std::string> result;

        result.reserve(versions.size());

        for (const Version* version : versions) {
            result.push_back(
                version->getId()
            );
        }

        return result;
    }

    const Version* findVersion(
        const VersionList& indexedVersions,
        const std::string& versionId
    ) const {
        const auto versions =
            getVersions(indexedVersions);

        for (const Version* version : versions) {
            if (version->getId() == versionId) {
                return version;
            }
        }

        return nullptr;
    }

    const Version& requireVersion(
        const VersionList& indexedVersions,
        const std::string& versionId
    ) const {
        const Version* version =
            findVersion(
                indexedVersions,
                versionId
            );

        if (!version) {
            throw ProtocolException(
                "ENTITY_NOT_FOUND",
                "Version not found in resource",
                json{
                    {"resourceId", id_},
                    {"versionId", versionId}
                }
            );
        }

        return *version;
    }

    const Version* findVersionByGlobalId(
        const VersionList& indexedVersions,
        const std::string& versionGlobalId
    ) const {
        const auto versions =
            getVersions(indexedVersions);

        for (const Version* version : versions) {
            if (
                version->getGlobalId() ==
                versionGlobalId
            ) {
                return version;
            }
        }

        return nullptr;
    }

    // Active version access

    const Version* getActiveVersion(
        const VersionList& indexedVersions
    ) const {
        const auto versions =
            getVersions(indexedVersions);

        const auto reference =
            getActiveVersionReference();

        if (!reference) {
            return nullptr;
        }

        const Version* result = nullptr;

        for (const Version* version : versions) {
            if (
                !AasProfile::referencesEqual(
                    version->getReference(),
                    reference
                )
            ) {
                continue;
            }

            if (result) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Active version reference resolves to multiple versions",
                    json{
                        {"resourceId", id_}
                    }
                );
            }

            result = version;
        }

        if (!result) {
            throw ProtocolException(
                "INVALID_REFERENCE",
                "Active version reference cannot be resolved",
                json{
                    {"resourceId", id_}
                }
            );
        }

        if (!result->isSealed()) {
            throw ProtocolException(
                "PROFILE_VALIDATION_ERROR",
                "Active version must be sealed",
                json{
                    {"resourceId", id_},
                    {"versionId", result->getId()}
                }
            );
        }

        return result;
    }

    std::optional<std::string> getActiveVersionId(
        const VersionList& indexedVersions
    ) const {
        const Version* version =
            getActiveVersion(indexedVersions);

        if (!version) {
            return std::nullopt;
        }

        return version->getId();
    }

    std::optional<std::string> getActiveVersionGlobalId(
        const VersionList& indexedVersions
    ) const {
        const Version* version =
            getActiveVersion(indexedVersions);

        if (!version) {
            return std::nullopt;
        }

        return version->getGlobalId();
    }

    // Descriptive metadata mutation

    bool update(
        const std::optional<std::string>& name,
        const std::optional<std::string>& description
    ) {
        validateUpdateParameters(
            name,
            description
        );

        // Validate and resolve both properties before mutation.

        const auto nameProperty =
            AasProfile::getProperty(
                element_,
                AasProfile::nameIdShort,
                DataType::kString
            );

        const auto descriptionProperty =
            AasProfile::getProperty(
                element_,
                AasProfile::descriptionIdShort,
                DataType::kString
            );

        std::optional<std::wstring> newName;
        std::optional<std::wstring> newDescription;

        if (name.has_value()) {
            newName =
                AasProfile::toWide(*name);
        }

        if (description.has_value()) {
            newDescription =
                AasProfile::toWide(*description);
        }

        const bool nameChanged =
            newName.has_value() &&
            *nameProperty->value() != *newName;

        const bool descriptionChanged =
            newDescription.has_value() &&
            *descriptionProperty->value() !=
                *newDescription;

        if (!nameChanged && !descriptionChanged) {
            return false;
        }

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

        // AasProject coordinates timestamps, dirty state
        // and mutation recovery.

        return true;
    }

    bool setUpdatedAt(
        const std::string& timestamp
    ) {
        if (!AasProfile::isDateTime(timestamp)) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Invalid resource modification timestamp",
                json{
                    {"resourceId", id_}
                }
            );
        }

        if (timestamp < getCreatedAt()) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Resource modification timestamp precedes creation",
                json{
                    {"resourceId", id_}
                }
            );
        }

        return AasProfile::writeProperty(
            element_,
            AasProfile::updatedAtIdShort,
            timestamp,
            DataType::kDateTime
        );
    }

    // File metadata access

    std::vector<FileInfo> getAllFiles(
        const VersionList& indexedVersions
    ) const {
        const auto versions =
            getVersions(indexedVersions);

        std::vector<FileInfo> result;

        for (const Version* version : versions) {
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

    std::vector<FileInfo> getActiveFiles(
        const VersionList& indexedVersions
    ) const {
        const Version* version =
            getActiveVersion(indexedVersions);

        if (!version) {
            return {};
        }

        return version->getFiles();
    }

    // File integrity verification

    ResourceVerification verify(
        const std::filesystem::path& manifestPath,
        const VersionList& indexedVersions,
        const std::optional<std::string>& versionId =
            std::nullopt
    ) const {
        const auto versions =
            getVersions(indexedVersions);

        ResourceVerification result;

        result.resourceId = id_;

        if (versionId.has_value()) {
            if (versionId->empty()) {
                throw ProtocolException(
                    "INVALID_PARAMETERS",
                    "Version identifier must not be empty",
                    json{
                        {"field", "versionId"}
                    }
                );
            }

            const Version* selected = nullptr;

            for (const Version* version : versions) {
                if (version->getId() == *versionId) {
                    selected = version;
                    break;
                }
            }

            if (!selected) {
                for (
                    const Version* version :
                    indexedVersions
                ) {
                    if (
                        version &&
                        version->getId() == *versionId
                    ) {
                        requireOwnedVersion(*version);
                    }
                }

                throw ProtocolException(
                    "ENTITY_NOT_FOUND",
                    "Version not found",
                    json{
                        {"resourceId", id_},
                        {"versionId", *versionId}
                    }
                );
            }

            result.versions.push_back(
                selected->verify(manifestPath)
            );

            return result;
        }

        result.versions.reserve(
            versions.size()
        );

        for (const Version* version : versions) {
            result.versions.push_back(
                version->verify(manifestPath)
            );
        }

        return result;
    }

    // Deletion constraints

    void requireDeletable() const {
        if (hasVersions()) {
            throw ProtocolException(
                "RESOURCE_HAS_VERSIONS",
                "Resource cannot be deleted because it contains versions",
                json{
                    {"resourceId", id_},
                    {"versionCount", getVersionCount()}
                }
            );
        }

        if (hasActiveVersion()) {
            throw ProtocolException(
                "INVALID_REFERENCE",
                "Resource contains an unexpected active version reference",
                json{
                    {"resourceId", id_}
                }
            );
        }

        // Incoming native references must be checked
        // by AasProject before removing the resource.
    }

    // JSON representation

    json toJson(
        const VersionList& indexedVersions
    ) const {
        const auto versions =
            getVersions(indexedVersions);

        const auto activeReference =
            getActiveVersionReference();

        json versionIds = json::array();

        json activeVersionId = nullptr;

        for (const Version* version : versions) {
            versionIds.push_back(
                version->getId()
            );

            if (
                activeReference &&
                AasProfile::referencesEqual(
                    version->getReference(),
                    activeReference
                )
            ) {
                if (!activeVersionId.is_null()) {
                    throw ProtocolException(
                        "INTERNAL_ERROR",
                        "Multiple active versions found",
                        json{
                            {"resourceId", id_}
                        }
                    );
                }

                if (!version->isSealed()) {
                    throw ProtocolException(
                        "PROFILE_VALIDATION_ERROR",
                        "Active version must be sealed",
                        json{
                            {"resourceId", id_},
                            {"versionId", version->getId()}
                        }
                    );
                }

                activeVersionId =
                    version->getId();
            }
        }

        if (
            activeReference &&
            activeVersionId.is_null()
        ) {
            throw ProtocolException(
                "INVALID_REFERENCE",
                "Active version reference cannot be resolved",
                json{
                    {"resourceId", id_}
                }
            );
        }

        return json{
            {"id", id_},
            {"globalId", globalId_},
            {"sceneId", sceneId_},
            {"name", getName()},
            {"description", getDescription()},
            {"type", getType()},
            {"createdAt", getCreatedAt()},
            {"updatedAt", getUpdatedAt()},
            {
                "activeVersionId",
                std::move(activeVersionId)
            },
            {
                "versionIds",
                std::move(versionIds)
            }
        };
    }

    // Resource creation

    static CollectionPtr create(
        const CollectionPtr& scene,
        const std::string& globalId,
        const std::string& name,
        const std::string& description,
        const std::string& type,
        const std::string& timestamp
    ) {
        validateCreationParameters(
            globalId,
            name,
            description,
            type,
            timestamp
        );

        if (!scene) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Scene collection is null"
            );
        }

        if (
            !AasProfile::hasSemanticId(
                scene,
                AasProfile::sceneSemanticName
            )
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Resource owner is not a managed scene"
            );
        }

        const auto resources =
            AasProfile::getCollection(
                scene,
                AasProfile::resourcesIdShort
            );

        const std::string idShort =
            AasProfile::makeIdShort(
                AasProfile::resourcePrefix,
                globalId
            );

        if (
            AasProfile::findElement(
                resources,
                idShort
            )
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Resource persistent identifier already exists",
                json{
                    {"globalId", globalId}
                }
            );
        }

        // Construct a detached native AAS element.
        // AasProject inserts it and updates the global indexes.

        return AasProfile::createResource(
            globalId,
            name,
            description,
            type,
            timestamp
        );
    }

    // Deterministic ordering

    static bool compareByGlobalId(
        const Resource& first,
        const Resource& second
    ) noexcept {
        return
            first.getGlobalId() <
            second.getGlobalId();
    }

private:
    // Session identifiers

    std::string id_;
    std::string sceneId_;

    // Persistent identifiers

    std::string globalId_;
    std::string sceneGlobalId_;

    // Native model references

    CollectionPtr element_;
    CollectionPtr scene_;
    ReferencePtr reference_;

    // Native model binding validation

    void validateBinding() const {
        if (
            id_.empty() ||
            sceneId_.empty() ||
            !element_ ||
            !scene_
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Invalid resource binding"
            );
        }

        if (
            !AasProfile::isGlobalId(globalId_) ||
            !AasProfile::isGlobalId(sceneGlobalId_)
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Invalid resource binding identifiers",
                json{
                    {"resourceId", id_}
                }
            );
        }

        if (
            !AasProfile::hasSemanticId(
                element_,
                AasProfile::resourceSemanticName
            )
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Resource binding does not reference a managed resource",
                json{
                    {"resourceId", id_}
                }
            );
        }

        if (
            !AasProfile::hasSemanticId(
                scene_,
                AasProfile::sceneSemanticName
            )
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Resource owner is not a managed scene",
                json{
                    {"resourceId", id_},
                    {"sceneId", sceneId_}
                }
            );
        }

        const std::string actualGlobalId =
            AasProfile::readGlobalId(
                element_,
                AasProfile::resourcePrefix
            );

        if (actualGlobalId != globalId_) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Resource binding identifier mismatch",
                json{
                    {"resourceId", id_},
                    {"expectedGlobalId", globalId_},
                    {"actualGlobalId", actualGlobalId}
                }
            );
        }

        const std::string actualSceneGlobalId =
            AasProfile::readGlobalId(
                scene_,
                AasProfile::scenePrefix
            );

        if (
            actualSceneGlobalId !=
            sceneGlobalId_
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Resource owner identifier mismatch",
                json{
                    {"resourceId", id_},
                    {"sceneId", sceneId_},
                    {
                        "expectedGlobalId",
                        sceneGlobalId_
                    },
                    {
                        "actualGlobalId",
                        actualSceneGlobalId
                    }
                }
            );
        }

        const auto resources =
            AasProfile::getCollection(
                scene_,
                AasProfile::resourcesIdShort
            );

        const auto& elements =
            AasProfile::getElements(resources);

        const AasProfile::ElementPtr nativeElement =
            element_;

        if (
            std::find(
                elements.begin(),
                elements.end(),
                nativeElement
            ) == elements.end()
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Resource does not belong to its registered scene",
                json{
                    {"resourceId", id_},
                    {"sceneId", sceneId_}
                }
            );
        }

        static_cast<void>(
            getVersionsElement()
        );

        static_cast<void>(
            getActiveVersionElement()
        );
    }

    // Creation parameter validation

    static void validateCreationParameters(
        const std::string& globalId,
        const std::string& name,
        const std::string& description,
        const std::string& type,
        const std::string& timestamp
    ) {
        if (!AasProfile::isGlobalId(globalId)) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Invalid resource persistent identifier",
                json{
                    {"globalId", globalId}
                }
            );
        }

        validateName(name);

        validateDescription(description);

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

        if (!AasProfile::isDateTime(timestamp)) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Invalid resource creation timestamp",
                json{
                    {"field", "createdAt"},
                    {"value", timestamp}
                }
            );
        }
    }

    // Update parameter validation

    static void validateUpdateParameters(
        const std::optional<std::string>& name,
        const std::optional<std::string>& description
    ) {
        if (
            !name.has_value() &&
            !description.has_value()
        ) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "At least one editable resource field must be provided"
            );
        }

        if (name.has_value()) {
            validateName(*name);
        }

        if (description.has_value()) {
            validateDescription(*description);
        }
    }

    static void validateName(
        const std::string& name
    ) {
        if (
            name.empty() ||
            !AasProfile::isSerializableString(name)
        ) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Resource name must be a non-empty serializable string",
                json{
                    {"field", "name"}
                }
            );
        }
    }

    static void validateDescription(
        const std::string& description
    ) {
        if (
            !AasProfile::isSerializableString(
                description
            )
        ) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Invalid resource description",
                json{
                    {"field", "description"}
                }
            );
        }
    }
};

} // namespace aas_editor