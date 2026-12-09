#pragma once

#include "protocol.hpp"

#include <aas_core/aas_3_1/common.hpp>
#include <aas_core/aas_3_1/iteration.hpp>
#include <aas_core/aas_3_1/jsonization.hpp>
#include <aas_core/aas_3_1/types.hpp>
#include <aas_core/aas_3_1/verification.hpp>

#include <openssl/rand.h>

#include <algorithm>
#include <array>
#include <charconv>
#include <chrono>
#include <cstdint>
#include <ctime>
#include <iomanip>
#include <limits>
#include <map>
#include <memory>
#include <optional>
#include <queue>
#include <regex>
#include <set>
#include <sstream>
#include <string>
#include <tuple>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

namespace aas_editor {

namespace aas = aas_core::aas_3_1;

class AasProfile final {
public:
    using Environment = aas::types::IEnvironment;
    using EnvironmentPtr = std::shared_ptr<Environment>;
    using ClassPtr = std::shared_ptr<aas::types::IClass>;
    using ShellPtr = std::shared_ptr<aas::types::IAssetAdministrationShell>;
    using SubmodelPtr = std::shared_ptr<aas::types::ISubmodel>;
    using ElementPtr = std::shared_ptr<aas::types::ISubmodelElement>;
    using CollectionPtr = std::shared_ptr<aas::types::ISubmodelElementCollection>;
    using PropertyPtr = std::shared_ptr<aas::types::IProperty>;
    using FilePtr = std::shared_ptr<aas::types::IFile>;
    using ReferencePtr = std::shared_ptr<aas::types::IReference>;
    using ReferenceElementPtr = std::shared_ptr<aas::types::IReferenceElement>;
    using RelationshipPtr = std::shared_ptr<aas::types::IRelationshipElement>;
    using KeyPtr = std::shared_ptr<aas::types::IKey>;

    using ElementList = std::vector<ElementPtr>;
    using KeyList = std::vector<KeyPtr>;

    using DataType = aas::types::DataTypeDefXsd;
    using KeyType = aas::types::KeyTypes;
    using ReferenceType = aas::types::ReferenceTypes;

    inline static constexpr const char* metamodelVersion = "3.1";
    inline static constexpr const char* profileVersion = "1.0.0";
    inline static constexpr const char* semanticNamespace = "urn:aas-cli:profile:1:";

    inline static constexpr const char* projectInformationIdShort = "ProjectInformation";
    inline static constexpr const char* scenesIdShort = "Scenes";
    inline static constexpr const char* provenanceIdShort = "Provenance";

    inline static constexpr const char* profileVersionIdShort = "ProfileVersion";
    inline static constexpr const char* globalIdIdShort = "GlobalId";
    inline static constexpr const char* nameIdShort = "Name";
    inline static constexpr const char* descriptionIdShort = "Description";
    inline static constexpr const char* typeIdShort = "Type";
    inline static constexpr const char* createdAtIdShort = "CreatedAt";
    inline static constexpr const char* updatedAtIdShort = "UpdatedAt";
    inline static constexpr const char* createdByIdShort = "CreatedBy";

    inline static constexpr const char* resourcesIdShort = "Resources";
    inline static constexpr const char* versionsIdShort = "Versions";
    inline static constexpr const char* activeVersionIdShort = "ActiveVersion";
    inline static constexpr const char* numberIdShort = "Number";
    inline static constexpr const char* sealedIdShort = "Sealed";

    inline static constexpr const char* filesIdShort = "Files";
    inline static constexpr const char* contentIdShort = "Content";
    inline static constexpr const char* roleIdShort = "Role";
    inline static constexpr const char* sizeIdShort = "Size";
    inline static constexpr const char* sha256IdShort = "SHA256";

    inline static constexpr const char* relationshipsIdShort = "Relationships";

    inline static constexpr const char* sceneSemanticName = "Scene";
    inline static constexpr const char* resourceSemanticName = "Resource";
    inline static constexpr const char* versionSemanticName = "Version";
    inline static constexpr const char* fileEntrySemanticName = "FileEntry";

    inline static constexpr const char* scenePrefix = "Scene_";
    inline static constexpr const char* resourcePrefix = "Resource_";
    inline static constexpr const char* versionPrefix = "Version_";
    inline static constexpr const char* relationshipPrefix = "Relationship_";
    inline static constexpr const char* filePrefix = "File_";

    inline static constexpr const char* revisionRelationshipType =
        "http://www.w3.org/ns/prov#wasRevisionOf";

    struct SceneDefinition {
        std::string globalId;
        CollectionPtr element;
        CollectionPtr resources;
    };

    struct ResourceDefinition {
        std::string globalId;
        std::string sceneGlobalId;
        CollectionPtr element;
        CollectionPtr versions;
        ReferenceElementPtr activeVersion;
    };

    struct VersionDefinition {
        std::string globalId;
        std::string sceneGlobalId;
        std::string resourceGlobalId;
        std::uint64_t number;
        bool sealed;
        CollectionPtr element;
        CollectionPtr files;
        ReferencePtr reference;
    };

    struct RelationshipDefinition {
        std::string globalId;
        std::string sourceGlobalId;
        std::string targetGlobalId;
        std::string type;
        RelationshipPtr element;
    };

    struct ProjectDefinition {
        ShellPtr shell;
        SubmodelPtr projectInformation;
        SubmodelPtr scenes;
        SubmodelPtr provenance;
        CollectionPtr relationships;

        std::vector<SceneDefinition> sceneDefinitions;
        std::vector<ResourceDefinition> resourceDefinitions;
        std::vector<VersionDefinition> versionDefinitions;
        std::vector<RelationshipDefinition> relationshipDefinitions;
    };

    AasProfile() = delete;

    // String conversion

    static std::wstring toWide(const std::string& value) {
        return aas::common::Utf8ToWstring(value);
    }

    static std::string toUtf8(const std::wstring& value) {
        return aas::common::WstringToUtf8(value);
    }

    static std::string semanticId(const std::string& name) {
        return std::string(semanticNamespace) + name;
    }

    static bool isOperationalRelationship(const std::string& type) {
        return type != revisionRelationshipType;
    }

    static bool startsWith(
        const std::string& value,
        const std::string& prefix
    ) {
        return value.size() >= prefix.size() &&
            value.compare(0, prefix.size(), prefix) == 0;
    }

    // Environment serialization

    static EnvironmentPtr createEnvironment() {
        return std::make_shared<aas::types::Environment>();
    }

    static EnvironmentPtr deserialize(const json& document) {
        if (!document.is_object()) {
            throw ProtocolException(
                "AAS_PARSE_ERROR",
                "AAS environment must be a JSON object"
            );
        }

        const auto result = aas::jsonization::EnvironmentFrom(document);

        if (!result.has_value()) {
            throw ProtocolException(
                "AAS_PARSE_ERROR",
                toUtf8(result.error().cause),
                json{
                    {"path", toUtf8(result.error().path.ToWstring())}
                }
            );
        }

        const EnvironmentPtr environment = *result;

        verifyPreservedFields(
            document,
            serialize(environment),
            ""
        );

        return environment;
    }

    static json serialize(const EnvironmentPtr& environment) {
        requireEnvironment(environment);

        return aas::jsonization::Serialize(*environment);
    }

    // Persistent identifiers

    static std::string generateGlobalId() {
        std::array<unsigned char, 16> bytes{};

        if (RAND_bytes(bytes.data(), static_cast<int>(bytes.size())) != 1) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Failed to generate UUID"
            );
        }

        bytes[6] = static_cast<unsigned char>(
            (bytes[6] & 0x0F) | 0x40
        );

        bytes[8] = static_cast<unsigned char>(
            (bytes[8] & 0x3F) | 0x80
        );

        std::ostringstream stream;

        stream << "urn:uuid:"
               << std::hex
               << std::nouppercase
               << std::setfill('0');

        for (std::size_t i = 0; i < bytes.size(); ++i) {
            if (i == 4 || i == 6 || i == 8 || i == 10) {
                stream << '-';
            }

            stream << std::setw(2)
                   << static_cast<unsigned int>(bytes[i]);
        }

        return stream.str();
    }

    static bool isGlobalId(const std::string& value) {
        static const std::regex pattern(
            R"(^urn:uuid:[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$)"
        );

        return std::regex_match(value, pattern);
    }

    static std::string makeIdShort(
        const std::string& prefix,
        const std::string& globalId
    ) {
        if (!isGlobalId(globalId)) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Invalid persistent identifier",
                json{
                    {"globalId", globalId}
                }
            );
        }

        std::string uuid = globalId.substr(9);

        uuid.erase(
            std::remove(uuid.begin(), uuid.end(), '-'),
            uuid.end()
        );

        return prefix + uuid;
    }

    static std::string globalIdFromIdShort(
        const std::string& prefix,
        const std::string& idShort
    ) {
        if (!startsWith(idShort, prefix)) {
            profileError(
                "Invalid idShort prefix",
                idShort
            );
        }

        const std::string uuid = idShort.substr(prefix.size());

        if (uuid.size() != 32) {
            profileError(
                "Invalid UUID length in idShort",
                idShort
            );
        }

        const std::string globalId =
            "urn:uuid:" +
            uuid.substr(0, 8) + "-" +
            uuid.substr(8, 4) + "-" +
            uuid.substr(12, 4) + "-" +
            uuid.substr(16, 4) + "-" +
            uuid.substr(20, 12);

        if (!isGlobalId(globalId)) {
            profileError(
                "Invalid UUID in idShort",
                idShort
            );
        }

        return globalId;
    }

    // Dates and common values

    static std::string nowUtc() {
        const auto now = std::chrono::system_clock::now();

        const std::time_t time =
            std::chrono::system_clock::to_time_t(now);

        std::tm utc{};

#ifdef _WIN32
        if (gmtime_s(&utc, &time) != 0) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Failed to obtain UTC time"
            );
        }
#else
        if (gmtime_r(&time, &utc) == nullptr) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Failed to obtain UTC time"
            );
        }
#endif

        std::ostringstream stream;

        stream << std::put_time(
            &utc,
            "%Y-%m-%dT%H:%M:%SZ"
        );

        return stream.str();
    }

    static bool isDateTime(const std::string& value) {
        static const std::regex pattern(
            R"(^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$)"
        );

        if (!std::regex_match(value, pattern)) {
            return false;
        }

        const std::wstring wide = toWide(value);

        return aas::verification::MatchesXsDateTimeUtc(wide) &&
            aas::verification::IsXsDateTimeUtc(wide);
    }

    static bool isResourceType(const std::string& value) {
        static const std::regex pattern(
            R"(^[A-Z][A-Z0-9_]*$)"
        );

        return std::regex_match(value, pattern);
    }

    static bool isSha256(const std::string& value) {
        static const std::regex pattern(
            R"(^[a-f0-9]{64}$)"
        );

        return std::regex_match(value, pattern);
    }

    static bool isAbsoluteUri(const std::string& value) {
        static const std::regex pattern(
            R"(^[A-Za-z][A-Za-z0-9+.-]*:.+$)"
        );

        return std::regex_match(value, pattern) &&
            aas::verification::MatchesXsAnyUri(toWide(value));
    }

    static bool isContentType(const std::string& value) {
        return !value.empty() &&
            aas::verification::MatchesMimeType(toWide(value));
    }

    static bool isSerializableString(const std::string& value) {
        return aas::verification::MatchesXmlSerializableString(
            toWide(value)
        );
    }

    // Relative resource paths

    static bool isRelativePath(const std::string& value) {
        if (
            value.empty() ||
            value.front() == '/' ||
            value.back() == '/'
        ) {
            return false;
        }

        if (!isSerializableString(value)) {
            return false;
        }

        static const std::regex reservedName(
            R"(^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\..*)?$)",
            std::regex_constants::icase
        );

        std::size_t start = 0;

        while (start < value.size()) {
            const std::size_t end = value.find('/', start);

            const std::string segment = value.substr(
                start,
                end == std::string::npos
                    ? std::string::npos
                    : end - start
            );

            if (
                segment.empty() ||
                segment == "." ||
                segment == ".." ||
                segment.back() == '.' ||
                segment.back() == ' '
            ) {
                return false;
            }

            if (std::regex_match(segment, reservedName)) {
                return false;
            }

            for (const unsigned char character : segment) {
                if (
                    character < 32 ||
                    character == 127 ||
                    character == '\\' ||
                    character == ':' ||
                    character == '*' ||
                    character == '?' ||
                    character == '"' ||
                    character == '<' ||
                    character == '>' ||
                    character == '|'
                ) {
                    return false;
                }
            }

            if (end == std::string::npos) {
                break;
            }

            start = end + 1;
        }

        return true;
    }

    static std::string encodeRelativePath(const std::string& value) {
        if (!isRelativePath(value)) {
            throw ProtocolException(
                "INVALID_FILE_PATH",
                "Invalid relative resource path",
                json{
                    {"path", value}
                }
            );
        }

        static constexpr char hex[] = "0123456789ABCDEF";

        std::string encoded;

        for (const unsigned char character : value) {
            if (isUriUnreserved(character) || character == '/') {
                encoded.push_back(static_cast<char>(character));
            } else {
                encoded.push_back('%');
                encoded.push_back(hex[(character >> 4) & 0x0F]);
                encoded.push_back(hex[character & 0x0F]);
            }
        }

        return encoded;
    }

    static std::string decodeRelativePath(const std::string& value) {
        std::string decoded;

        for (std::size_t i = 0; i < value.size(); ++i) {
            const unsigned char character = value[i];

            if (character == '%') {
                if (i + 2 >= value.size()) {
                    invalidEncodedPath(value);
                }

                const int high = hexValue(value[i + 1]);
                const int low = hexValue(value[i + 2]);

                if (high < 0 || low < 0) {
                    invalidEncodedPath(value);
                }

                const char byte = static_cast<char>(
                    (high << 4) | low
                );

                if (byte == '/' || byte == '\\' || byte == '\0') {
                    invalidEncodedPath(value);
                }

                decoded.push_back(byte);

                i += 2;
            } else {
                if (
                    !isUriUnreserved(character) &&
                    character != '/' &&
                    !isUriPathCharacter(character)
                ) {
                    invalidEncodedPath(value);
                }

                decoded.push_back(static_cast<char>(character));
            }
        }

        try {
            if (!isRelativePath(decoded)) {
                invalidEncodedPath(value);
            }

            // Reject invalid UTF-8 sequences.
            if (toUtf8(toWide(decoded)) != decoded) {
                invalidEncodedPath(value);
            }
        } catch (const ProtocolException&) {
            throw;
        } catch (const std::exception&) {
            invalidEncodedPath(value);
        }

        return decoded;
    }

    // Reference construction

    static KeyPtr createKey(
        KeyType type,
        const std::string& value
    ) {
        return std::make_shared<aas::types::Key>(
            type,
            toWide(value)
        );
    }

    static ReferencePtr createExternalReference(
        const std::string& identifier
    ) {
        return std::make_shared<aas::types::Reference>(
            ReferenceType::kExternalReference,
            KeyList{
                createKey(
                    KeyType::kGlobalReference,
                    identifier
                )
            }
        );
    }

    static ReferencePtr createModelReference(
        const KeyList& keys
    ) {
        if (keys.empty()) {
            throw ProtocolException(
                "INVALID_REFERENCE",
                "Model reference must contain at least one key"
            );
        }

        return std::make_shared<aas::types::Reference>(
            ReferenceType::kModelReference,
            keys
        );
    }

    static ReferencePtr createSubmodelReference(
        const SubmodelPtr& submodel
    ) {
        return createModelReference(
            KeyList{
                createKey(
                    KeyType::kSubmodel,
                    toUtf8(submodel->id())
                )
            }
        );
    }

    static ReferencePtr appendReferenceKey(
        const ReferencePtr& reference,
        KeyType type,
        const std::string& value
    ) {
        if (
            !reference ||
            reference->type() != ReferenceType::kModelReference
        ) {
            throw ProtocolException(
                "INVALID_REFERENCE",
                "Expected a model reference"
            );
        }

        KeyList keys;

        keys.reserve(reference->keys().size() + 1);

        for (const auto& key : reference->keys()) {
            keys.push_back(
                createKey(
                    key->type(),
                    toUtf8(key->value())
                )
            );
        }

        keys.push_back(
            createKey(type, value)
        );

        return createModelReference(keys);
    }

    static ReferencePtr createSceneReference(
        const SubmodelPtr& scenes,
        const CollectionPtr& scene
    ) {
        return appendReferenceKey(
            createSubmodelReference(scenes),
            KeyType::kSubmodelElementCollection,
            getIdShort(scene)
        );
    }

    static ReferencePtr createResourceReference(
        const SubmodelPtr& scenes,
        const CollectionPtr& scene,
        const CollectionPtr& resource
    ) {
        const auto sceneReference =
            createSceneReference(scenes, scene);

        const auto resourcesReference =
            appendReferenceKey(
                sceneReference,
                KeyType::kSubmodelElementCollection,
                resourcesIdShort
            );

        return appendReferenceKey(
            resourcesReference,
            KeyType::kSubmodelElementCollection,
            getIdShort(resource)
        );
    }

    static ReferencePtr createVersionReference(
        const SubmodelPtr& scenes,
        const CollectionPtr& scene,
        const CollectionPtr& resource,
        const CollectionPtr& version
    ) {
        const auto resourceReference =
            createResourceReference(
                scenes,
                scene,
                resource
            );

        const auto versionsReference =
            appendReferenceKey(
                resourceReference,
                KeyType::kSubmodelElementCollection,
                versionsIdShort
            );

        return appendReferenceKey(
            versionsReference,
            KeyType::kSubmodelElementCollection,
            getIdShort(version)
        );
    }

    static ReferencePtr createRelationshipReference(
        const SubmodelPtr& provenance,
        const RelationshipPtr& relationship
    ) {
        const auto parentReference =
            appendReferenceKey(
                createSubmodelReference(provenance),
                KeyType::kSubmodelElementCollection,
                relationshipsIdShort
            );

        return appendReferenceKey(
            parentReference,
            KeyType::kRelationshipElement,
            getIdShort(relationship)
        );
    }

    static bool referencesEqual(
        const ReferencePtr& first,
        const ReferencePtr& second
    ) {
        if (!first || !second) {
            return false;
        }

        if (
            first->type() != second->type() ||
            first->keys().size() != second->keys().size()
        ) {
            return false;
        }

        for (std::size_t i = 0; i < first->keys().size(); ++i) {
            const auto& left = first->keys()[i];
            const auto& right = second->keys()[i];

            if (
                !left ||
                !right ||
                left->type() != right->type() ||
                left->value() != right->value()
            ) {
                return false;
            }
        }

        return true;
    }

    static bool referenceHasPrefix(
        const ReferencePtr& reference,
        const ReferencePtr& prefix
    ) {
        if (!reference || !prefix) {
            return false;
        }

        if (
            reference->type() != ReferenceType::kModelReference ||
            prefix->type() != ReferenceType::kModelReference ||
            prefix->keys().size() > reference->keys().size()
        ) {
            return false;
        }

        // Compare values conservatively so that generic key types
        // cannot bypass reference protection during deletion.

        for (std::size_t i = 0; i < prefix->keys().size(); ++i) {
            if (
                !reference->keys()[i] ||
                !prefix->keys()[i] ||
                reference->keys()[i]->value() !=
                    prefix->keys()[i]->value()
            ) {
                return false;
            }
        }

        return true;
    }

    static bool hasIncomingReference(
        const EnvironmentPtr& environment,
        const ReferencePtr& target,
        const ClassPtr& excludedSubtree = nullptr
    ) {
        requireEnvironment(environment);

        std::unordered_set<const aas::types::IClass*> excluded;

        if (excludedSubtree) {
            excluded.insert(excludedSubtree.get());

            for (
                const auto& element :
                aas::iteration::Descent(excludedSubtree)
            ) {
                excluded.insert(element.get());
            }
        }

        const ClassPtr root = environment;

        for (const auto& element : aas::iteration::Descent(root)) {
            if (excluded.count(element.get()) != 0) {
                continue;
            }

            const auto reference =
                std::dynamic_pointer_cast<aas::types::IReference>(
                    element
                );

            if (
                reference &&
                referenceHasPrefix(reference, target)
            ) {
                return true;
            }
        }

        return false;
    }

    static std::string getExternalIdentifier(
        const ReferencePtr& reference
    ) {
        if (
            !reference ||
            reference->type() != ReferenceType::kExternalReference ||
            reference->keys().size() != 1 ||
            !reference->keys().front() ||
            reference->keys().front()->type() != KeyType::kGlobalReference
        ) {
            return "";
        }

        return toUtf8(
            reference->keys().front()->value()
        );
    }

    // Native element access

    static std::string getIdShort(
        const std::shared_ptr<aas::types::IReferable>& element
    ) {
        if (!element || !element->id_short().has_value()) {
            return "";
        }

        return toUtf8(*element->id_short());
    }

    static std::string getSemanticId(
        const std::shared_ptr<aas::types::IHasSemantics>& element
    ) {
        if (!element || !element->semantic_id().has_value()) {
            return "";
        }

        return getExternalIdentifier(
            *element->semantic_id()
        );
    }

    static bool hasSemanticId(
        const std::shared_ptr<aas::types::IHasSemantics>& element,
        const std::string& name
    ) {
        return getSemanticId(element) == semanticId(name);
    }

    static const ElementList& getElements(
        const SubmodelPtr& submodel
    ) {
        if (!submodel) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Submodel is null"
            );
        }

        static const ElementList empty;

        return submodel->submodel_elements().has_value()
            ? *submodel->submodel_elements()
            : empty;
    }

    static const ElementList& getElements(
        const CollectionPtr& collection
    ) {
        if (!collection) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Collection is null"
            );
        }

        static const ElementList empty;

        return collection->value().has_value()
            ? *collection->value()
            : empty;
    }

    static void setElements(
        const SubmodelPtr& submodel,
        ElementList elements
    ) {
        if (elements.empty()) {
            submodel->set_submodel_elements(
                aas::common::nullopt
            );
        } else {
            submodel->set_submodel_elements(
                std::move(elements)
            );
        }
    }

    static void setElements(
        const CollectionPtr& collection,
        ElementList elements
    ) {
        if (elements.empty()) {
            collection->set_value(
                aas::common::nullopt
            );
        } else {
            collection->set_value(
                std::move(elements)
            );
        }
    }

    template<typename ParentPtr>
    static void addElement(
        const ParentPtr& parent,
        const ElementPtr& element
    ) {
        if (!element) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Cannot insert a null element"
            );
        }

        const std::string idShort = getIdShort(element);

        if (idShort.empty()) {
            profileError(
                "Element must have an idShort",
                getIdShort(parent)
            );
        }

        ElementList elements = getElements(parent);

        for (const auto& existing : elements) {
            if (getIdShort(existing) == idShort) {
                profileError(
                    "Duplicate element idShort",
                    idShort
                );
            }
        }

        elements.push_back(element);

        setElements(
            parent,
            std::move(elements)
        );
    }

    template<typename ParentPtr>
    static bool removeElement(
        const ParentPtr& parent,
        const ElementPtr& element
    ) {
        ElementList elements = getElements(parent);

        const auto iterator = std::find(
            elements.begin(),
            elements.end(),
            element
        );

        if (iterator == elements.end()) {
            return false;
        }

        elements.erase(iterator);

        setElements(
            parent,
            std::move(elements)
        );

        return true;
    }

    static ElementPtr findElement(
        const ElementList& elements,
        const std::string& idShort
    ) {
        ElementPtr result;

        for (const auto& element : elements) {
            if (getIdShort(element) != idShort) {
                continue;
            }

            if (result) {
                profileError(
                    "Duplicate element idShort",
                    idShort
                );
            }

            result = element;
        }

        return result;
    }

    template<typename ParentPtr>
    static ElementPtr findElement(
        const ParentPtr& parent,
        const std::string& idShort
    ) {
        return findElement(
            getElements(parent),
            idShort
        );
    }

    template<typename ParentPtr>
    static ElementPtr requireElement(
        const ParentPtr& parent,
        const std::string& idShort
    ) {
        const auto element =
            findElement(parent, idShort);

        if (!element) {
            profileError(
                "Missing required element: " + idShort,
                getIdShort(parent) + "." + idShort
            );
        }

        return element;
    }

    template<typename ParentPtr>
    static CollectionPtr getCollection(
        const ParentPtr& parent,
        const std::string& idShort
    ) {
        const auto collection =
            std::dynamic_pointer_cast<
                aas::types::ISubmodelElementCollection
            >(
                requireElement(parent, idShort)
            );

        if (!collection) {
            profileError(
                "Expected SubmodelElementCollection",
                getIdShort(parent) + "." + idShort
            );
        }

        return collection;
    }

    template<typename ParentPtr>
    static PropertyPtr getProperty(
        const ParentPtr& parent,
        const std::string& idShort,
        DataType type
    ) {
        const auto property =
            std::dynamic_pointer_cast<aas::types::IProperty>(
                requireElement(parent, idShort)
            );

        if (
            !property ||
            property->value_type() != type ||
            !property->value().has_value()
        ) {
            profileError(
                "Invalid property or property value type",
                getIdShort(parent) + "." + idShort
            );
        }

        return property;
    }

    template<typename ParentPtr>
    static ReferenceElementPtr getReferenceElement(
        const ParentPtr& parent,
        const std::string& idShort
    ) {
        const auto element =
            std::dynamic_pointer_cast<
                aas::types::IReferenceElement
            >(
                requireElement(parent, idShort)
            );

        if (!element) {
            profileError(
                "Expected ReferenceElement",
                getIdShort(parent) + "." + idShort
            );
        }

        return element;
    }

    template<typename ParentPtr>
    static FilePtr getFile(
        const ParentPtr& parent,
        const std::string& idShort
    ) {
        const auto file =
            std::dynamic_pointer_cast<aas::types::IFile>(
                requireElement(parent, idShort)
            );

        if (
            !file ||
            !file->value().has_value() ||
            !file->content_type().has_value()
        ) {
            profileError(
                "Invalid File element",
                getIdShort(parent) + "." + idShort
            );
        }

        return file;
    }

    // Property values

    template<typename ParentPtr>
    static std::string readProperty(
        const ParentPtr& parent,
        const std::string& idShort,
        DataType type = DataType::kString
    ) {
        return toUtf8(
            *getProperty(parent, idShort, type)->value()
        );
    }

    template<typename ParentPtr>
    static std::optional<std::string> readOptionalString(
        const ParentPtr& parent,
        const std::string& idShort
    ) {
        if (!findElement(parent, idShort)) {
            return std::nullopt;
        }

        return readProperty(
            parent,
            idShort,
            DataType::kString
        );
    }

    template<typename ParentPtr>
    static bool readBoolean(
        const ParentPtr& parent,
        const std::string& idShort
    ) {
        const std::string value =
            readProperty(
                parent,
                idShort,
                DataType::kBoolean
            );

        if (value == "true" || value == "1") {
            return true;
        }

        if (value == "false" || value == "0") {
            return false;
        }

        profileError(
            "Invalid boolean property",
            getIdShort(parent) + "." + idShort
        );
    }

    template<typename ParentPtr>
    static std::uint64_t readUnsignedInteger(
        const ParentPtr& parent,
        const std::string& idShort,
        DataType type
    ) {
        const std::string value =
            readProperty(parent, idShort, type);

        std::uint64_t result = 0;

        const char* begin = value.data();
        const char* end = begin + value.size();

        if (begin != end && *begin == '+') {
            ++begin;
        }

        const auto conversion = std::from_chars(
            begin,
            end,
            result
        );

        if (
            begin == end ||
            conversion.ec != std::errc{} ||
            conversion.ptr != end
        ) {
            profileError(
                "Invalid unsigned integer property",
                getIdShort(parent) + "." + idShort
            );
        }

        if (
            type == DataType::kPositiveInteger &&
            result == 0
        ) {
            profileError(
                "Expected a positive integer",
                getIdShort(parent) + "." + idShort
            );
        }

        return result;
    }

    template<typename ParentPtr>
    static bool writeProperty(
        const ParentPtr& parent,
        const std::string& idShort,
        const std::string& value,
        DataType type = DataType::kString
    ) {
        const auto property =
            getProperty(parent, idShort, type);

        const std::wstring wide = toWide(value);

        if (
            !aas::verification::MatchesXmlSerializableString(wide) ||
            !aas::verification::ValueConsistentWithXsdType(
                wide,
                type
            )
        ) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Invalid property value",
                json{
                    {"field", idShort}
                }
            );
        }

        if (*property->value() == wide) {
            return false;
        }

        property->set_value(wide);

        return true;
    }

    template<typename ParentPtr>
    static bool writeBoolean(
        const ParentPtr& parent,
        const std::string& idShort,
        bool value
    ) {
        if (readBoolean(parent, idShort) == value) {
            return false;
        }

        return writeProperty(
            parent,
            idShort,
            value ? "true" : "false",
            DataType::kBoolean
        );
    }

    // Native element construction

    static PropertyPtr createProperty(
        const std::string& idShort,
        const std::string& value,
        DataType type = DataType::kString
    ) {
        const std::wstring wide = toWide(value);

        if (
            !aas::verification::MatchesXmlSerializableString(wide) ||
            !aas::verification::ValueConsistentWithXsdType(
                wide,
                type
            )
        ) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Invalid property value",
                json{
                    {"field", idShort}
                }
            );
        }

        const auto property =
            std::make_shared<aas::types::Property>(type);

        property->set_id_short(toWide(idShort));
        property->set_value(wide);

        return property;
    }

    static CollectionPtr createCollection(
        const std::string& idShort,
        const std::string& semanticName = "",
        ElementList elements = {}
    ) {
        const auto collection =
            std::make_shared<
                aas::types::SubmodelElementCollection
            >();

        collection->set_id_short(toWide(idShort));

        if (!semanticName.empty()) {
            collection->set_semantic_id(
                createExternalReference(
                    semanticId(semanticName)
                )
            );
        }

        setElements(
            CollectionPtr(collection),
            std::move(elements)
        );

        return collection;
    }

    static ReferenceElementPtr createReferenceElement(
        const std::string& idShort,
        const ReferencePtr& reference = nullptr
    ) {
        const auto element =
            std::make_shared<aas::types::ReferenceElement>();

        element->set_id_short(toWide(idShort));

        if (reference) {
            element->set_value(reference);
        }

        return element;
    }

    static void setReferenceValue(
        const ReferenceElementPtr& element,
        const ReferencePtr& reference
    ) {
        if (reference) {
            element->set_value(reference);
        } else {
            element->set_value(
                aas::common::nullopt
            );
        }
    }

    static FilePtr createFile(
        const std::string& idShort,
        const std::string& relativePath,
        const std::string& contentType
    ) {
        if (!isContentType(contentType)) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Invalid file content type",
                json{
                    {"contentType", contentType}
                }
            );
        }

        const auto file =
            std::make_shared<aas::types::File>();

        file->set_id_short(toWide(idShort));

        file->set_value(
            toWide(
                encodeRelativePath(relativePath)
            )
        );

        file->set_content_type(
            toWide(contentType)
        );

        return file;
    }

    static SubmodelPtr createSubmodel(
        const std::string& idShort,
        ElementList elements = {}
    ) {
        const auto submodel =
            std::make_shared<aas::types::Submodel>(
                toWide(generateGlobalId())
            );

        submodel->set_id_short(toWide(idShort));

        submodel->set_kind(
            aas::types::ModellingKind::kInstance
        );

        submodel->set_semantic_id(
            createExternalReference(
                semanticId(idShort)
            )
        );

        setElements(
            SubmodelPtr(submodel),
            std::move(elements)
        );

        return submodel;
    }

    // Project construction

    static EnvironmentPtr createProject(
        const std::string& name,
        const std::string& description,
        const std::string& timestamp
    ) {
        validateName(name);
        validateTimestamp(timestamp);

        const auto environment = createEnvironment();

        const SubmodelPtr projectInformation =
            createSubmodel(
                projectInformationIdShort,
                ElementList{
                    createProperty(
                        profileVersionIdShort,
                        profileVersion
                    ),
                    createProperty(nameIdShort, name),
                    createProperty(descriptionIdShort, description),
                    createProperty(
                        createdAtIdShort,
                        timestamp,
                        DataType::kDateTime
                    ),
                    createProperty(
                        updatedAtIdShort,
                        timestamp,
                        DataType::kDateTime
                    )
                }
            );

        const SubmodelPtr scenes =
            createSubmodel(scenesIdShort);

        const SubmodelPtr provenance =
            createSubmodel(
                provenanceIdShort,
                ElementList{
                    createCollection(
                        relationshipsIdShort
                    )
                }
            );

        const auto assetInformation =
            std::make_shared<aas::types::AssetInformation>(
                aas::types::AssetKind::kInstance
            );

        assetInformation->set_global_asset_id(
            toWide(generateGlobalId())
        );

        const ShellPtr shell =
            std::make_shared<
                aas::types::AssetAdministrationShell
            >(
                toWide(generateGlobalId()),
                assetInformation
            );

        shell->set_id_short(L"Project");

        shell->set_submodels(
            std::vector<ReferencePtr>{
                createSubmodelReference(projectInformation),
                createSubmodelReference(scenes),
                createSubmodelReference(provenance)
            }
        );

        environment->set_asset_administration_shells(
            std::vector<ShellPtr>{
                shell
            }
        );

        environment->set_submodels(
            std::vector<SubmodelPtr>{
                projectInformation,
                scenes,
                provenance
            }
        );

        return environment;
    }

    // Scene construction

    static CollectionPtr createScene(
        const std::string& globalId,
        const std::string& name,
        const std::string& description,
        const std::string& timestamp
    ) {
        validateName(name);
        validateTimestamp(timestamp);

        return createCollection(
            makeIdShort(scenePrefix, globalId),
            sceneSemanticName,
            ElementList{
                createProperty(
                    globalIdIdShort,
                    globalId,
                    DataType::kAnyUri
                ),
                createProperty(nameIdShort, name),
                createProperty(descriptionIdShort, description),
                createProperty(
                    createdAtIdShort,
                    timestamp,
                    DataType::kDateTime
                ),
                createProperty(
                    updatedAtIdShort,
                    timestamp,
                    DataType::kDateTime
                ),
                createCollection(resourcesIdShort)
            }
        );
    }

    // Resource construction

    static CollectionPtr createResource(
        const std::string& globalId,
        const std::string& name,
        const std::string& description,
        const std::string& type,
        const std::string& timestamp
    ) {
        validateName(name);
        validateTimestamp(timestamp);

        if (!isResourceType(type)) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Invalid resource type",
                json{
                    {"type", type}
                }
            );
        }

        return createCollection(
            makeIdShort(resourcePrefix, globalId),
            resourceSemanticName,
            ElementList{
                createProperty(
                    globalIdIdShort,
                    globalId,
                    DataType::kAnyUri
                ),
                createProperty(nameIdShort, name),
                createProperty(descriptionIdShort, description),
                createProperty(typeIdShort, type),
                createProperty(
                    createdAtIdShort,
                    timestamp,
                    DataType::kDateTime
                ),
                createProperty(
                    updatedAtIdShort,
                    timestamp,
                    DataType::kDateTime
                ),
                createReferenceElement(activeVersionIdShort),
                createCollection(versionsIdShort)
            }
        );
    }

    // File entry construction

    static CollectionPtr createFileEntry(
        std::uint64_t number,
        const std::string& relativePath,
        const std::string& contentType,
        const std::optional<std::string>& role,
        std::uint64_t size,
        const std::string& sha256
    ) {
        if (number == 0) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "File entry number must be positive"
            );
        }

        if (!isSha256(sha256)) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Invalid SHA-256 digest"
            );
        }

        ElementList elements{
            createFile(
                contentIdShort,
                relativePath,
                contentType
            ),
            createProperty(
                sizeIdShort,
                std::to_string(size),
                DataType::kUnsignedLong
            ),
            createProperty(
                sha256IdShort,
                sha256
            )
        };

        if (role.has_value()) {
            validateName(*role);

            elements.push_back(
                createProperty(
                    roleIdShort,
                    *role
                )
            );
        }

        return createCollection(
            std::string(filePrefix) + std::to_string(number),
            fileEntrySemanticName,
            std::move(elements)
        );
    }

    // Version construction

    static CollectionPtr createVersion(
        const std::string& globalId,
        std::uint64_t number,
        const std::string& description,
        const std::optional<std::string>& createdBy,
        const std::string& timestamp,
        ElementList files
    ) {
        validateTimestamp(timestamp);

        if (number == 0) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Version number must be positive"
            );
        }

        if (files.empty()) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Version must reference at least one file"
            );
        }

        ElementList elements{
            createProperty(
                globalIdIdShort,
                globalId,
                DataType::kAnyUri
            ),
            createProperty(
                numberIdShort,
                std::to_string(number),
                DataType::kPositiveInteger
            ),
            createProperty(
                descriptionIdShort,
                description
            ),
            createProperty(
                createdAtIdShort,
                timestamp,
                DataType::kDateTime
            ),
            createProperty(
                sealedIdShort,
                "false",
                DataType::kBoolean
            ),
            createCollection(
                filesIdShort,
                "",
                std::move(files)
            )
        };

        if (createdBy.has_value()) {
            validateName(*createdBy);

            elements.push_back(
                createProperty(
                    createdByIdShort,
                    *createdBy
                )
            );
        }

        return createCollection(
            makeIdShort(versionPrefix, globalId),
            versionSemanticName,
            std::move(elements)
        );
    }

    // Relationship construction

    static RelationshipPtr createRelationship(
        const std::string& globalId,
        const ReferencePtr& source,
        const ReferencePtr& target,
        const std::string& type
    ) {
        if (
            !source ||
            !target ||
            source->type() != ReferenceType::kModelReference ||
            target->type() != ReferenceType::kModelReference
        ) {
            throw ProtocolException(
                "INVALID_RELATION",
                "Relationship endpoints must be model references"
            );
        }

        if (referencesEqual(source, target)) {
            throw ProtocolException(
                "INVALID_RELATION",
                "Relationship endpoints must be different"
            );
        }

        if (!isAbsoluteUri(type)) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Relationship type must be an absolute URI",
                json{
                    {"type", type}
                }
            );
        }

        const auto relationship =
            std::make_shared<aas::types::RelationshipElement>();

        relationship->set_id_short(
            toWide(
                makeIdShort(
                    relationshipPrefix,
                    globalId
                )
            )
        );

        relationship->set_first(source);
        relationship->set_second(target);

        relationship->set_semantic_id(
            createExternalReference(type)
        );

        return relationship;
    }

    // Project access

    static ShellPtr getProjectShell(
        const EnvironmentPtr& environment
    ) {
        requireEnvironment(environment);

        if (
            !environment->asset_administration_shells().has_value() ||
            environment->asset_administration_shells()->size() != 1
        ) {
            throw ProtocolException(
                "UNSUPPORTED_PROFILE",
                "Project must contain exactly one Asset Administration Shell"
            );
        }

        const auto shell =
            environment->asset_administration_shells()->front();

        if (!shell || getIdShort(shell) != "Project") {
            throw ProtocolException(
                "UNSUPPORTED_PROFILE",
                "Project Asset Administration Shell not found"
            );
        }

        return shell;
    }

    static SubmodelPtr findSubmodelById(
        const EnvironmentPtr& environment,
        const std::string& identifier
    ) {
        requireEnvironment(environment);

        if (!environment->submodels().has_value()) {
            return nullptr;
        }

        SubmodelPtr result;

        for (const auto& submodel : *environment->submodels()) {
            if (
                !submodel ||
                toUtf8(submodel->id()) != identifier
            ) {
                continue;
            }

            if (result) {
                profileError(
                    "Duplicate submodel identifier",
                    identifier
                );
            }

            result = submodel;
        }

        return result;
    }

    static SubmodelPtr getProfileSubmodel(
        const EnvironmentPtr& environment,
        const std::string& idShort
    ) {
        requireEnvironment(environment);

        SubmodelPtr result;

        if (environment->submodels().has_value()) {
            for (const auto& submodel : *environment->submodels()) {
                const bool matchingIdShort =
                    getIdShort(submodel) == idShort;

                const bool matchingSemanticId =
                    hasSemanticId(submodel, idShort);

                if (!matchingIdShort && !matchingSemanticId) {
                    continue;
                }

                if (
                    result ||
                    !matchingIdShort ||
                    !matchingSemanticId
                ) {
                    profileError(
                        "Invalid or duplicate profile submodel",
                        idShort
                    );
                }

                result = submodel;
            }
        }

        if (!result) {
            throw ProtocolException(
                "UNSUPPORTED_PROFILE",
                "Required profile submodel not found",
                json{
                    {"path", idShort}
                }
            );
        }

        if (
            result->kind().has_value() &&
            *result->kind() != aas::types::ModellingKind::kInstance
        ) {
            profileError(
                "Profile submodel must be an instance",
                idShort
            );
        }

        const auto shell = getProjectShell(environment);

        std::size_t referenceCount = 0;

        if (shell->submodels().has_value()) {
            const auto expected =
                createSubmodelReference(result);

            for (const auto& reference : *shell->submodels()) {
                if (referencesEqual(reference, expected)) {
                    ++referenceCount;
                }
            }
        }

        if (referenceCount != 1) {
            throw ProtocolException(
                "INVALID_REFERENCE",
                "Project must reference each profile submodel exactly once",
                json{
                    {"path", idShort}
                }
            );
        }

        return result;
    }

    // Managed object identification

    static bool isSceneElement(
        const ElementPtr& element
    ) {
        return matchesManagedElement(
            element,
            scenePrefix,
            sceneSemanticName
        );
    }

    static bool isResourceElement(
        const ElementPtr& element
    ) {
        return matchesManagedElement(
            element,
            resourcePrefix,
            resourceSemanticName
        );
    }

    static bool isVersionElement(
        const ElementPtr& element
    ) {
        return matchesManagedElement(
            element,
            versionPrefix,
            versionSemanticName
        );
    }

    static bool isFileEntryElement(
        const ElementPtr& element
    ) {
        return matchesManagedElement(
            element,
            filePrefix,
            fileEntrySemanticName
        );
    }

    static bool isRelationshipElement(
        const ElementPtr& element
    ) {
        return startsWith(
            getIdShort(element),
            relationshipPrefix
        );
    }

    static CollectionPtr requireManagedCollection(
        const ElementPtr& element,
        const std::string& prefix,
        const std::string& semanticName
    ) {
        const auto collection =
            std::dynamic_pointer_cast<
                aas::types::ISubmodelElementCollection
            >(element);

        if (
            !collection ||
            !startsWith(getIdShort(collection), prefix) ||
            !hasSemanticId(collection, semanticName)
        ) {
            profileError(
                "Invalid managed collection",
                getIdShort(element)
            );
        }

        return collection;
    }

    static std::string readGlobalId(
        const CollectionPtr& collection,
        const std::string& prefix
    ) {
        const std::string globalId =
            readProperty(
                collection,
                globalIdIdShort,
                DataType::kAnyUri
            );

        const std::string expected =
            globalIdFromIdShort(
                prefix,
                getIdShort(collection)
            );

        if (globalId != expected) {
            profileError(
                "GlobalId does not match the identifier encoded in idShort",
                getIdShort(collection)
            );
        }

        return globalId;
    }

    // Version reference resolution

    static ReferencePtr readActiveVersionReference(
        const CollectionPtr& resource
    ) {
        const auto element =
            getReferenceElement(
                resource,
                activeVersionIdShort
            );

        return element->value().has_value()
            ? *element->value()
            : nullptr;
    }

    static CollectionPtr resolveVersionReference(
        const EnvironmentPtr& environment,
        const ReferencePtr& reference
    ) {
        if (
            !reference ||
            reference->type() != ReferenceType::kModelReference ||
            reference->keys().size() != 6
        ) {
            invalidReference("Expected a complete version model reference");
        }

        const auto& keys = reference->keys();

        for (const auto& key : keys) {
            if (!key) {
                invalidReference("Reference contains a null key");
            }
        }

        if (keys.front()->type() != KeyType::kSubmodel) {
            invalidReference("Version reference must start with a submodel");
        }

        for (std::size_t i = 1; i < keys.size(); ++i) {
            if (
                keys[i]->type() !=
                KeyType::kSubmodelElementCollection
            ) {
                invalidReference(
                    "Version reference contains an invalid key type"
                );
            }
        }

        const auto scenes =
            getProfileSubmodel(
                environment,
                scenesIdShort
            );

        if (
            scenes->id() != keys[0]->value() ||
            toUtf8(keys[2]->value()) != resourcesIdShort ||
            toUtf8(keys[4]->value()) != versionsIdShort
        ) {
            invalidReference("Invalid version reference path");
        }

        const auto sceneElement =
            findElement(
                scenes,
                toUtf8(keys[1]->value())
            );

        if (!sceneElement || !isSceneElement(sceneElement)) {
            invalidReference("Referenced scene not found");
        }

        const auto scene =
            requireManagedCollection(
                sceneElement,
                scenePrefix,
                sceneSemanticName
            );

        const auto resources =
            getCollection(scene, resourcesIdShort);

        const auto resourceElement =
            findElement(
                resources,
                toUtf8(keys[3]->value())
            );

        if (!resourceElement || !isResourceElement(resourceElement)) {
            invalidReference("Referenced resource not found");
        }

        const auto resource =
            requireManagedCollection(
                resourceElement,
                resourcePrefix,
                resourceSemanticName
            );

        const auto versions =
            getCollection(resource, versionsIdShort);

        const auto versionElement =
            findElement(
                versions,
                toUtf8(keys[5]->value())
            );

        if (!versionElement || !isVersionElement(versionElement)) {
            invalidReference("Referenced version not found");
        }

        return requireManagedCollection(
            versionElement,
            versionPrefix,
            versionSemanticName
        );
    }

    // File metadata access

    static json readFileEntry(
        const CollectionPtr& entry
    ) {
        const auto file =
            getFile(entry, contentIdShort);

        const std::string relativePath =
            decodeRelativePath(
                toUtf8(*file->value())
            );

        const std::string contentType =
            toUtf8(*file->content_type());

        const std::string sha256 =
            readProperty(
                entry,
                sha256IdShort
            );

        const auto role =
            readOptionalString(
                entry,
                roleIdShort
            );

        if (!isContentType(contentType)) {
            profileError(
                "Invalid file content type",
                getIdShort(entry)
            );
        }

        if (!isSha256(sha256)) {
            profileError(
                "Invalid SHA-256 digest",
                getIdShort(entry)
            );
        }

        if (role.has_value() && role->empty()) {
            profileError(
                "File role must not be empty",
                getIdShort(entry)
            );
        }

        return json{
            {"path", relativePath},
            {"contentType", contentType},
            {
                "role",
                role.has_value()
                    ? json(*role)
                    : json(nullptr)
            },
            {
                "size",
                readUnsignedInteger(
                    entry,
                    sizeIdShort,
                    DataType::kUnsignedLong
                )
            },
            {"sha256", sha256}
        };
    }

    static std::vector<CollectionPtr> getFileEntries(
        const CollectionPtr& files
    ) {
        std::map<std::uint64_t, CollectionPtr> ordered;

        for (const auto& element : getElements(files)) {
            if (!isFileEntryElement(element)) {
                continue;
            }

            const auto entry =
                requireManagedCollection(
                    element,
                    filePrefix,
                    fileEntrySemanticName
                );

            const std::string idShort =
                getIdShort(entry);

            const std::string suffix =
                idShort.substr(
                    std::string(filePrefix).size()
                );

            std::uint64_t number = 0;

            const auto conversion = std::from_chars(
                suffix.data(),
                suffix.data() + suffix.size(),
                number
            );

            if (
                suffix.empty() ||
                conversion.ec != std::errc{} ||
                conversion.ptr != suffix.data() + suffix.size() ||
                number == 0 ||
                suffix != std::to_string(number)
            ) {
                profileError(
                    "Invalid file entry number",
                    idShort
                );
            }

            if (!ordered.emplace(number, entry).second) {
                profileError(
                    "Duplicate file entry number",
                    idShort
                );
            }
        }

        if (ordered.empty()) {
            profileError(
                "Version must reference at least one file",
                getIdShort(files)
            );
        }

        std::vector<CollectionPtr> result;

        std::uint64_t expected = 1;

        for (const auto& item : ordered) {
            if (item.first != expected) {
                profileError(
                    "File entry numbering must be consecutive",
                    getIdShort(files)
                );
            }

            result.push_back(item.second);

            ++expected;
        }

        return result;
    }

    static json readVersionFiles(
        const CollectionPtr& version
    ) {
        const auto files =
            getCollection(
                version,
                filesIdShort
            );

        json result = json::array();

        for (const auto& entry : getFileEntries(files)) {
            result.push_back(
                readFileEntry(entry)
            );
        }

        return result;
    }

    // Metamodel validation

    static json validateMetamodel(
        const EnvironmentPtr& environment
    ) {
        requireEnvironment(environment);

        json issues = json::array();

        // The verification object retains a reference to the shared pointer.
        // Keep the converted pointer alive for the entire iteration.

        const ClassPtr root = environment;

        const aas::verification::RecursiveVerification verification(
            root
        );

        for (const auto& error : verification) {
            issues.push_back(
                makeIssue(
                    "AAS_VALIDATION_ERROR",
                    toUtf8(error.cause),
                    toUtf8(error.path.ToWstring())
                )
            );
        }

        return issues;
    }

    // Profile inspection and validation

    static ProjectDefinition inspect(
        const EnvironmentPtr& environment
    ) {
        requireEnvironment(environment);

        ProjectDefinition project;

        project.shell =
            getProjectShell(environment);

        project.projectInformation =
            getProfileSubmodel(
                environment,
                projectInformationIdShort
            );

        project.scenes =
            getProfileSubmodel(
                environment,
                scenesIdShort
            );

        project.provenance =
            getProfileSubmodel(
                environment,
                provenanceIdShort
            );

        project.relationships =
            getCollection(
                project.provenance,
                relationshipsIdShort
            );

        validateProjectInformation(project);

        std::unordered_set<std::string> identifiers;

        std::unordered_set<const aas::types::IClass*> managedSemantics;

        registerNativeIdentifiers(
            environment,
            identifiers
        );

        registerIdentifier(
            identifiers,
            toUtf8(
                *project.shell->asset_information()->global_asset_id()
            )
        );

        managedSemantics.insert(
            static_cast<const aas::types::IClass*>(
                project.projectInformation.get()
            )
        );

        managedSemantics.insert(
            static_cast<const aas::types::IClass*>(
                project.scenes.get()
            )
        );

        managedSemantics.insert(
            static_cast<const aas::types::IClass*>(
                project.provenance.get()
            )
        );

        validateShellReferences(environment, project.shell);

        std::unordered_map<
            std::string,
            std::pair<std::uint64_t, std::string>
        > fileContents;

        for (const auto& element : getElements(project.scenes)) {
            if (!isSceneElement(element)) {
                continue;
            }

            const auto scene =
                requireManagedCollection(
                    element,
                    scenePrefix,
                    sceneSemanticName
                );

            const std::string sceneGlobalId =
                readGlobalId(
                    scene,
                    scenePrefix
                );

            registerIdentifier(
                identifiers,
                sceneGlobalId
            );

            managedSemantics.insert(scene.get());

            validateDescriptiveProperties(scene);

            const auto resources =
                getCollection(
                    scene,
                    resourcesIdShort
                );

            project.sceneDefinitions.push_back(
                SceneDefinition{
                    sceneGlobalId,
                    scene,
                    resources
                }
            );

            for (
                const auto& resourceElement :
                getElements(resources)
            ) {
                if (!isResourceElement(resourceElement)) {
                    continue;
                }

                const auto resource =
                    requireManagedCollection(
                        resourceElement,
                        resourcePrefix,
                        resourceSemanticName
                    );

                const std::string resourceGlobalId =
                    readGlobalId(
                        resource,
                        resourcePrefix
                    );

                registerIdentifier(
                    identifiers,
                    resourceGlobalId
                );

                managedSemantics.insert(resource.get());

                validateDescriptiveProperties(resource);

                const std::string type =
                    readProperty(
                        resource,
                        typeIdShort
                    );

                if (!isResourceType(type)) {
                    profileError(
                        "Invalid resource type",
                        getIdShort(resource)
                    );
                }

                const auto versions =
                    getCollection(
                        resource,
                        versionsIdShort
                    );

                const auto activeVersion =
                    getReferenceElement(
                        resource,
                        activeVersionIdShort
                    );

                project.resourceDefinitions.push_back(
                    ResourceDefinition{
                        resourceGlobalId,
                        sceneGlobalId,
                        resource,
                        versions,
                        activeVersion
                    }
                );

                std::set<std::uint64_t> versionNumbers;

                for (
                    const auto& versionElement :
                    getElements(versions)
                ) {
                    if (!isVersionElement(versionElement)) {
                        continue;
                    }

                    const auto version =
                        requireManagedCollection(
                            versionElement,
                            versionPrefix,
                            versionSemanticName
                        );

                    const std::string versionGlobalId =
                        readGlobalId(
                            version,
                            versionPrefix
                        );

                    registerIdentifier(
                        identifiers,
                        versionGlobalId
                    );

                    managedSemantics.insert(version.get());

                    const std::uint64_t number =
                        readUnsignedInteger(
                            version,
                            numberIdShort,
                            DataType::kPositiveInteger
                        );

                    if (!versionNumbers.insert(number).second) {
                        profileError(
                            "Duplicate resource version number",
                            getIdShort(resource)
                        );
                    }

                    validateVersionProperties(version);

                    const bool sealed =
                        readBoolean(
                            version,
                            sealedIdShort
                        );

                    const auto files =
                        getCollection(
                            version,
                            filesIdShort
                        );

                    std::unordered_set<std::string> paths;

                    for (
                        const auto& entry :
                        getFileEntries(files)
                    ) {
                        managedSemantics.insert(entry.get());

                        const json metadata =
                            readFileEntry(entry);

                        const std::string relativePath =
                            metadata.at("path").get<std::string>();

                        if (!paths.insert(relativePath).second) {
                            profileError(
                                "Duplicate file path in version",
                                getIdShort(version)
                            );
                        }

                        const auto identity =
                            std::make_pair(
                                metadata.at("size").get<std::uint64_t>(),
                                metadata.at("sha256").get<std::string>()
                            );

                        const auto inserted =
                            fileContents.emplace(
                                relativePath,
                                identity
                            );

                        if (
                            !inserted.second &&
                            inserted.first->second != identity
                        ) {
                            throw ProtocolException(
                                "FILE_VERSION_CONFLICT",
                                "File path refers to incompatible version contents",
                                json{
                                    {"path", relativePath}
                                }
                            );
                        }
                    }

                    project.versionDefinitions.push_back(
                        VersionDefinition{
                            versionGlobalId,
                            sceneGlobalId,
                            resourceGlobalId,
                            number,
                            sealed,
                            version,
                            files,
                            createVersionReference(
                                project.scenes,
                                scene,
                                resource,
                                version
                            )
                        }
                    );
                }

                validateVersionNumbers(
                    versionNumbers,
                    resource
                );

                validateActiveVersion(
                    environment,
                    resource,
                    versions
                );
            }
        }

        inspectRelationships(
            environment,
            project,
            identifiers
        );

        validateReservedSemantics(
            environment,
            managedSemantics
        );

        validateProvenanceGraph(project);

        sortDefinitions(project);

        return project;
    }

    static json validateProfile(
        const EnvironmentPtr& environment
    ) {
        json issues = json::array();

        try {
            static_cast<void>(
                inspect(environment)
            );
        } catch (const ProtocolException& error) {
            const json& details = error.details();

            issues.push_back(
                json{
                    {"code", error.code()},
                    {"message", error.what()},
                    {
                        "path",
                        details.contains("path") &&
                        details.at("path").is_string() &&
                        !details.at("path").get<std::string>().empty()
                            ? details.at("path")
                            : json(nullptr)
                    }
                }
            );
        }

        return issues;
    }

    static json validate(
        const EnvironmentPtr& environment
    ) {
        json issues = validateMetamodel(environment);

        // Profile inspection assumes a structurally valid native model.

        if (issues.empty()) {
            const json profileIssues =
                validateProfile(environment);

            for (const auto& issue : profileIssues) {
                issues.push_back(issue);
            }
        }

        return json{
            {"valid", issues.empty()},
            {"issues", std::move(issues)}
        };
    }

    static ProjectDefinition validateOrThrow(
        const EnvironmentPtr& environment
    ) {
        const json nativeIssues =
            validateMetamodel(environment);

        if (!nativeIssues.empty()) {
            throw ProtocolException(
                "AAS_VALIDATION_ERROR",
                "AAS metamodel validation failed",
                json{
                    {"issues", nativeIssues}
                }
            );
        }

        return inspect(environment);
    }

private:
    // Internal error helpers

    [[noreturn]] static void profileError(
        const std::string& message,
        const std::string& path = ""
    ) {
        throw ProtocolException(
            "PROFILE_VALIDATION_ERROR",
            message,
            json{
                {
                    "path",
                    path.empty()
                        ? json(nullptr)
                        : json(path)
                }
            }
        );
    }

    [[noreturn]] static void invalidReference(
        const std::string& message
    ) {
        throw ProtocolException(
            "INVALID_REFERENCE",
            message
        );
    }

    [[noreturn]] static void invalidEncodedPath(
        const std::string& value
    ) {
        throw ProtocolException(
            "INVALID_FILE_PATH",
            "Invalid encoded resource path",
            json{
                {"path", value}
            }
        );
    }

    static void requireEnvironment(
        const EnvironmentPtr& environment
    ) {
        if (!environment) {
            throw ProtocolException(
                "NO_MODEL_LOADED",
                "No AAS environment is loaded"
            );
        }
    }

    static json makeIssue(
        const std::string& code,
        const std::string& message,
        const std::string& path
    ) {
        return json{
            {"code", code},
            {"message", message},
            {
                "path",
                path.empty()
                    ? json(nullptr)
                    : json(path)
            }
        };
    }

    // URI encoding helpers

    static bool isUriUnreserved(
        unsigned char character
    ) {
        return
            (character >= 'A' && character <= 'Z') ||
            (character >= 'a' && character <= 'z') ||
            (character >= '0' && character <= '9') ||
            character == '-' ||
            character == '.' ||
            character == '_' ||
            character == '~';
    }

    static bool isUriPathCharacter(
        unsigned char character
    ) {
        switch (character) {
            case '!':
            case '$':
            case '&':
            case '\'':
            case '(':
            case ')':
            case '+':
            case ',':
            case ';':
            case '=':
            case '@':
                return true;

            default:
                return false;
        }
    }

    static int hexValue(char character) {
        if (character >= '0' && character <= '9') {
            return character - '0';
        }

        if (character >= 'a' && character <= 'f') {
            return character - 'a' + 10;
        }

        if (character >= 'A' && character <= 'F') {
            return character - 'A' + 10;
        }

        return -1;
    }

    // Serialization preservation

    static void verifyPreservedFields(
        const json& original,
        const json& serialized,
        const std::string& path
    ) {
        if (original.is_object()) {
            if (!serialized.is_object()) {
                throw ProtocolException(
                    "AAS_PARSE_ERROR",
                    "AAS object cannot be preserved",
                    json{
                        {"path", path}
                    }
                );
            }

            for (
                auto iterator = original.begin();
                iterator != original.end();
                ++iterator
            ) {
                const std::string childPath =
                    path + "/" + iterator.key();

                if (!serialized.contains(iterator.key())) {
                    throw ProtocolException(
                        "UNSUPPORTED_METAMODEL",
                        "AAS field cannot be preserved",
                        json{
                            {"path", childPath}
                        }
                    );
                }

                verifyPreservedFields(
                    iterator.value(),
                    serialized.at(iterator.key()),
                    childPath
                );
            }

            return;
        }

        if (original.is_array()) {
            if (
                !serialized.is_array() ||
                original.size() != serialized.size()
            ) {
                throw ProtocolException(
                    "AAS_PARSE_ERROR",
                    "AAS array cannot be preserved",
                    json{
                        {"path", path}
                    }
                );
            }

            for (std::size_t i = 0; i < original.size(); ++i) {
                verifyPreservedFields(
                    original[i],
                    serialized[i],
                    path + "/" + std::to_string(i)
                );
            }

            return;
        }

        if (original != serialized) {
            throw ProtocolException(
                "AAS_PARSE_ERROR",
                "AAS value cannot be preserved",
                json{
                    {"path", path}
                }
            );
        }
    }

    // Common input validation

    static void validateName(
        const std::string& value
    ) {
        if (
            value.empty() ||
            !isSerializableString(value)
        ) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Expected a non-empty serializable string"
            );
        }
    }

    static void validateTimestamp(
        const std::string& value
    ) {
        if (!isDateTime(value)) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Invalid UTC timestamp",
                json{
                    {"value", value}
                }
            );
        }
    }

    static bool matchesManagedElement(
        const ElementPtr& element,
        const std::string& prefix,
        const std::string& semanticName
    ) {
        return element && (
            startsWith(getIdShort(element), prefix) ||
            hasSemanticId(element, semanticName)
        );
    }

    // Identifier validation

    static void registerIdentifier(
        std::unordered_set<std::string>& identifiers,
        const std::string& identifier
    ) {
        if (identifier.empty()) {
            profileError(
                "Persistent identifier must not be empty"
            );
        }

        if (!identifiers.insert(identifier).second) {
            profileError(
                "Duplicate persistent identifier",
                identifier
            );
        }
    }

    static void registerNativeIdentifiers(
        const EnvironmentPtr& environment,
        std::unordered_set<std::string>& identifiers
    ) {
        const ClassPtr root = environment;

        for (const auto& element : aas::iteration::Descent(root)) {
            const auto identifiable =
                std::dynamic_pointer_cast<
                    aas::types::IIdentifiable
                >(element);

            if (!identifiable) {
                continue;
            }

            registerIdentifier(
                identifiers,
                toUtf8(identifiable->id())
            );
        }
    }

    // Project validation

    static void validateProjectInformation(
        const ProjectDefinition& project
    ) {
        if (!isGlobalId(toUtf8(project.shell->id()))) {
            profileError(
                "Invalid project AAS identifier",
                "Project"
            );
        }

        const auto& asset =
            project.shell->asset_information();

        if (
            !asset ||
            asset->asset_kind() != aas::types::AssetKind::kInstance ||
            !asset->global_asset_id().has_value() ||
            !isGlobalId(toUtf8(*asset->global_asset_id()))
        ) {
            profileError(
                "Invalid project asset information",
                "Project.AssetInformation"
            );
        }

        if (
            project.shell->id() ==
            *asset->global_asset_id()
        ) {
            profileError(
                "Project AAS and asset identifiers must be different",
                "Project.AssetInformation"
            );
        }

        const std::string version =
            readProperty(
                project.projectInformation,
                profileVersionIdShort
            );

        if (version != profileVersion) {
            throw ProtocolException(
                "UNSUPPORTED_PROFILE",
                "Unsupported AAS CLI profile version",
                json{
                    {"expectedVersion", profileVersion},
                    {"actualVersion", version},
                    {
                        "path",
                        "ProjectInformation.ProfileVersion"
                    }
                }
            );
        }

        validateDescriptiveProperties(
            project.projectInformation
        );
    }

    static void validateShellReferences(
        const EnvironmentPtr& environment,
        const ShellPtr& shell
    ) {
        if (!shell->submodels().has_value()) {
            invalidReference(
                "Project does not reference any submodels"
            );
        }

        std::unordered_set<std::string> identifiers;

        for (const auto& reference : *shell->submodels()) {
            if (
                !reference ||
                reference->type() != ReferenceType::kModelReference ||
                reference->keys().size() != 1 ||
                !reference->keys().front() ||
                reference->keys().front()->type() != KeyType::kSubmodel
            ) {
                invalidReference(
                    "Invalid project submodel reference"
                );
            }

            const std::string identifier =
                toUtf8(
                    reference->keys().front()->value()
                );

            if (!findSubmodelById(environment, identifier)) {
                invalidReference(
                    "Referenced project submodel not found"
                );
            }

            if (!identifiers.insert(identifier).second) {
                invalidReference(
                    "Duplicate project submodel reference"
                );
            }
        }
    }

    // Descriptive metadata validation

    template<typename ParentPtr>
    static void validateDescriptiveProperties(
        const ParentPtr& parent
    ) {
        const std::string name =
            readProperty(parent, nameIdShort);

        if (name.empty()) {
            profileError(
                "Name must not be empty",
                getIdShort(parent) + ".Name"
            );
        }

        static_cast<void>(
            readProperty(parent, descriptionIdShort)
        );

        const std::string createdAt =
            readProperty(
                parent,
                createdAtIdShort,
                DataType::kDateTime
            );

        const std::string updatedAt =
            readProperty(
                parent,
                updatedAtIdShort,
                DataType::kDateTime
            );

        if (
            !isDateTime(createdAt) ||
            !isDateTime(updatedAt)
        ) {
            profileError(
                "Invalid creation or modification timestamp",
                getIdShort(parent)
            );
        }

        if (updatedAt < createdAt) {
            profileError(
                "Modification timestamp precedes creation timestamp",
                getIdShort(parent)
            );
        }
    }

    static void validateVersionProperties(
        const CollectionPtr& version
    ) {
        static_cast<void>(
            readProperty(
                version,
                descriptionIdShort
            )
        );

        const std::string createdAt =
            readProperty(
                version,
                createdAtIdShort,
                DataType::kDateTime
            );

        if (!isDateTime(createdAt)) {
            profileError(
                "Invalid version creation timestamp",
                getIdShort(version)
            );
        }

        const auto createdBy =
            readOptionalString(
                version,
                createdByIdShort
            );

        if (createdBy.has_value() && createdBy->empty()) {
            profileError(
                "Version author must not be empty",
                getIdShort(version)
            );
        }
    }

    static void validateVersionNumbers(
        const std::set<std::uint64_t>& numbers,
        const CollectionPtr& resource
    ) {
        std::uint64_t expected = 1;

        for (const auto number : numbers) {
            if (number != expected) {
                profileError(
                    "Resource version numbering must be consecutive",
                    getIdShort(resource)
                );
            }

            ++expected;
        }
    }

    static void validateActiveVersion(
        const EnvironmentPtr& environment,
        const CollectionPtr& resource,
        const CollectionPtr& versions
    ) {
        const auto reference =
            readActiveVersionReference(resource);

        if (!reference) {
            return;
        }

        const auto activeVersion =
            resolveVersionReference(
                environment,
                reference
            );

        const auto& elements =
            getElements(versions);

        const ElementPtr activeElement =
            activeVersion;

        if (
            std::find(
                elements.begin(),
                elements.end(),
                activeElement
            ) == elements.end()
        ) {
            invalidReference(
                "Active version belongs to another resource"
            );
        }

        if (!readBoolean(activeVersion, sealedIdShort)) {
            profileError(
                "Active version must be sealed",
                getIdShort(resource) + ".ActiveVersion"
            );
        }
    }

    // Relationship inspection

    static void inspectRelationships(
        const EnvironmentPtr& environment,
        ProjectDefinition& project,
        std::unordered_set<std::string>& identifiers
    ) {
        std::set<
            std::tuple<
                std::string,
                std::string,
                std::string
            >
        > uniqueRelationships;

        std::unordered_map<
            std::string,
            const VersionDefinition*
        > versions;

        for (const auto& version : project.versionDefinitions) {
            versions.emplace(
                version.globalId,
                &version
            );
        }

        for (
            const auto& element :
            getElements(project.relationships)
        ) {
            if (!isRelationshipElement(element)) {
                continue;
            }

            const auto relationship =
                std::dynamic_pointer_cast<
                    aas::types::IRelationshipElement
                >(element);

            if (
                !relationship ||
                relationship->model_type() !=
                    aas::types::ModelType::kRelationshipElement
            ) {
                profileError(
                    "Expected a native RelationshipElement",
                    getIdShort(element)
                );
            }

            const std::string globalId =
                globalIdFromIdShort(
                    relationshipPrefix,
                    getIdShort(relationship)
                );

            registerIdentifier(
                identifiers,
                globalId
            );

            if (
                !relationship->first().has_value() ||
                !relationship->second().has_value()
            ) {
                invalidReference(
                    "Relationship must define both endpoints"
                );
            }

            const auto source =
                resolveVersionReference(
                    environment,
                    *relationship->first()
                );

            const auto target =
                resolveVersionReference(
                    environment,
                    *relationship->second()
                );

            const std::string sourceGlobalId =
                readGlobalId(
                    source,
                    versionPrefix
                );

            const std::string targetGlobalId =
                readGlobalId(
                    target,
                    versionPrefix
                );

            if (
                versions.count(sourceGlobalId) == 0 ||
                versions.count(targetGlobalId) == 0
            ) {
                invalidReference(
                    "Relationship references an unmanaged version"
                );
            }

            if (sourceGlobalId == targetGlobalId) {
                throw ProtocolException(
                    "INVALID_RELATION",
                    "Relationship cannot reference its own source",
                    json{
                        {"path", getIdShort(relationship)}
                    }
                );
            }

            if (!versions.at(targetGlobalId)->sealed) {
                throw ProtocolException(
                    "DEPENDENCY_NOT_SEALED",
                    "Relationship target version is not sealed",
                    json{
                        {"path", getIdShort(relationship)}
                    }
                );
            }

            const std::string type =
                getSemanticId(relationship);

            if (!isAbsoluteUri(type)) {
                profileError(
                    "Relationship semantic identifier must be an absolute URI",
                    getIdShort(relationship)
                );
            }

            const auto key =
                std::make_tuple(
                    sourceGlobalId,
                    targetGlobalId,
                    type
                );

            if (!uniqueRelationships.insert(key).second) {
                throw ProtocolException(
                    "DUPLICATE_RELATION",
                    "Duplicate provenance relationship",
                    json{
                        {"path", getIdShort(relationship)}
                    }
                );
            }

            project.relationshipDefinitions.push_back(
                RelationshipDefinition{
                    globalId,
                    sourceGlobalId,
                    targetGlobalId,
                    type,
                    relationship
                }
            );
        }
    }

    // Reserved semantic identifiers

    static void validateReservedSemantics(
        const EnvironmentPtr& environment,
        const std::unordered_set<
            const aas::types::IClass*
        >& managedSemantics
    ) {
        const ClassPtr root = environment;

        const std::string reservedNamespace =
            "urn:aas-cli:profile:";

        for (const auto& element : aas::iteration::Descent(root)) {
            const auto semanticElement =
                std::dynamic_pointer_cast<
                    aas::types::IHasSemantics
                >(element);

            if (!semanticElement) {
                continue;
            }

            const std::string identifier =
                getSemanticId(semanticElement);

            if (
                !startsWith(
                    identifier,
                    reservedNamespace
                )
            ) {
                continue;
            }

            if (
                managedSemantics.count(
                    element.get()
                ) == 0
            ) {
                const auto referable =
                    std::dynamic_pointer_cast<
                        aas::types::IReferable
                    >(element);

                profileError(
                    "Reserved semantic identifier used by an unexpected element",
                    referable
                        ? getIdShort(referable)
                        : identifier
                );
            }
        }
    }

    // Provenance graph validation

    static void validateProvenanceGraph(
        const ProjectDefinition& project
    ) {
        std::unordered_map<
            std::string,
            std::vector<std::string>
        > adjacency;

        std::unordered_map<
            std::string,
            std::size_t
        > incoming;

        for (const auto& version : project.versionDefinitions) {
            incoming.emplace(
                version.globalId,
                0
            );
        }

        for (
            const auto& relationship :
            project.relationshipDefinitions
        ) {
            // Historical revision edges remain part of the provenance graph.
            // They are excluded only from operational obsolescence analysis.

            adjacency[
                relationship.sourceGlobalId
            ].push_back(
                relationship.targetGlobalId
            );

            ++incoming.at(
                relationship.targetGlobalId
            );
        }

        std::queue<std::string> queue;

        for (const auto& item : incoming) {
            if (item.second == 0) {
                queue.push(item.first);
            }
        }

        std::size_t visited = 0;

        while (!queue.empty()) {
            const std::string current =
                queue.front();

            queue.pop();

            ++visited;

            const auto iterator =
                adjacency.find(current);

            if (iterator == adjacency.end()) {
                continue;
            }

            for (const auto& target : iterator->second) {
                auto& count = incoming.at(target);

                --count;

                if (count == 0) {
                    queue.push(target);
                }
            }
        }

        if (visited != incoming.size()) {
            throw ProtocolException(
                "PROVENANCE_CYCLE",
                "Provenance graph contains a cycle"
            );
        }
    }

    // Deterministic ordering

    static void sortDefinitions(
        ProjectDefinition& project
    ) {
        std::sort(
            project.sceneDefinitions.begin(),
            project.sceneDefinitions.end(),
            [](const SceneDefinition& first,
               const SceneDefinition& second) {
                return first.globalId < second.globalId;
            }
        );

        std::sort(
            project.resourceDefinitions.begin(),
            project.resourceDefinitions.end(),
            [](const ResourceDefinition& first,
               const ResourceDefinition& second) {
                return first.globalId < second.globalId;
            }
        );

        std::sort(
            project.versionDefinitions.begin(),
            project.versionDefinitions.end(),
            [](const VersionDefinition& first,
               const VersionDefinition& second) {
                if (
                    first.resourceGlobalId !=
                    second.resourceGlobalId
                ) {
                    return first.resourceGlobalId <
                        second.resourceGlobalId;
                }

                return first.number < second.number;
            }
        );

        std::sort(
            project.relationshipDefinitions.begin(),
            project.relationshipDefinitions.end(),
            [](const RelationshipDefinition& first,
               const RelationshipDefinition& second) {
                return first.globalId < second.globalId;
            }
        );
    }
};

} // namespace aas_editor