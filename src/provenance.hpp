#pragma once

#include "profile.hpp"
#include "protocol.hpp"
#include "relationship.hpp"
#include "resource.hpp"
#include "version.hpp"

#include <algorithm>
#include <cstddef>
#include <optional>
#include <queue>
#include <string>
#include <tuple>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

namespace aas_editor {

// Provenance traversal result

struct ProvenanceTraversal {
    std::string rootId;
    std::vector<std::string> versionIds;
    std::vector<std::string> relationshipIds;

    json toJson() const {
        return json{
            {"rootId", rootId},
            {"versionIds", versionIds},
            {"relationshipIds", relationshipIds}
        };
    }
};

// Outdated dependency information

struct OutdatedReason {
    std::string dependencyResourceId;
    std::string requiredVersionId;
    std::optional<std::string> activeVersionId;

    json toJson() const {
        return json{
            {"dependencyResourceId", dependencyResourceId},
            {"requiredVersionId", requiredVersionId},
            {
                "activeVersionId",
                activeVersionId.has_value()
                    ? json(*activeVersionId)
                    : json(nullptr)
            }
        };
    }
};

// Outdated version information

struct OutdatedVersion {
    std::string versionId;
    std::string resourceId;
    std::string sceneId;
    std::vector<OutdatedReason> reasons;

    json toJson() const {
        json entries = json::array();

        for (const auto& reason : reasons) {
            entries.push_back(
                reason.toJson()
            );
        }

        return json{
            {"versionId", versionId},
            {"resourceId", resourceId},
            {"sceneId", sceneId},
            {"reasons", std::move(entries)}
        };
    }
};

// Read-only provenance graph

class Provenance final {
public:
    using VersionList = std::vector<const Version*>;
    using ResourceList = std::vector<const Resource*>;
    using RelationshipList = std::vector<const Relationship*>;

    Provenance(
        const VersionList& versions,
        const RelationshipList& relationships
    ) {
        buildVersionIndex(versions);

        buildRelationshipIndex(relationships);

        buildAdjacencyIndexes();
    }

    // Graph metadata

    std::size_t getVersionCount() const noexcept {
        return versions_.size();
    }

    std::size_t getRelationshipCount() const noexcept {
        return edges_.size();
    }

    bool containsVersion(
        const std::string& id
    ) const {
        return versions_.count(id) != 0;
    }

    bool containsRelationship(
        const std::string& id
    ) const {
        return relationshipIndexes_.count(id) != 0;
    }

    // Version access

    const Version& getVersion(
        const std::string& id
    ) const {
        const auto iterator =
            versions_.find(id);

        if (iterator == versions_.end()) {
            throw ProtocolException(
                "ENTITY_NOT_FOUND",
                "Version not found in provenance graph",
                json{
                    {"id", id}
                }
            );
        }

        return *iterator->second;
    }

    // Direct relationship access

    RelationshipList getOutgoingRelationships(
        const std::string& versionId,
        bool operationalOnly = false
    ) const {
        static_cast<void>(
            getVersion(versionId)
        );

        return getAdjacentRelationships(
            outgoing_,
            versionId,
            operationalOnly
        );
    }

    RelationshipList getIncomingRelationships(
        const std::string& versionId,
        bool operationalOnly = false
    ) const {
        static_cast<void>(
            getVersion(versionId)
        );

        return getAdjacentRelationships(
            incoming_,
            versionId,
            operationalOnly
        );
    }

    // Relationship filtering

    RelationshipList getRelationships(
        const std::optional<std::string>& sourceId =
            std::nullopt,
        const std::optional<std::string>& targetId =
            std::nullopt
    ) const {
        if (sourceId.has_value()) {
            static_cast<void>(
                getVersion(*sourceId)
            );
        }

        if (targetId.has_value()) {
            static_cast<void>(
                getVersion(*targetId)
            );
        }

        RelationshipList result;

        if (sourceId.has_value()) {
            const auto iterator =
                outgoing_.find(*sourceId);

            if (iterator == outgoing_.end()) {
                return result;
            }

            for (const std::size_t index : iterator->second) {
                const Edge& edge =
                    edges_.at(index);

                if (
                    targetId.has_value() &&
                    edge.targetId != *targetId
                ) {
                    continue;
                }

                result.push_back(
                    edge.relationship
                );
            }

            return result;
        }

        if (targetId.has_value()) {
            const auto iterator =
                incoming_.find(*targetId);

            if (iterator == incoming_.end()) {
                return result;
            }

            for (const std::size_t index : iterator->second) {
                result.push_back(
                    edges_.at(index).relationship
                );
            }

            return result;
        }

        result.reserve(edges_.size());

        for (const auto& edge : edges_) {
            result.push_back(
                edge.relationship
            );
        }

        return result;
    }

    // Provenance ancestors

    ProvenanceTraversal getAncestors(
        const std::string& versionId,
        bool recursive = true
    ) const {
        return traverse(
            versionId,
            Direction::Ancestors,
            recursive,
            false
        );
    }

    // Provenance descendants

    ProvenanceTraversal getDescendants(
        const std::string& versionId,
        bool recursive = true
    ) const {
        return traverse(
            versionId,
            Direction::Descendants,
            recursive,
            false
        );
    }

    // Operational dependencies

    ProvenanceTraversal getOperationalAncestors(
        const std::string& versionId,
        bool recursive = true
    ) const {
        return traverse(
            versionId,
            Direction::Ancestors,
            recursive,
            true
        );
    }

    ProvenanceTraversal getOperationalDescendants(
        const std::string& versionId,
        bool recursive = true
    ) const {
        return traverse(
            versionId,
            Direction::Descendants,
            recursive,
            true
        );
    }

    // Relationship existence

    const Relationship* findRelationship(
        const std::string& sourceId,
        const std::string& targetId,
        const std::string& type,
        const std::optional<std::string>& excludedRelationshipId =
            std::nullopt
    ) const {
        static_cast<void>(
            getVersion(sourceId)
        );

        static_cast<void>(
            getVersion(targetId)
        );

        const auto iterator =
            outgoing_.find(sourceId);

        if (iterator == outgoing_.end()) {
            return nullptr;
        }

        for (const std::size_t index : iterator->second) {
            const Edge& edge =
                edges_.at(index);

            if (
                excludedRelationshipId.has_value() &&
                edge.id == *excludedRelationshipId
            ) {
                continue;
            }

            if (
                edge.targetId == targetId &&
                edge.type == type
            ) {
                return edge.relationship;
            }
        }

        return nullptr;
    }

    bool hasRelationship(
        const std::string& sourceId,
        const std::string& targetId,
        const std::string& type,
        const std::optional<std::string>& excludedRelationshipId =
            std::nullopt
    ) const {
        return findRelationship(
            sourceId,
            targetId,
            type,
            excludedRelationshipId
        ) != nullptr;
    }

    // Path detection

    bool hasPath(
        const std::string& sourceId,
        const std::string& targetId,
        const std::optional<std::string>& excludedRelationshipId =
            std::nullopt,
        bool operationalOnly = false
    ) const {
        static_cast<void>(
            getVersion(sourceId)
        );

        static_cast<void>(
            getVersion(targetId)
        );

        if (sourceId == targetId) {
            return true;
        }

        std::unordered_set<std::string> visited;

        std::queue<std::string> pending;

        visited.insert(sourceId);

        pending.push(sourceId);

        while (!pending.empty()) {
            const std::string current =
                pending.front();

            pending.pop();

            const auto iterator =
                outgoing_.find(current);

            if (iterator == outgoing_.end()) {
                continue;
            }

            for (
                const std::size_t index :
                iterator->second
            ) {
                const Edge& edge =
                    edges_.at(index);

                if (
                    excludedRelationshipId.has_value() &&
                    edge.id == *excludedRelationshipId
                ) {
                    continue;
                }

                if (
                    operationalOnly &&
                    !edge.operational
                ) {
                    continue;
                }

                if (edge.targetId == targetId) {
                    return true;
                }

                if (
                    visited.insert(
                        edge.targetId
                    ).second
                ) {
                    pending.push(
                        edge.targetId
                    );
                }
            }
        }

        return false;
    }

    // Global cycle detection

    bool hasCycle() const {
        std::unordered_map<
            std::string,
            std::size_t
        > incomingCounts;

        incomingCounts.reserve(
            versions_.size()
        );

        for (const auto& item : versions_) {
            incomingCounts.emplace(
                item.first,
                0
            );
        }

        // All relationship types participate in cycle detection,
        // including historical revision relationships.

        for (const auto& edge : edges_) {
            ++incomingCounts.at(
                edge.targetId
            );
        }

        std::queue<std::string> pending;

        for (const auto& item : incomingCounts) {
            if (item.second == 0) {
                pending.push(item.first);
            }
        }

        std::size_t processed = 0;

        while (!pending.empty()) {
            const std::string current =
                pending.front();

            pending.pop();

            ++processed;

            const auto iterator =
                outgoing_.find(current);

            if (iterator == outgoing_.end()) {
                continue;
            }

            for (
                const std::size_t index :
                iterator->second
            ) {
                const Edge& edge =
                    edges_.at(index);

                auto& count =
                    incomingCounts.at(
                        edge.targetId
                    );

                --count;

                if (count == 0) {
                    pending.push(
                        edge.targetId
                    );
                }
            }
        }

        return processed != versions_.size();
    }

    void requireAcyclic() const {
        if (hasCycle()) {
            throw ProtocolException(
                "PROVENANCE_CYCLE",
                "Provenance graph contains a cycle"
            );
        }
    }

    // Prospective cycle detection

    bool wouldCreateCycle(
        const std::string& sourceId,
        const std::string& targetId,
        const std::optional<std::string>& excludedRelationshipId =
            std::nullopt
    ) const {
        static_cast<void>(
            getVersion(sourceId)
        );

        static_cast<void>(
            getVersion(targetId)
        );

        if (sourceId == targetId) {
            return true;
        }

        // Adding source -> target creates a cycle if target
        // can already reach source.

        return hasPath(
            targetId,
            sourceId,
            excludedRelationshipId,
            false
        );
    }

    // Relationship mutation validation

    void validateRelationship(
        const std::string& sourceId,
        const std::string& targetId,
        const std::string& type,
        const std::optional<std::string>& excludedRelationshipId =
            std::nullopt
    ) const {
        const Version& source =
            getVersion(sourceId);

        const Version& target =
            getVersion(targetId);

        Relationship::validateType(type);

        Relationship::validateEndpoints(
            source,
            target
        );

        if (excludedRelationshipId.has_value()) {
            const Edge& existing =
                getEdge(*excludedRelationshipId);

            if (existing.sourceId != sourceId) {
                throw ProtocolException(
                    "INVALID_RELATION",
                    "Relationship source cannot be modified",
                    json{
                        {
                            "relationshipId",
                            *excludedRelationshipId
                        },
                        {"sourceId", sourceId}
                    }
                );
            }

            existing.relationship->requireEditable();
        }

        const Relationship* duplicate =
            findRelationship(
                sourceId,
                targetId,
                type,
                excludedRelationshipId
            );

        if (duplicate) {
            throw ProtocolException(
                "DUPLICATE_RELATION",
                "An identical provenance relationship already exists",
                json{
                    {"sourceId", sourceId},
                    {"targetId", targetId},
                    {"type", type},
                    {
                        "existingRelationshipId",
                        duplicate->getId()
                    }
                }
            );
        }

        if (
            wouldCreateCycle(
                sourceId,
                targetId,
                excludedRelationshipId
            )
        ) {
            throw ProtocolException(
                "PROVENANCE_CYCLE",
                "Relationship would create a provenance cycle",
                json{
                    {"sourceId", sourceId},
                    {"targetId", targetId},
                    {"type", type}
                }
            );
        }
    }

    void validateRelationshipCreation(
        const Version& source,
        const Version& target,
        const std::string& type
    ) const {
        requireIndexedVersion(source);

        requireIndexedVersion(target);

        validateRelationship(
            source.getId(),
            target.getId(),
            type
        );
    }

    void validateRelationshipUpdate(
        const Relationship& relationship,
        const Version* target,
        const std::optional<std::string>& type
    ) const {
        const Edge& existing =
            getEdge(
                relationship.getId()
            );

        if (
            existing.relationship !=
            &relationship
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Relationship does not match the indexed relationship",
                json{
                    {
                        "relationshipId",
                        relationship.getId()
                    }
                }
            );
        }

        if (target) {
            requireIndexedVersion(*target);
        }

        relationship.validateUpdateParameters(
            target,
            type
        );

        const std::string targetId =
            target
                ? target->getId()
                : existing.targetId;

        const std::string relationshipType =
            type.has_value()
                ? *type
                : existing.type;

        validateRelationship(
            existing.sourceId,
            targetId,
            relationshipType,
            relationship.getId()
        );
    }

    // Dependency lifecycle validation

    void requireSealedDependencies(
        const std::string& versionId
    ) const {
        static_cast<void>(
            getVersion(versionId)
        );

        const auto iterator =
            outgoing_.find(versionId);

        if (iterator == outgoing_.end()) {
            return;
        }

        // Sealing applies to every provenance relationship,
        // including historical revision relationships.

        for (
            const std::size_t index :
            iterator->second
        ) {
            const Edge& edge =
                edges_.at(index);

            const Version& dependency =
                getVersion(edge.targetId);

            if (!dependency.isSealed()) {
                throw ProtocolException(
                    "DEPENDENCY_NOT_SEALED",
                    "Version references an unsealed dependency",
                    json{
                        {"versionId", versionId},
                        {"dependencyId", dependency.getId()},
                        {"relationshipId", edge.id}
                    }
                );
            }
        }
    }

    // Outdated version detection

    std::vector<OutdatedVersion> getOutdated(
        const ResourceList& resources,
        const std::optional<std::string>& sceneId =
            std::nullopt
    ) const {
        const ResourceIndex resourceIndex =
            buildResourceIndex(resources);

        const ActiveVersionIndex activeVersions =
            buildActiveVersionIndex(
                resourceIndex
            );

        std::vector<OutdatedVersion> result;

        for (
            const Version* version :
            orderedVersions_
        ) {
            if (!version->isActive()) {
                continue;
            }

            const Resource& resource =
                requireResource(
                    resourceIndex,
                    version->getResourceId()
                );

            // The scene filter limits only the returned versions.
            // Dependency traversal remains project-wide.

            if (
                sceneId.has_value() &&
                resource.getSceneId() != *sceneId
            ) {
                continue;
            }

            auto reasons =
                collectOutdatedReasons(
                    *version,
                    resourceIndex,
                    activeVersions
                );

            if (reasons.empty()) {
                continue;
            }

            result.push_back(
                OutdatedVersion{
                    version->getId(),
                    resource.getId(),
                    resource.getSceneId(),
                    std::move(reasons)
                }
            );
        }

        return result;
    }

    json getOutdatedJson(
        const ResourceList& resources,
        const std::optional<std::string>& sceneId =
            std::nullopt
    ) const {
        json result = json::array();

        for (
            const auto& version :
            getOutdated(resources, sceneId)
        ) {
            result.push_back(
                version.toJson()
            );
        }

        return result;
    }

    // Single-version obsolescence

    bool isOutdated(
        const std::string& versionId,
        const ResourceList& resources
    ) const {
        const Version& version =
            getVersion(versionId);

        if (!version.isActive()) {
            return false;
        }

        const ResourceIndex resourceIndex =
            buildResourceIndex(resources);

        const ActiveVersionIndex activeVersions =
            buildActiveVersionIndex(
                resourceIndex
            );

        return !collectOutdatedReasons(
            version,
            resourceIndex,
            activeVersions
        ).empty();
    }

private:
    // Graph traversal direction

    enum class Direction {
        Ancestors,
        Descendants
    };

    // Immutable indexed relationship data

    struct Edge {
        std::string id;
        std::string globalId;

        std::string sourceId;
        std::string targetId;

        std::string type;

        bool operational;

        const Relationship* relationship;
    };

    using VersionIndex = std::unordered_map<
        std::string,
        const Version*
    >;

    using ResourceIndex = std::unordered_map<
        std::string,
        const Resource*
    >;

    using ActiveVersionIndex = std::unordered_map<
        std::string,
        const Version*
    >;

    using AdjacencyIndex = std::unordered_map<
        std::string,
        std::vector<std::size_t>
    >;

    // Non-owning indexes

    VersionIndex versions_;

    VersionList orderedVersions_;

    std::vector<Edge> edges_;

    std::unordered_map<
        std::string,
        std::size_t
    > relationshipIndexes_;

    AdjacencyIndex outgoing_;
    AdjacencyIndex incoming_;

    // Version index construction

    void buildVersionIndex(
        const VersionList& versions
    ) {
        versions_.reserve(
            versions.size()
        );

        orderedVersions_.reserve(
            versions.size()
        );

        std::unordered_set<
            std::string
        > globalIds;

        globalIds.reserve(
            versions.size()
        );

        for (const Version* version : versions) {
            if (!version) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Provenance version index contains a null entry"
                );
            }

            if (
                version->getId().empty() ||
                version->getGlobalId().empty()
            ) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Provenance version has an invalid identifier"
                );
            }

            if (
                !versions_.emplace(
                    version->getId(),
                    version
                ).second
            ) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Duplicate version identifier in provenance graph",
                    json{
                        {"versionId", version->getId()}
                    }
                );
            }

            if (
                !globalIds.insert(
                    version->getGlobalId()
                ).second
            ) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Duplicate persistent version identifier",
                    json{
                        {"globalId", version->getGlobalId()}
                    }
                );
            }

            orderedVersions_.push_back(version);
        }

        std::sort(
            orderedVersions_.begin(),
            orderedVersions_.end(),
            [](const Version* first,
               const Version* second) {
                return
                    first->getGlobalId() <
                    second->getGlobalId();
            }
        );
    }

    // Relationship index construction

    void buildRelationshipIndex(
        const RelationshipList& relationships
    ) {
        edges_.reserve(
            relationships.size()
        );

        std::unordered_set<
            std::string
        > identifiers;

        std::unordered_set<
            std::string
        > globalIds;

        identifiers.reserve(
            relationships.size()
        );

        globalIds.reserve(
            relationships.size()
        );

        for (
            const Relationship* relationship :
            relationships
        ) {
            if (!relationship) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Provenance relationship index contains a null entry"
                );
            }

            validateIndexedRelationship(
                *relationship
            );

            if (
                !identifiers.insert(
                    relationship->getId()
                ).second
            ) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Duplicate relationship identifier in provenance graph",
                    json{
                        {
                            "relationshipId",
                            relationship->getId()
                        }
                    }
                );
            }

            if (
                !globalIds.insert(
                    relationship->getGlobalId()
                ).second
            ) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Duplicate persistent relationship identifier",
                    json{
                        {
                            "globalId",
                            relationship->getGlobalId()
                        }
                    }
                );
            }

            const std::string type =
                relationship->getType();

            edges_.push_back(
                Edge{
                    relationship->getId(),
                    relationship->getGlobalId(),
                    relationship->getSourceId(),
                    relationship->getTargetId(),
                    type,
                    AasProfile::isOperationalRelationship(type),
                    relationship
                }
            );
        }

        // Global ordering also determines the ordering of every
        // adjacency list and traversal.

        std::sort(
            edges_.begin(),
            edges_.end(),
            [](const Edge& first,
               const Edge& second) {
                return
                    first.globalId <
                    second.globalId;
            }
        );

        relationshipIndexes_.reserve(
            edges_.size()
        );

        for (
            std::size_t i = 0;
            i < edges_.size();
            ++i
        ) {
            relationshipIndexes_.emplace(
                edges_[i].id,
                i
            );
        }
    }

    // Indexed relationship validation

    void validateIndexedRelationship(
        const Relationship& relationship
    ) const {
        if (
            relationship.getId().empty() ||
            relationship.getGlobalId().empty()
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Provenance relationship has an invalid identifier"
            );
        }

        const auto sourceIterator =
            versions_.find(
                relationship.getSourceId()
            );

        const auto targetIterator =
            versions_.find(
                relationship.getTargetId()
            );

        if (
            sourceIterator == versions_.end() ||
            targetIterator == versions_.end()
        ) {
            throw ProtocolException(
                "INVALID_REFERENCE",
                "Provenance relationship references an unknown version",
                json{
                    {
                        "relationshipId",
                        relationship.getId()
                    },
                    {"sourceId", relationship.getSourceId()},
                    {"targetId", relationship.getTargetId()}
                }
            );
        }

        const Version& source =
            *sourceIterator->second;

        const Version& target =
            *targetIterator->second;

        if (
            source.getGlobalId() !=
                relationship.getSourceGlobalId() ||
            target.getGlobalId() !=
                relationship.getTargetGlobalId() ||
            source.getElement() !=
                relationship.getSourceElement() ||
            target.getElement() !=
                relationship.getTargetElement()
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Provenance relationship endpoint index is inconsistent",
                json{
                    {
                        "relationshipId",
                        relationship.getId()
                    }
                }
            );
        }

        if (
            source.getId() == target.getId()
        ) {
            throw ProtocolException(
                "INVALID_RELATION",
                "Provenance relationship cannot reference its own source",
                json{
                    {
                        "relationshipId",
                        relationship.getId()
                    }
                }
            );
        }

        if (!target.isSealed()) {
            throw ProtocolException(
                "DEPENDENCY_NOT_SEALED",
                "Provenance relationship target must be sealed",
                json{
                    {
                        "relationshipId",
                        relationship.getId()
                    },
                    {"targetId", target.getId()}
                }
            );
        }

        if (
            !AasProfile::referencesEqual(
                relationship.getSourceReference(),
                source.getReference()
            ) ||
            !AasProfile::referencesEqual(
                relationship.getTargetReference(),
                target.getReference()
            )
        ) {
            throw ProtocolException(
                "INVALID_REFERENCE",
                "Provenance relationship native references are inconsistent",
                json{
                    {
                        "relationshipId",
                        relationship.getId()
                    }
                }
            );
        }
    }

    // Adjacency index construction

    void buildAdjacencyIndexes() {
        outgoing_.reserve(
            versions_.size()
        );

        incoming_.reserve(
            versions_.size()
        );

        for (const auto& item : versions_) {
            outgoing_.emplace(
                item.first,
                std::vector<std::size_t>{}
            );

            incoming_.emplace(
                item.first,
                std::vector<std::size_t>{}
            );
        }

        std::unordered_map<
            std::string,
            std::unordered_map<
                std::string,
                std::unordered_set<std::string>
            >
        > uniqueRelationships;

        for (
            std::size_t index = 0;
            index < edges_.size();
            ++index
        ) {
            const Edge& edge =
                edges_[index];

            const bool inserted =
                uniqueRelationships[
                    edge.sourceId
                ][
                    edge.targetId
                ].insert(
                    edge.type
                ).second;

            if (!inserted) {
                throw ProtocolException(
                    "DUPLICATE_RELATION",
                    "Duplicate relationship in provenance graph",
                    json{
                        {"relationshipId", edge.id},
                        {"sourceId", edge.sourceId},
                        {"targetId", edge.targetId},
                        {"type", edge.type}
                    }
                );
            }

            outgoing_.at(
                edge.sourceId
            ).push_back(index);

            incoming_.at(
                edge.targetId
            ).push_back(index);
        }
    }

    // Indexed relationship access

    const Edge& getEdge(
        const std::string& relationshipId
    ) const {
        const auto iterator =
            relationshipIndexes_.find(
                relationshipId
            );

        if (
            iterator ==
            relationshipIndexes_.end()
        ) {
            throw ProtocolException(
                "ENTITY_NOT_FOUND",
                "Relationship not found in provenance graph",
                json{
                    {"id", relationshipId}
                }
            );
        }

        return edges_.at(
            iterator->second
        );
    }

    void requireIndexedVersion(
        const Version& version
    ) const {
        const Version& indexed =
            getVersion(
                version.getId()
            );

        if (&indexed != &version) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Version does not match the indexed version",
                json{
                    {"versionId", version.getId()}
                }
            );
        }
    }

    // Adjacent relationship collection

    RelationshipList getAdjacentRelationships(
        const AdjacencyIndex& adjacency,
        const std::string& versionId,
        bool operationalOnly
    ) const {
        RelationshipList result;

        const auto iterator =
            adjacency.find(versionId);

        if (iterator == adjacency.end()) {
            return result;
        }

        result.reserve(
            iterator->second.size()
        );

        for (
            const std::size_t index :
            iterator->second
        ) {
            const Edge& edge =
                edges_.at(index);

            if (
                operationalOnly &&
                !edge.operational
            ) {
                continue;
            }

            result.push_back(
                edge.relationship
            );
        }

        return result;
    }

    // Breadth-first graph traversal

    ProvenanceTraversal traverse(
        const std::string& rootId,
        Direction direction,
        bool recursive,
        bool operationalOnly
    ) const {
        static_cast<void>(
            getVersion(rootId)
        );

        ProvenanceTraversal result;

        result.rootId = rootId;

        const AdjacencyIndex& adjacency =
            direction == Direction::Ancestors
                ? outgoing_
                : incoming_;

        std::unordered_set<
            std::string
        > visitedVersions;

        std::unordered_set<
            std::string
        > visitedRelationships;

        std::queue<std::string> pending;

        // The root is never included in the returned version IDs.

        visitedVersions.insert(rootId);

        pending.push(rootId);

        while (!pending.empty()) {
            const std::string current =
                pending.front();

            pending.pop();

            const auto iterator =
                adjacency.find(current);

            if (iterator != adjacency.end()) {
                for (
                    const std::size_t index :
                    iterator->second
                ) {
                    const Edge& edge =
                        edges_.at(index);

                    if (
                        operationalOnly &&
                        !edge.operational
                    ) {
                        continue;
                    }

                    const std::string& next =
                        direction == Direction::Ancestors
                            ? edge.targetId
                            : edge.sourceId;

                    // Preserve distinct relationships even when
                    // several edges lead to an already visited version.

                    if (
                        visitedRelationships.insert(
                            edge.id
                        ).second
                    ) {
                        result.relationshipIds.push_back(
                            edge.id
                        );
                    }

                    if (
                        visitedVersions.insert(
                            next
                        ).second
                    ) {
                        result.versionIds.push_back(
                            next
                        );

                        if (recursive) {
                            pending.push(next);
                        }
                    }
                }
            }

            if (!recursive) {
                break;
            }
        }

        return result;
    }

    // Resource index construction

    static ResourceIndex buildResourceIndex(
        const ResourceList& resources
    ) {
        ResourceIndex result;

        result.reserve(
            resources.size()
        );

        std::unordered_set<
            std::string
        > globalIds;

        globalIds.reserve(
            resources.size()
        );

        for (
            const Resource* resource :
            resources
        ) {
            if (!resource) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Resource index contains a null entry"
                );
            }

            if (
                resource->getId().empty() ||
                resource->getGlobalId().empty()
            ) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Resource has an invalid identifier"
                );
            }

            if (
                !result.emplace(
                    resource->getId(),
                    resource
                ).second
            ) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Duplicate resource identifier",
                    json{
                        {"resourceId", resource->getId()}
                    }
                );
            }

            if (
                !globalIds.insert(
                    resource->getGlobalId()
                ).second
            ) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Duplicate persistent resource identifier",
                    json{
                        {"globalId", resource->getGlobalId()}
                    }
                );
            }
        }

        return result;
    }

    static const Resource& requireResource(
        const ResourceIndex& resources,
        const std::string& resourceId
    ) {
        const auto iterator =
            resources.find(resourceId);

        if (iterator == resources.end()) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Version references an unknown indexed resource",
                json{
                    {"resourceId", resourceId}
                }
            );
        }

        return *iterator->second;
    }

    // Active version index construction

    ActiveVersionIndex buildActiveVersionIndex(
        const ResourceIndex& resources
    ) const {
        ActiveVersionIndex result;

        result.reserve(
            resources.size()
        );

        std::unordered_map<
            std::string,
            VersionList
        > versionsByResource;

        versionsByResource.reserve(
            resources.size()
        );

        for (const auto& item : resources) {
            result.emplace(
                item.first,
                nullptr
            );

            versionsByResource.emplace(
                item.first,
                VersionList{}
            );
        }

        for (
            const Version* version :
            orderedVersions_
        ) {
            const Resource& resource =
                requireResource(
                    resources,
                    version->getResourceId()
                );

            if (!resource.ownsVersion(*version)) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Provenance version ownership is inconsistent",
                    json{
                        {"resourceId", resource.getId()},
                        {"versionId", version->getId()}
                    }
                );
            }

            versionsByResource.at(
                resource.getId()
            ).push_back(version);
        }

        for (const auto& item : resources) {
            const Resource& resource =
                *item.second;

            const VersionList& versions =
                versionsByResource.at(
                    resource.getId()
                );

            // Resource resolves the active native reference
            // and validates consistency with the version index.

            const Version* activeVersion =
                resource.getActiveVersion(
                    versions
                );

            result.at(
                resource.getId()
            ) = activeVersion;
        }

        return result;
    }

    // Operational obsolescence analysis

    std::vector<OutdatedReason> collectOutdatedReasons(
        const Version& version,
        const ResourceIndex& resources,
        const ActiveVersionIndex& activeVersions
    ) const {
        std::vector<OutdatedReason> result;

        if (!version.isActive()) {
            return result;
        }

        // Historical revision edges are excluded from the traversal
        // itself, not only from the final list of reasons.
        //
        // A dependency reachable exclusively through wasRevisionOf
        // must not make the current version outdated.

        const ProvenanceTraversal dependencies =
            getOperationalAncestors(
                version.getId(),
                true
            );

        result.reserve(
            dependencies.versionIds.size()
        );

        for (
            const std::string& dependencyId :
            dependencies.versionIds
        ) {
            const Version& dependency =
                getVersion(dependencyId);

            const Resource& dependencyResource =
                requireResource(
                    resources,
                    dependency.getResourceId()
                );

            const Version* activeVersion =
                activeVersions.at(
                    dependencyResource.getId()
                );

            // The required version must be the current active
            // version of its resource.

            if (
                activeVersion &&
                activeVersion->getGlobalId() ==
                    dependency.getGlobalId()
            ) {
                continue;
            }

            result.push_back(
                OutdatedReason{
                    dependencyResource.getId(),
                    dependency.getId(),
                    activeVersion
                        ? std::optional<std::string>(
                            activeVersion->getId()
                        )
                        : std::nullopt
                }
            );
        }

        // Traversal already deduplicates required version IDs.
        // Multiple distinct required versions of the same resource
        // remain distinct reasons.

        std::sort(
            result.begin(),
            result.end(),
            [&resources, this](
                const OutdatedReason& first,
                const OutdatedReason& second
            ) {
                const Resource& firstResource =
                    requireResource(
                        resources,
                        first.dependencyResourceId
                    );

                const Resource& secondResource =
                    requireResource(
                        resources,
                        second.dependencyResourceId
                    );

                if (
                    firstResource.getGlobalId() !=
                    secondResource.getGlobalId()
                ) {
                    return
                        firstResource.getGlobalId() <
                        secondResource.getGlobalId();
                }

                const Version& firstVersion =
                    getVersion(
                        first.requiredVersionId
                    );

                const Version& secondVersion =
                    getVersion(
                        second.requiredVersionId
                    );

                if (
                    firstVersion.getNumber() !=
                    secondVersion.getNumber()
                ) {
                    return
                        firstVersion.getNumber() <
                        secondVersion.getNumber();
                }

                return
                    firstVersion.getGlobalId() <
                    secondVersion.getGlobalId();
            }
        );

        return result;
    }
};

} // namespace aas_editor