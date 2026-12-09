#pragma once

#include "profile.hpp"
#include "protocol.hpp"
#include "resource.hpp"

#include <algorithm>
#include <cstddef>
#include <memory>
#include <optional>
#include <string>
#include <unordered_set>
#include <utility>
#include <vector>

namespace aas_editor {

// Indexed project scene

class Scene final {
public:
    using CollectionPtr = AasProfile::CollectionPtr;
    using SubmodelPtr = AasProfile::SubmodelPtr;
    using ReferencePtr = AasProfile::ReferencePtr;
    using DataType = AasProfile::DataType;

    using ResourceList = std::vector<const Resource*>;

    Scene(
        std::string id,
        const AasProfile::SceneDefinition& definition,
        SubmodelPtr scenes
    )
        : id_(std::move(id)),
          globalId_(definition.globalId),
          element_(definition.element),
          scenes_(std::move(scenes)) {
        validateBinding();

        reference_ = AasProfile::createSceneReference(
            scenes_,
            element_
        );
    }

    // Session identifiers

    const std::string& getId() const noexcept {
        return id_;
    }

    // Persistent identifiers

    const std::string& getGlobalId() const noexcept {
        return globalId_;
    }

    // Native AAS access

    const CollectionPtr& getElement() const noexcept {
        return element_;
    }

    const SubmodelPtr& getScenesSubmodel() const noexcept {
        return scenes_;
    }

    const ReferencePtr& getReference() const noexcept {
        return reference_;
    }

    std::string getIdShort() const {
        return AasProfile::getIdShort(element_);
    }

    CollectionPtr getResourcesElement() const {
        return AasProfile::getCollection(
            element_,
            AasProfile::resourcesIdShort
        );
    }

    // Scene metadata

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

    bool ownsResource(
        const Resource& resource
    ) const noexcept {
        return
            resource.getSceneId() == id_ &&
            resource.getSceneGlobalId() == globalId_ &&
            resource.getSceneElement() == element_;
    }

    void requireOwnedResource(
        const Resource& resource
    ) const {
        if (!ownsResource(resource)) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Resource does not belong to the specified scene",
                json{
                    {"sceneId", id_},
                    {"resourceId", resource.getId()}
                }
            );
        }
    }

    // Native resources

    std::vector<CollectionPtr> getNativeResources() const {
        std::vector<CollectionPtr> result;

        const auto resources =
            getResourcesElement();

        for (
            const auto& element :
            AasProfile::getElements(resources)
        ) {
            if (!AasProfile::isResourceElement(element)) {
                continue;
            }

            result.push_back(
                AasProfile::requireManagedCollection(
                    element,
                    AasProfile::resourcePrefix,
                    AasProfile::resourceSemanticName
                )
            );
        }

        std::sort(
            result.begin(),
            result.end(),
            [](const CollectionPtr& first,
               const CollectionPtr& second) {
                return
                    AasProfile::readGlobalId(
                        first,
                        AasProfile::resourcePrefix
                    ) <
                    AasProfile::readGlobalId(
                        second,
                        AasProfile::resourcePrefix
                    );
            }
        );

        return result;
    }

    std::size_t getResourceCount() const {
        std::size_t count = 0;

        for (
            const auto& element :
            AasProfile::getElements(
                getResourcesElement()
            )
        ) {
            if (AasProfile::isResourceElement(element)) {
                ++count;
            }
        }

        return count;
    }

    bool hasResources() const {
        return getResourceCount() != 0;
    }

    bool isEmpty() const {
        return !hasResources();
    }

    // Indexed resource access

    ResourceList getResources(
        const ResourceList& indexedResources
    ) const {
        ResourceList result;

        std::unordered_set<std::string> identifiers;

        std::unordered_set<
            const aas::types::ISubmodelElementCollection*
        > nativeElements;

        for (
            const Resource* resource :
            indexedResources
        ) {
            if (!resource) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Resource index contains a null entry"
                );
            }

            if (
                resource->getSceneId() != id_ &&
                resource->getSceneGlobalId() != globalId_
            ) {
                continue;
            }

            if (!ownsResource(*resource)) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Resource ownership index is inconsistent",
                    json{
                        {"sceneId", id_},
                        {"resourceId", resource->getId()}
                    }
                );
            }

            if (
                !identifiers.insert(
                    resource->getId()
                ).second
            ) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Duplicate resource identifier in index",
                    json{
                        {"resourceId", resource->getId()}
                    }
                );
            }

            if (
                !nativeElements.insert(
                    resource->getElement().get()
                ).second
            ) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Duplicate native resource in index",
                    json{
                        {"resourceId", resource->getId()}
                    }
                );
            }

            result.push_back(resource);
        }

        const auto nativeResources =
            getNativeResources();

        if (
            result.size() !=
            nativeResources.size()
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Resource index does not match the native scene",
                json{
                    {"sceneId", id_},
                    {"indexedCount", result.size()},
                    {"nativeCount", nativeResources.size()}
                }
            );
        }

        for (const auto& resource : nativeResources) {
            if (
                nativeElements.count(
                    resource.get()
                ) == 0
            ) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Native resource is missing from the index",
                    json{
                        {"sceneId", id_},
                        {
                            "globalId",
                            AasProfile::readGlobalId(
                                resource,
                                AasProfile::resourcePrefix
                            )
                        }
                    }
                );
            }
        }

        std::sort(
            result.begin(),
            result.end(),
            [](const Resource* first,
               const Resource* second) {
                return
                    first->getGlobalId() <
                    second->getGlobalId();
            }
        );

        return result;
    }

    std::vector<std::string> getResourceIds(
        const ResourceList& indexedResources
    ) const {
        const auto resources =
            getResources(indexedResources);

        std::vector<std::string> result;

        result.reserve(resources.size());

        for (const Resource* resource : resources) {
            result.push_back(
                resource->getId()
            );
        }

        return result;
    }

    const Resource* findResource(
        const ResourceList& indexedResources,
        const std::string& resourceId
    ) const {
        const auto resources =
            getResources(indexedResources);

        for (const Resource* resource : resources) {
            if (resource->getId() == resourceId) {
                return resource;
            }
        }

        return nullptr;
    }

    const Resource& requireResource(
        const ResourceList& indexedResources,
        const std::string& resourceId
    ) const {
        const Resource* resource =
            findResource(
                indexedResources,
                resourceId
            );

        if (!resource) {
            throw ProtocolException(
                "ENTITY_NOT_FOUND",
                "Resource not found in scene",
                json{
                    {"sceneId", id_},
                    {"resourceId", resourceId}
                }
            );
        }

        return *resource;
    }

    const Resource* findResourceByGlobalId(
        const ResourceList& indexedResources,
        const std::string& resourceGlobalId
    ) const {
        const auto resources =
            getResources(indexedResources);

        for (const Resource* resource : resources) {
            if (
                resource->getGlobalId() ==
                resourceGlobalId
            ) {
                return resource;
            }
        }

        return nullptr;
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

        // Resolve and validate both properties before mutation.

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
                "Invalid scene modification timestamp",
                json{
                    {"sceneId", id_}
                }
            );
        }

        if (timestamp < getCreatedAt()) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Scene modification timestamp precedes creation",
                json{
                    {"sceneId", id_}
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

    // Deletion constraints

    void requireDeletable() const {
        if (hasResources()) {
            throw ProtocolException(
                "SCENE_NOT_EMPTY",
                "Scene cannot be deleted because it contains resources",
                json{
                    {"sceneId", id_},
                    {"resourceCount", getResourceCount()}
                }
            );
        }

        // Incoming native references must be checked
        // by AasProject before removing the scene.
        //
        // No physical directory or resource file is removed.
    }

    // JSON representation

    json toJson(
        const ResourceList& indexedResources
    ) const {
        const auto resources =
            getResources(indexedResources);

        json resourceIds = json::array();

        for (const Resource* resource : resources) {
            resourceIds.push_back(
                resource->getId()
            );
        }

        return json{
            {"id", id_},
            {"globalId", globalId_},
            {"name", getName()},
            {"description", getDescription()},
            {"createdAt", getCreatedAt()},
            {"updatedAt", getUpdatedAt()},
            {
                "resourceIds",
                std::move(resourceIds)
            }
        };
    }

    // Scene creation

    static CollectionPtr create(
        const SubmodelPtr& scenes,
        const std::string& globalId,
        const std::string& name,
        const std::string& description,
        const std::string& timestamp
    ) {
        validateCreationParameters(
            globalId,
            name,
            description,
            timestamp
        );

        if (!scenes) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Scenes submodel is null"
            );
        }

        validateScenesSubmodel(scenes);

        const std::string idShort =
            AasProfile::makeIdShort(
                AasProfile::scenePrefix,
                globalId
            );

        if (
            AasProfile::findElement(
                scenes,
                idShort
            )
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Scene persistent identifier already exists",
                json{
                    {"globalId", globalId}
                }
            );
        }

        // Construct a detached native AAS element.
        // AasProject inserts it and updates the global indexes.

        return AasProfile::createScene(
            globalId,
            name,
            description,
            timestamp
        );
    }

    // Deterministic ordering

    static bool compareByGlobalId(
        const Scene& first,
        const Scene& second
    ) noexcept {
        return
            first.getGlobalId() <
            second.getGlobalId();
    }

private:
    // Session identifiers

    std::string id_;

    // Persistent identifiers

    std::string globalId_;

    // Native model references

    CollectionPtr element_;
    SubmodelPtr scenes_;
    ReferencePtr reference_;

    // Native model binding validation

    void validateBinding() const {
        if (
            id_.empty() ||
            !element_ ||
            !scenes_
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Invalid scene binding"
            );
        }

        if (!AasProfile::isGlobalId(globalId_)) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Invalid scene persistent identifier",
                json{
                    {"sceneId", id_},
                    {"globalId", globalId_}
                }
            );
        }

        validateScenesSubmodel(scenes_);

        if (
            !AasProfile::hasSemanticId(
                element_,
                AasProfile::sceneSemanticName
            )
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Scene binding does not reference a managed scene",
                json{
                    {"sceneId", id_}
                }
            );
        }

        const std::string actualGlobalId =
            AasProfile::readGlobalId(
                element_,
                AasProfile::scenePrefix
            );

        if (actualGlobalId != globalId_) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Scene binding identifier mismatch",
                json{
                    {"sceneId", id_},
                    {"expectedGlobalId", globalId_},
                    {"actualGlobalId", actualGlobalId}
                }
            );
        }

        const auto& elements =
            AasProfile::getElements(scenes_);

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
                "Scene does not belong to its registered submodel",
                json{
                    {"sceneId", id_}
                }
            );
        }

        static_cast<void>(
            getResourcesElement()
        );

        static_cast<void>(
            AasProfile::getProperty(
                element_,
                AasProfile::nameIdShort,
                DataType::kString
            )
        );

        static_cast<void>(
            AasProfile::getProperty(
                element_,
                AasProfile::descriptionIdShort,
                DataType::kString
            )
        );

        static_cast<void>(
            AasProfile::getProperty(
                element_,
                AasProfile::createdAtIdShort,
                DataType::kDateTime
            )
        );

        static_cast<void>(
            AasProfile::getProperty(
                element_,
                AasProfile::updatedAtIdShort,
                DataType::kDateTime
            )
        );
    }

    // Submodel validation

    static void validateScenesSubmodel(
        const SubmodelPtr& scenes
    ) {
        if (
            !scenes ||
            AasProfile::getIdShort(scenes) !=
                AasProfile::scenesIdShort ||
            !AasProfile::hasSemanticId(
                scenes,
                AasProfile::scenesIdShort
            )
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Invalid Scenes profile submodel"
            );
        }

        if (
            scenes->kind().has_value() &&
            *scenes->kind() !=
                aas::types::ModellingKind::kInstance
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Scenes submodel must be an instance"
            );
        }
    }

    // Creation parameter validation

    static void validateCreationParameters(
        const std::string& globalId,
        const std::string& name,
        const std::string& description,
        const std::string& timestamp
    ) {
        if (!AasProfile::isGlobalId(globalId)) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Invalid scene persistent identifier",
                json{
                    {"globalId", globalId}
                }
            );
        }

        validateName(name);

        validateDescription(description);

        if (!AasProfile::isDateTime(timestamp)) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Invalid scene creation timestamp",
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
                "At least one editable scene field must be provided"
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
                "Scene name must be a non-empty serializable string",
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
                "Invalid scene description",
                json{
                    {"field", "description"}
                }
            );
        }
    }
};

} // namespace aas_editor