#pragma once

#include "profile.hpp"
#include "protocol.hpp"
#include "version.hpp"

#include <algorithm>
#include <memory>
#include <optional>
#include <string>
#include <utility>
#include <vector>

namespace aas_editor {

// Indexed provenance relationship

class Relationship final {
public:
    using CollectionPtr = AasProfile::CollectionPtr;
    using SubmodelPtr = AasProfile::SubmodelPtr;
    using ReferencePtr = AasProfile::ReferencePtr;
    using RelationshipPtr = AasProfile::RelationshipPtr;
    using ElementPtr = AasProfile::ElementPtr;

    Relationship(
        std::string id,
        const AasProfile::RelationshipDefinition& definition,
        const Version& source,
        const Version& target,
        SubmodelPtr provenance
    )
        : id_(std::move(id)),
          globalId_(definition.globalId),
          sourceId_(source.getId()),
          targetId_(target.getId()),
          sourceGlobalId_(definition.sourceGlobalId),
          targetGlobalId_(definition.targetGlobalId),
          element_(definition.element),
          sourceElement_(source.getElement()),
          targetElement_(target.getElement()),
          provenance_(std::move(provenance)) {
        validateBinding(
            definition,
            source,
            target
        );

        reference_ = AasProfile::createRelationshipReference(
            provenance_,
            element_
        );
    }

    // Session identifiers

    const std::string& getId() const noexcept {
        return id_;
    }

    const std::string& getSourceId() const noexcept {
        return sourceId_;
    }

    const std::string& getTargetId() const noexcept {
        return targetId_;
    }

    // Persistent identifiers

    const std::string& getGlobalId() const noexcept {
        return globalId_;
    }

    const std::string& getSourceGlobalId() const noexcept {
        return sourceGlobalId_;
    }

    const std::string& getTargetGlobalId() const noexcept {
        return targetGlobalId_;
    }

    // Native AAS access

    const RelationshipPtr& getElement() const noexcept {
        return element_;
    }

    const CollectionPtr& getSourceElement() const noexcept {
        return sourceElement_;
    }

    const CollectionPtr& getTargetElement() const noexcept {
        return targetElement_;
    }

    const SubmodelPtr& getProvenanceSubmodel() const noexcept {
        return provenance_;
    }

    const ReferencePtr& getReference() const noexcept {
        return reference_;
    }

    std::string getIdShort() const {
        return AasProfile::getIdShort(element_);
    }

    ReferencePtr getSourceReference() const {
        if (
            !element_->first().has_value() ||
            !*element_->first()
        ) {
            throw ProtocolException(
                "INVALID_REFERENCE",
                "Relationship source reference is missing",
                json{
                    {"relationshipId", id_}
                }
            );
        }

        return *element_->first();
    }

    ReferencePtr getTargetReference() const {
        if (
            !element_->second().has_value() ||
            !*element_->second()
        ) {
            throw ProtocolException(
                "INVALID_REFERENCE",
                "Relationship target reference is missing",
                json{
                    {"relationshipId", id_}
                }
            );
        }

        return *element_->second();
    }

    // Semantic relationship type

    std::string getType() const {
        const std::string type =
            AasProfile::getSemanticId(element_);

        if (!isValidType(type)) {
            throw ProtocolException(
                "PROFILE_VALIDATION_ERROR",
                "Invalid relationship semantic identifier",
                json{
                    {"relationshipId", id_}
                }
            );
        }

        return type;
    }

    bool isRevisionRelationship() const {
        return getType() ==
            AasProfile::revisionRelationshipType;
    }

    bool isOperational() const {
        return AasProfile::isOperationalRelationship(
            getType()
        );
    }

    // Provenance lifecycle

    bool isSourceSealed() const {
        return AasProfile::readBoolean(
            sourceElement_,
            AasProfile::sealedIdShort
        );
    }

    bool isTargetSealed() const {
        return AasProfile::readBoolean(
            targetElement_,
            AasProfile::sealedIdShort
        );
    }

    bool isEditable() const {
        return !isSourceSealed();
    }

    void requireEditable() const {
        if (!isEditable()) {
            throw ProtocolException(
                "VERSION_SEALED",
                "Relationship source version is permanently sealed",
                json{
                    {"relationshipId", id_},
                    {"sourceId", sourceId_}
                }
            );
        }
    }

    void requireSealedTarget() const {
        if (!isTargetSealed()) {
            throw ProtocolException(
                "DEPENDENCY_NOT_SEALED",
                "Relationship target version must be sealed",
                json{
                    {"relationshipId", id_},
                    {"targetId", targetId_}
                }
            );
        }
    }

    // Relationship matching

    bool hasSource(
        const std::string& versionId
    ) const noexcept {
        return sourceId_ == versionId;
    }

    bool hasTarget(
        const std::string& versionId
    ) const noexcept {
        return targetId_ == versionId;
    }

    bool hasSourceGlobalId(
        const std::string& globalId
    ) const noexcept {
        return sourceGlobalId_ == globalId;
    }

    bool hasTargetGlobalId(
        const std::string& globalId
    ) const noexcept {
        return targetGlobalId_ == globalId;
    }

    bool involvesVersion(
        const std::string& versionId
    ) const noexcept {
        return
            hasSource(versionId) ||
            hasTarget(versionId);
    }

    bool involvesVersionGlobalId(
        const std::string& globalId
    ) const noexcept {
        return
            hasSourceGlobalId(globalId) ||
            hasTargetGlobalId(globalId);
    }

    bool matches(
        const std::string& sourceId,
        const std::string& targetId,
        const std::string& type
    ) const {
        return
            sourceId_ == sourceId &&
            targetId_ == targetId &&
            getType() == type;
    }

    bool matchesGlobalIds(
        const std::string& sourceGlobalId,
        const std::string& targetGlobalId,
        const std::string& type
    ) const {
        return
            sourceGlobalId_ == sourceGlobalId &&
            targetGlobalId_ == targetGlobalId &&
            getType() == type;
    }

    // Relationship type validation

    static bool isValidType(
        const std::string& type
    ) {
        return
            AasProfile::isAbsoluteUri(type) &&
            !AasProfile::startsWith(
                type,
                "urn:aas-cli:profile:"
            );
    }

    static void validateType(
        const std::string& type
    ) {
        if (!isValidType(type)) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Relationship type must be a non-reserved absolute URI",
                json{
                    {"field", "type"},
                    {"value", type}
                }
            );
        }
    }

    // Endpoint validation

    static void validateEndpoints(
        const Version& source,
        const Version& target
    ) {
        validateDistinctEndpoints(
            source.getId(),
            source.getGlobalId(),
            source.getElement(),
            target
        );

        validateSharedSubmodel(
            source.getReference(),
            target.getReference()
        );

        source.requireEditableProvenance();
        target.requireSealedDependency();
    }

    static void validateCreationParameters(
        const std::string& globalId,
        const Version& source,
        const Version& target,
        const std::string& type
    ) {
        if (!AasProfile::isGlobalId(globalId)) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Invalid relationship persistent identifier",
                json{
                    {"globalId", globalId}
                }
            );
        }

        validateType(type);

        validateEndpoints(
            source,
            target
        );
    }

    // Relationship creation

    static RelationshipPtr create(
        const SubmodelPtr& provenance,
        const std::string& globalId,
        const Version& source,
        const Version& target,
        const std::string& type
    ) {
        validateCreationParameters(
            globalId,
            source,
            target,
            type
        );

        validateProvenanceSubmodel(provenance);

        const auto relationships =
            AasProfile::getCollection(
                provenance,
                AasProfile::relationshipsIdShort
            );

        const std::string idShort =
            AasProfile::makeIdShort(
                AasProfile::relationshipPrefix,
                globalId
            );

        if (
            AasProfile::findElement(
                relationships,
                idShort
            )
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Relationship persistent identifier already exists",
                json{
                    {"globalId", globalId}
                }
            );
        }

        // Construct a detached native AAS relationship.
        // AasProject must validate graph uniqueness and cycles
        // before inserting it into the native model.

        return AasProfile::createRelationship(
            globalId,
            cloneModelReference(
                source.getReference()
            ),
            cloneModelReference(
                target.getReference()
            ),
            type
        );
    }

    // Update parameter validation

    void validateUpdateParameters(
        const Version* target,
        const std::optional<std::string>& type
    ) const {
        if (
            !target &&
            !type.has_value()
        ) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "At least one editable relationship field must be provided",
                json{
                    {"relationshipId", id_}
                }
            );
        }

        if (type.has_value()) {
            validateType(*type);
        }

        requireEditable();

        if (target) {
            validateDistinctEndpoints(
                sourceId_,
                sourceGlobalId_,
                sourceElement_,
                *target
            );

            validateSharedSubmodel(
                getSourceReference(),
                target->getReference()
            );

            target->requireSealedDependency();
        } else {
            requireSealedTarget();
        }
    }

    // Relationship mutation

    bool update(
        const Version* target,
        const std::optional<std::string>& type
    ) {
        validateUpdateParameters(
            target,
            type
        );

        const bool targetChanged =
            target &&
            (
                targetId_ != target->getId() ||
                targetGlobalId_ != target->getGlobalId() ||
                !AasProfile::referencesEqual(
                    getTargetReference(),
                    target->getReference()
                )
            );

        const bool typeChanged =
            type.has_value() &&
            getType() != *type;

        if (!targetChanged && !typeChanged) {
            return false;
        }

        // Prepare every replacement before modifying the native model.

        ReferencePtr newTargetReference;
        ReferencePtr newSemanticReference;

        std::string newTargetId;
        std::string newTargetGlobalId;

        CollectionPtr newTargetElement;

        if (targetChanged) {
            newTargetReference =
                cloneModelReference(
                    target->getReference()
                );

            newTargetId =
                target->getId();

            newTargetGlobalId =
                target->getGlobalId();

            newTargetElement =
                target->getElement();
        }

        if (typeChanged) {
            newSemanticReference =
                AasProfile::createExternalReference(
                    *type
                );
        }

        // AasProject must check the resulting graph before calling
        // this method, excluding the previous relationship edge.

        if (targetChanged) {
            element_->set_second(
                std::move(newTargetReference)
            );

            targetId_ =
                std::move(newTargetId);

            targetGlobalId_ =
                std::move(newTargetGlobalId);

            targetElement_ =
                std::move(newTargetElement);
        }

        if (typeChanged) {
            element_->set_semantic_id(
                std::move(newSemanticReference)
            );
        }

        // AasProject coordinates provenance indexes, timestamps,
        // dirty state and mutation recovery.

        return true;
    }

    // Deletion constraints

    void requireDeletable() const {
        requireEditable();

        // Incoming native references must be checked
        // by AasProject before removing the relationship.
        //
        // Source and target versions remain unchanged.
    }

    // JSON representation

    json toJson() const {
        return json{
            {"id", id_},
            {"globalId", globalId_},
            {"sourceId", sourceId_},
            {"targetId", targetId_},
            {"type", getType()},
            {"editable", isEditable()}
        };
    }

    // Deterministic ordering

    static bool compareByGlobalId(
        const Relationship& first,
        const Relationship& second
    ) noexcept {
        return
            first.getGlobalId() <
            second.getGlobalId();
    }

private:
    // Session identifiers

    std::string id_;
    std::string globalId_;

    std::string sourceId_;
    std::string targetId_;

    // Persistent endpoint identifiers

    std::string sourceGlobalId_;
    std::string targetGlobalId_;

    // Native model references

    RelationshipPtr element_;

    CollectionPtr sourceElement_;
    CollectionPtr targetElement_;

    SubmodelPtr provenance_;

    ReferencePtr reference_;

    // Native model binding validation

    void validateBinding(
        const AasProfile::RelationshipDefinition& definition,
        const Version& source,
        const Version& target
    ) const {
        if (
            id_.empty() ||
            sourceId_.empty() ||
            targetId_.empty() ||
            !element_ ||
            !sourceElement_ ||
            !targetElement_ ||
            !provenance_
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Invalid relationship binding"
            );
        }

        if (
            !AasProfile::isGlobalId(globalId_) ||
            !AasProfile::isGlobalId(sourceGlobalId_) ||
            !AasProfile::isGlobalId(targetGlobalId_)
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Invalid relationship binding identifiers",
                json{
                    {"relationshipId", id_}
                }
            );
        }

        validateProvenanceSubmodel(
            provenance_
        );

        if (
            element_->model_type() !=
            aas::types::ModelType::kRelationshipElement
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Relationship binding must reference a native RelationshipElement",
                json{
                    {"relationshipId", id_}
                }
            );
        }

        const std::string actualGlobalId =
            AasProfile::globalIdFromIdShort(
                AasProfile::relationshipPrefix,
                getIdShort()
            );

        if (actualGlobalId != globalId_) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Relationship binding identifier mismatch",
                json{
                    {"relationshipId", id_},
                    {"expectedGlobalId", globalId_},
                    {"actualGlobalId", actualGlobalId}
                }
            );
        }

        if (
            source.getGlobalId() != sourceGlobalId_ ||
            target.getGlobalId() != targetGlobalId_
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Relationship endpoint identifier mismatch",
                json{
                    {"relationshipId", id_}
                }
            );
        }

        validateDistinctEndpoints(
            sourceId_,
            sourceGlobalId_,
            sourceElement_,
            target
        );

        validateSharedSubmodel(
            source.getReference(),
            target.getReference()
        );

        if (
            !AasProfile::referencesEqual(
                getSourceReference(),
                source.getReference()
            )
        ) {
            throw ProtocolException(
                "INVALID_REFERENCE",
                "Relationship source reference does not match the indexed version",
                json{
                    {"relationshipId", id_},
                    {"sourceId", sourceId_}
                }
            );
        }

        if (
            !AasProfile::referencesEqual(
                getTargetReference(),
                target.getReference()
            )
        ) {
            throw ProtocolException(
                "INVALID_REFERENCE",
                "Relationship target reference does not match the indexed version",
                json{
                    {"relationshipId", id_},
                    {"targetId", targetId_}
                }
            );
        }

        if (getType() != definition.type) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Relationship semantic identifier mismatch",
                json{
                    {"relationshipId", id_},
                    {"expectedType", definition.type},
                    {"actualType", getType()}
                }
            );
        }

        // A loaded relationship may have a sealed source.
        // Only mutations require the source to remain editable.

        requireSealedTarget();

        const auto relationships =
            AasProfile::getCollection(
                provenance_,
                AasProfile::relationshipsIdShort
            );

        const auto& elements =
            AasProfile::getElements(
                relationships
            );

        const ElementPtr nativeElement =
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
                "Relationship does not belong to the registered provenance submodel",
                json{
                    {"relationshipId", id_}
                }
            );
        }
    }

    // Provenance submodel validation

    static void validateProvenanceSubmodel(
        const SubmodelPtr& provenance
    ) {
        if (
            !provenance ||
            AasProfile::getIdShort(provenance) !=
                AasProfile::provenanceIdShort ||
            !AasProfile::hasSemanticId(
                provenance,
                AasProfile::provenanceIdShort
            )
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Invalid Provenance profile submodel"
            );
        }

        if (
            provenance->kind().has_value() &&
            *provenance->kind() !=
                aas::types::ModellingKind::kInstance
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Provenance submodel must be an instance"
            );
        }

        static_cast<void>(
            AasProfile::getCollection(
                provenance,
                AasProfile::relationshipsIdShort
            )
        );
    }

    // Endpoint identity validation

    static void validateDistinctEndpoints(
        const std::string& sourceId,
        const std::string& sourceGlobalId,
        const CollectionPtr& sourceElement,
        const Version& target
    ) {
        if (
            sourceId == target.getId() ||
            sourceGlobalId == target.getGlobalId() ||
            sourceElement == target.getElement()
        ) {
            throw ProtocolException(
                "INVALID_RELATION",
                "Relationship source and target must be different versions",
                json{
                    {"sourceId", sourceId},
                    {"targetId", target.getId()}
                }
            );
        }
    }

    // Project reference validation

    static void validateSharedSubmodel(
        const ReferencePtr& source,
        const ReferencePtr& target
    ) {
        using KeyType = AasProfile::KeyType;
        using ReferenceType = AasProfile::ReferenceType;

        if (
            !source ||
            !target ||
            source->type() != ReferenceType::kModelReference ||
            target->type() != ReferenceType::kModelReference ||
            source->keys().size() != 6 ||
            target->keys().size() != 6 ||
            !source->keys().front() ||
            !target->keys().front()
        ) {
            throw ProtocolException(
                "INVALID_REFERENCE",
                "Relationship endpoints must be complete version references"
            );
        }

        const auto& sourceKey =
            source->keys().front();

        const auto& targetKey =
            target->keys().front();

        if (
            sourceKey->type() != KeyType::kSubmodel ||
            targetKey->type() != KeyType::kSubmodel
        ) {
            throw ProtocolException(
                "INVALID_REFERENCE",
                "Relationship endpoint references must start with a submodel"
            );
        }

        if (
            sourceKey->value() !=
            targetKey->value()
        ) {
            throw ProtocolException(
                "INVALID_RELATION",
                "Relationship endpoints must belong to the same project"
            );
        }
    }

    // Native reference cloning

    static ReferencePtr cloneModelReference(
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

        // Each relationship owns independent reference objects
        // rather than sharing mutable references with other entities.

        return AasProfile::createModelReference(
            keys
        );
    }
};

} // namespace aas_editor