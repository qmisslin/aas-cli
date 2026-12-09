#pragma once

#include "file.hpp"
#include "profile.hpp"
#include "protocol.hpp"

#include <algorithm>
#include <cstdint>
#include <filesystem>
#include <limits>
#include <optional>
#include <string>
#include <utility>
#include <vector>

namespace aas_editor {

// Version verification result

struct VersionVerification {
    std::string versionId;
    std::vector<FileVerification> files;

    bool isValid() const noexcept {
        return FileManager::allFilesValid(files);
    }

    json toJson() const {
        return json{
            {"versionId", versionId},
            {"valid", isValid()},
            {
                "files",
                FileManager::verificationResultsToJson(files)
            }
        };
    }
};

// Indexed resource version

class Version final {
public:
    using CollectionPtr = AasProfile::CollectionPtr;
    using ReferencePtr = AasProfile::ReferencePtr;
    using ReferenceElementPtr = AasProfile::ReferenceElementPtr;
    using DataType = AasProfile::DataType;

    Version(
        std::string id,
        std::string resourceId,
        const AasProfile::VersionDefinition& definition,
        CollectionPtr resource
    )
        : id_(std::move(id)),
          resourceId_(std::move(resourceId)),
          globalId_(definition.globalId),
          resourceGlobalId_(definition.resourceGlobalId),
          sceneGlobalId_(definition.sceneGlobalId),
          element_(definition.element),
          resource_(std::move(resource)),
          reference_(definition.reference) {
        validateBinding();
    }

    // Identifiers

    const std::string& getId() const noexcept {
        return id_;
    }

    const std::string& getGlobalId() const noexcept {
        return globalId_;
    }

    const std::string& getResourceId() const noexcept {
        return resourceId_;
    }

    const std::string& getResourceGlobalId() const noexcept {
        return resourceGlobalId_;
    }

    const std::string& getSceneGlobalId() const noexcept {
        return sceneGlobalId_;
    }

    // Native AAS access

    const CollectionPtr& getElement() const noexcept {
        return element_;
    }

    const CollectionPtr& getResourceElement() const noexcept {
        return resource_;
    }

    const ReferencePtr& getReference() const noexcept {
        return reference_;
    }

    std::string getIdShort() const {
        return AasProfile::getIdShort(element_);
    }

    CollectionPtr getFilesElement() const {
        return AasProfile::getCollection(
            element_,
            AasProfile::filesIdShort
        );
    }

    ReferenceElementPtr getActiveVersionElement() const {
        return AasProfile::getReferenceElement(
            resource_,
            AasProfile::activeVersionIdShort
        );
    }

    // Version metadata

    std::uint64_t getNumber() const {
        return AasProfile::readUnsignedInteger(
            element_,
            AasProfile::numberIdShort,
            DataType::kPositiveInteger
        );
    }

    std::string getDescription() const {
        return AasProfile::readProperty(
            element_,
            AasProfile::descriptionIdShort
        );
    }

    std::string getCreatedAt() const {
        return AasProfile::readProperty(
            element_,
            AasProfile::createdAtIdShort,
            DataType::kDateTime
        );
    }

    std::optional<std::string> getCreatedBy() const {
        return AasProfile::readOptionalString(
            element_,
            AasProfile::createdByIdShort
        );
    }

    // Lifecycle state

    bool isSealed() const {
        return AasProfile::readBoolean(
            element_,
            AasProfile::sealedIdShort
        );
    }

    bool isActive() const {
        const ReferencePtr activeReference =
            AasProfile::readActiveVersionReference(
                resource_
            );

        if (!activeReference) {
            return false;
        }

        return AasProfile::referencesEqual(
            activeReference,
            reference_
        );
    }

    bool isProvenanceEditable() const {
        return !isSealed();
    }

    // File metadata

    std::vector<FileInfo> getFiles() const {
        return FileManager::readFileEntries(
            element_
        );
    }

    std::size_t getFileCount() const {
        return AasProfile::getFileEntries(
            getFilesElement()
        ).size();
    }

    std::uint64_t getTotalSize() const {
        std::uint64_t total = 0;

        for (const auto& file : getFiles()) {
            if (
                total >
                (std::numeric_limits<std::uint64_t>::max)() -
                    file.size
            ) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Total version file size exceeds supported limits",
                    json{
                        {"id", id_}
                    }
                );
            }

            total += file.size;
        }

        return total;
    }

    // File integrity verification

    VersionVerification verify(
        const std::filesystem::path& manifestPath
    ) const {
        return VersionVerification{
            id_,
            FileManager::verifyFiles(
                manifestPath,
                getFiles()
            )
        };
    }

    bool verifyIntegrity(
        const std::filesystem::path& manifestPath
    ) const {
        return verify(manifestPath).isValid();
    }

    void requireValidFiles(
        const std::filesystem::path& manifestPath
    ) const {
        const VersionVerification verification =
            verify(manifestPath);

        if (!verification.isValid()) {
            throw ProtocolException(
                "FILE_INTEGRITY_ERROR",
                "Version files do not match their registered metadata",
                verification.toJson()
            );
        }
    }

    // Provenance lifecycle validation

    void requireEditableProvenance() const {
        if (isSealed()) {
            throw ProtocolException(
                "VERSION_SEALED",
                "Version provenance is permanently sealed",
                json{
                    {"id", id_},
                    {"globalId", globalId_}
                }
            );
        }
    }

    void requireSealedDependency() const {
        if (!isSealed()) {
            throw ProtocolException(
                "DEPENDENCY_NOT_SEALED",
                "Dependency version must be sealed",
                json{
                    {"id", id_},
                    {"globalId", globalId_}
                }
            );
        }
    }

    // Ownership checks

    bool belongsToResource(
        const std::string& resourceId
    ) const noexcept {
        return resourceId_ == resourceId;
    }

    bool belongsToResourceGlobalId(
        const std::string& globalId
    ) const noexcept {
        return resourceGlobalId_ == globalId;
    }

    bool belongsToSceneGlobalId(
        const std::string& globalId
    ) const noexcept {
        return sceneGlobalId_ == globalId;
    }

    // JSON representation

    json toJson() const {
        const auto createdBy =
            getCreatedBy();

        json files = json::array();

        for (const auto& file : getFiles()) {
            files.push_back(
                file.toJson()
            );
        }

        return json{
            {"id", id_},
            {"globalId", globalId_},
            {"resourceId", resourceId_},
            {"number", getNumber()},
            {"description", getDescription()},
            {"createdAt", getCreatedAt()},
            {
                "createdBy",
                createdBy.has_value()
                    ? json(*createdBy)
                    : json(nullptr)
            },
            {"active", isActive()},
            {"sealed", isSealed()},
            {"files", std::move(files)}
        };
    }

    // Version numbering

    static std::uint64_t getNextNumber(
        const CollectionPtr& versions
    ) {
        if (!versions) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Versions collection is null"
            );
        }

        std::uint64_t maximum = 0;

        for (
            const auto& element :
            AasProfile::getElements(versions)
        ) {
            if (!AasProfile::isVersionElement(element)) {
                continue;
            }

            const auto version =
                AasProfile::requireManagedCollection(
                    element,
                    AasProfile::versionPrefix,
                    AasProfile::versionSemanticName
                );

            const std::uint64_t number =
                AasProfile::readUnsignedInteger(
                    version,
                    AasProfile::numberIdShort,
                    DataType::kPositiveInteger
                );

            maximum = std::max(
                maximum,
                number
            );
        }

        if (
            maximum ==
            (std::numeric_limits<std::uint64_t>::max)()
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Resource version numbering limit reached"
            );
        }

        return maximum + 1;
    }

    // Version creation

    static CollectionPtr create(
        const CollectionPtr& resource,
        const std::string& globalId,
        const std::string& description,
        const std::optional<std::string>& createdBy,
        const std::string& timestamp,
        const std::vector<FileInfo>& files
    ) {
        validateCreationParameters(
            globalId,
            description,
            createdBy,
            timestamp
        );

        if (!resource) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Resource collection is null"
            );
        }

        if (files.empty()) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Version must reference at least one file"
            );
        }

        const auto versions =
            AasProfile::getCollection(
                resource,
                AasProfile::versionsIdShort
            );

        const std::uint64_t number =
            getNextNumber(versions);

        const std::string idShort =
            AasProfile::makeIdShort(
                AasProfile::versionPrefix,
                globalId
            );

        if (
            AasProfile::findElement(
                versions,
                idShort
            )
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Version persistent identifier already exists",
                json{
                    {"globalId", globalId}
                }
            );
        }

        validateFileMetadata(files);

        // Construct a detached native AAS element.
        // AasProject is responsible for inserting it into the model.

        return AasProfile::createVersion(
            globalId,
            number,
            description,
            createdBy,
            timestamp,
            FileManager::createFileEntries(files)
        );
    }

    static CollectionPtr prepareCreation(
        const std::filesystem::path& manifestPath,
        const CollectionPtr& resource,
        const std::string& globalId,
        const std::string& description,
        const std::optional<std::string>& createdBy,
        const std::string& timestamp,
        const std::vector<FileInput>& inputs,
        const std::vector<FileInfo>& existingFiles
    ) {
        validateCreationParameters(
            globalId,
            description,
            createdBy,
            timestamp
        );

        if (!resource) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Resource collection is null"
            );
        }

        // Validate numbering before performing expensive file operations.

        const auto versions =
            AasProfile::getCollection(
                resource,
                AasProfile::versionsIdShort
            );

        static_cast<void>(
            getNextNumber(versions)
        );

        // Inspect every file before modifying the native model.

        const std::vector<FileInfo> files =
            FileManager::inspectFiles(
                manifestPath,
                inputs
            );

        // Compare against all registered files in the project,
        // including files belonging to inactive versions.

        FileManager::validateVersionConflicts(
            manifestPath,
            files,
            existingFiles
        );

        return create(
            resource,
            globalId,
            description,
            createdBy,
            timestamp,
            files
        );
    }

    // Deterministic ordering

    static bool compareByNumber(
        const Version& first,
        const Version& second
    ) {
        if (
            first.getResourceGlobalId() !=
            second.getResourceGlobalId()
        ) {
            return
                first.getResourceGlobalId() <
                second.getResourceGlobalId();
        }

        return first.getNumber() < second.getNumber();
    }

    static bool compareByGlobalId(
        const Version& first,
        const Version& second
    ) noexcept {
        return
            first.getGlobalId() <
            second.getGlobalId();
    }

private:
    // Session identifiers

    std::string id_;
    std::string resourceId_;

    // Persistent identifiers

    std::string globalId_;
    std::string resourceGlobalId_;
    std::string sceneGlobalId_;

    // Native model references

    CollectionPtr element_;
    CollectionPtr resource_;
    ReferencePtr reference_;

    // Native model binding validation

    void validateBinding() const {
        if (
            id_.empty() ||
            resourceId_.empty() ||
            !element_ ||
            !resource_ ||
            !reference_
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Invalid version binding"
            );
        }

        if (
            !AasProfile::isGlobalId(globalId_) ||
            !AasProfile::isGlobalId(resourceGlobalId_) ||
            !AasProfile::isGlobalId(sceneGlobalId_)
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Invalid version binding identifiers",
                json{
                    {"id", id_}
                }
            );
        }

        if (
            !AasProfile::hasSemanticId(
                element_,
                AasProfile::versionSemanticName
            )
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Version binding does not reference a managed version",
                json{
                    {"id", id_}
                }
            );
        }

        if (
            !AasProfile::hasSemanticId(
                resource_,
                AasProfile::resourceSemanticName
            )
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Version owner is not a managed resource",
                json{
                    {"id", id_}
                }
            );
        }

        const std::string actualGlobalId =
            AasProfile::readGlobalId(
                element_,
                AasProfile::versionPrefix
            );

        if (actualGlobalId != globalId_) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Version binding identifier mismatch",
                json{
                    {"id", id_},
                    {"expectedGlobalId", globalId_},
                    {"actualGlobalId", actualGlobalId}
                }
            );
        }

        const std::string actualResourceGlobalId =
            AasProfile::readGlobalId(
                resource_,
                AasProfile::resourcePrefix
            );

        if (
            actualResourceGlobalId !=
            resourceGlobalId_
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Version owner identifier mismatch",
                json{
                    {"id", id_},
                    {
                        "expectedGlobalId",
                        resourceGlobalId_
                    },
                    {
                        "actualGlobalId",
                        actualResourceGlobalId
                    }
                }
            );
        }

        const auto versions =
            AasProfile::getCollection(
                resource_,
                AasProfile::versionsIdShort
            );

        const auto& elements =
            AasProfile::getElements(versions);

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
                "Version does not belong to its registered resource",
                json{
                    {"id", id_},
                    {"resourceId", resourceId_}
                }
            );
        }

        validateReferenceBinding();
    }

    void validateReferenceBinding() const {
        using KeyType = AasProfile::KeyType;
        using ReferenceType = AasProfile::ReferenceType;

        if (
            reference_->type() !=
                ReferenceType::kModelReference ||
            reference_->keys().size() != 6
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Invalid version model reference",
                json{
                    {"id", id_}
                }
            );
        }

        const auto& keys =
            reference_->keys();

        for (const auto& key : keys) {
            if (!key) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Version model reference contains a null key",
                    json{
                        {"id", id_}
                    }
                );
            }
        }

        if (
            keys[0]->type() !=
            KeyType::kSubmodel
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Version model reference must start with a submodel",
                json{
                    {"id", id_}
                }
            );
        }

        for (
            std::size_t i = 1;
            i < keys.size();
            ++i
        ) {
            if (
                keys[i]->type() !=
                KeyType::kSubmodelElementCollection
            ) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Invalid version model reference key type",
                    json{
                        {"id", id_}
                    }
                );
            }
        }

        const std::string expectedSceneIdShort =
            AasProfile::makeIdShort(
                AasProfile::scenePrefix,
                sceneGlobalId_
            );

        const std::string expectedResourceIdShort =
            AasProfile::getIdShort(resource_);

        const std::string expectedVersionIdShort =
            AasProfile::getIdShort(element_);

        if (
            AasProfile::toUtf8(
                keys[1]->value()
            ) != expectedSceneIdShort ||
            AasProfile::toUtf8(
                keys[2]->value()
            ) != AasProfile::resourcesIdShort ||
            AasProfile::toUtf8(
                keys[3]->value()
            ) != expectedResourceIdShort ||
            AasProfile::toUtf8(
                keys[4]->value()
            ) != AasProfile::versionsIdShort ||
            AasProfile::toUtf8(
                keys[5]->value()
            ) != expectedVersionIdShort
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Version model reference path mismatch",
                json{
                    {"id", id_}
                }
            );
        }
    }

    // Creation parameter validation

    static void validateCreationParameters(
        const std::string& globalId,
        const std::string& description,
        const std::optional<std::string>& createdBy,
        const std::string& timestamp
    ) {
        if (!AasProfile::isGlobalId(globalId)) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Invalid version persistent identifier",
                json{
                    {"globalId", globalId}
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
                "Invalid version description",
                json{
                    {"field", "description"}
                }
            );
        }

        if (
            createdBy.has_value() &&
            (
                createdBy->empty() ||
                !AasProfile::isSerializableString(
                    *createdBy
                )
            )
        ) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Version author must be a non-empty serializable string or null",
                json{
                    {"field", "createdBy"}
                }
            );
        }

        if (!AasProfile::isDateTime(timestamp)) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Invalid version creation timestamp",
                json{
                    {"field", "createdAt"},
                    {"value", timestamp}
                }
            );
        }
    }

    static void validateFileMetadata(
        const std::vector<FileInfo>& files
    ) {
        std::unordered_set<std::string> paths;

        for (const auto& file : files) {
            const FileInput input{
                file.path,
                file.contentType,
                file.role
            };

            input.validate();

            if (
                !AasProfile::isSha256(
                    file.sha256
                )
            ) {
                throw ProtocolException(
                    "INVALID_PARAMETERS",
                    "Invalid file SHA-256 digest",
                    json{
                        {"path", file.path}
                    }
                );
            }

            if (!paths.insert(file.path).second) {
                throw ProtocolException(
                    "INVALID_PARAMETERS",
                    "Duplicate file path in version",
                    json{
                        {"path", file.path}
                    }
                );
            }
        }
    }
};

} // namespace aas_editor