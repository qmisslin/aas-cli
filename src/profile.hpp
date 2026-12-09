#pragma once

#include "protocol.hpp"

#include <aas_core/aas_3_1/common.hpp>
#include <aas_core/aas_3_1/jsonization.hpp>
#include <aas_core/aas_3_1/types.hpp>

#include <memory>
#include <string>

namespace aas_editor {

namespace aas = aas_core::aas_3_1;

class AasProfile {
public:
    using Environment = aas::types::IEnvironment;
    using EnvironmentPtr = std::shared_ptr<Environment>;

    inline static constexpr const char* metamodelVersion = "3.1";
    inline static constexpr const char* profileVersion = "1.0.0";
    inline static constexpr const char* semanticNamespace = "urn:aas-cli:profile:1:";

    inline static constexpr const char* projectInformationIdShort = "ProjectInformation";
    inline static constexpr const char* scenesIdShort = "Scenes";
    inline static constexpr const char* provenanceIdShort = "Provenance";

    inline static constexpr const char* revisionRelationshipType =
        "http://www.w3.org/ns/prov#wasRevisionOf";

    static EnvironmentPtr createEnvironment() {
        return std::make_shared<aas::types::Environment>();
    }

    static EnvironmentPtr deserialize(const json& document) {
        const auto result = aas::jsonization::EnvironmentFrom(document);

        if (!result.has_value()) {
            throw ProtocolException(
                "AAS_PARSE_ERROR",
                aas::common::WstringToUtf8(result.error().cause),
                json{
                    {
                        "path",
                        aas::common::WstringToUtf8(
                            result.error().path.ToWstring()
                        )
                    }
                }
            );
        }

        return *result;
    }

    static json serialize(const EnvironmentPtr& environment) {
        if (!environment) {
            throw ProtocolException(
                "NO_MODEL_LOADED",
                "No AAS environment is loaded"
            );
        }

        return aas::jsonization::Serialize(*environment);
    }

    static std::string semanticId(const std::string& name) {
        return std::string(semanticNamespace) + name;
    }

    static bool isOperationalRelationship(const std::string& type) {
        return type != revisionRelationshipType;
    }
};

} // namespace aas_editor