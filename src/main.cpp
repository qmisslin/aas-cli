#include "project.hpp"
#include "protocol.hpp"

#include <algorithm>
#include <exception>
#include <functional>
#include <iostream>
#include <map>
#include <optional>
#include <string>
#include <utility>
#include <vector>

using namespace aas_editor;

namespace {

enum class ParameterType {
    String,
    NonEmptyString,
    NullableNonEmptyString,
    Boolean,
    FileArray
};

struct ParameterSpec {
    std::string name;
    ParameterType type;
    bool required;
};

using ParameterList = std::vector<ParameterSpec>;

using CommandHandler = std::function<
    json(AasProject&, const json&)
>;

struct CommandSpec {
    std::string description;
    ParameterList parameters;
    bool requiresProject;
    bool requiresOptionalParameter;
    CommandHandler handler;
};

using CommandRegistry = std::map<
    std::string,
    CommandSpec
>;

// Parameter declarations

ParameterSpec required(
    const std::string& name,
    ParameterType type = ParameterType::NonEmptyString
) {
    return ParameterSpec{
        name,
        type,
        true
    };
}

ParameterSpec optional(
    const std::string& name,
    ParameterType type = ParameterType::NonEmptyString
) {
    return ParameterSpec{
        name,
        type,
        false
    };
}

// Parameter error reporting

std::string parameterTypeName(
    ParameterType type
) {
    switch (type) {
        case ParameterType::String:
            return "string";

        case ParameterType::NonEmptyString:
            return "non-empty string";

        case ParameterType::NullableNonEmptyString:
            return "non-empty string or null";

        case ParameterType::Boolean:
            return "boolean";

        case ParameterType::FileArray:
            return "non-empty array of file inputs";
    }

    return "unknown";
}

[[noreturn]] void invalidParameter(
    const std::string& field,
    const std::string& message,
    json details = json::object()
) {
    details["field"] = field;

    throw ProtocolException(
        "INVALID_PARAMETERS",
        message,
        std::move(details)
    );
}

// Parameter type validation

bool isNonEmptyString(
    const json& value
) {
    return
        value.is_string() &&
        !value.get_ref<const std::string&>().empty();
}

void validateParameters(
    const json& params,
    const ParameterList& specifications,
    const std::string& prefix = ""
);

void validateFileArray(
    const json& files,
    const std::string& field
) {
    if (
        !files.is_array() ||
        files.empty()
    ) {
        invalidParameter(
            field,
            "Expected a non-empty array of file inputs",
            json{
                {"expectedType", "non-empty array"},
                {"actualType", files.type_name()}
            }
        );
    }

    static const ParameterList fileSpecifications{
        required("path"),
        required("contentType"),
        optional(
            "role",
            ParameterType::NullableNonEmptyString
        )
    };

    for (std::size_t i = 0; i < files.size(); ++i) {
        const std::string entryPath =
            field + "[" + std::to_string(i) + "]";

        validateParameters(
            files.at(i),
            fileSpecifications,
            entryPath + "."
        );
    }
}

void validateParameterType(
    const json& value,
    const ParameterSpec& specification,
    const std::string& field
) {
    bool valid = false;

    switch (specification.type) {
        case ParameterType::String:
            valid = value.is_string();
            break;

        case ParameterType::NonEmptyString:
            valid = isNonEmptyString(value);
            break;

        case ParameterType::NullableNonEmptyString:
            valid =
                value.is_null() ||
                isNonEmptyString(value);
            break;

        case ParameterType::Boolean:
            valid = value.is_boolean();
            break;

        case ParameterType::FileArray:
            validateFileArray(value, field);
            return;
    }

    if (!valid) {
        invalidParameter(
            field,
            "Invalid parameter type",
            json{
                {
                    "expectedType",
                    parameterTypeName(specification.type)
                },
                {"actualType", value.type_name()}
            }
        );
    }
}

void validateParameters(
    const json& params,
    const ParameterList& specifications,
    const std::string& prefix
) {
    if (!params.is_object()) {
        invalidParameter(
            prefix.empty()
                ? "params"
                : prefix.substr(0, prefix.size() - 1),
            "Expected a JSON object",
            json{
                {"expectedType", "object"},
                {"actualType", params.type_name()}
            }
        );
    }

    // Reject unknown parameters.

    for (
        auto iterator = params.begin();
        iterator != params.end();
        ++iterator
    ) {
        const auto specification =
            std::find_if(
                specifications.begin(),
                specifications.end(),
                [&iterator](const ParameterSpec& entry) {
                    return entry.name == iterator.key();
                }
            );

        if (specification == specifications.end()) {
            invalidParameter(
                prefix + iterator.key(),
                "Unknown parameter: " + prefix + iterator.key()
            );
        }
    }

    // Validate required parameters and supplied values.

    for (const auto& specification : specifications) {
        const auto iterator =
            params.find(specification.name);

        const std::string field =
            prefix + specification.name;

        if (iterator == params.end()) {
            if (specification.required) {
                invalidParameter(
                    field,
                    "Missing required parameter: " + field
                );
            }

            continue;
        }

        validateParameterType(
            *iterator,
            specification,
            field
        );
    }
}

void validateCommandParameters(
    const CommandSpec& specification,
    const json& params
) {
    validateParameters(
        params,
        specification.parameters
    );

    if (!specification.requiresOptionalParameter) {
        return;
    }

    // Update commands must contain at least one editable field.

    for (const auto& parameter : specification.parameters) {
        if (
            !parameter.required &&
            params.contains(parameter.name)
        ) {
            return;
        }
    }

    json fields = json::array();

    for (const auto& parameter : specification.parameters) {
        if (!parameter.required) {
            fields.push_back(parameter.name);
        }
    }

    throw ProtocolException(
        "INVALID_PARAMETERS",
        "At least one editable parameter must be provided",
        json{
            {"editableFields", std::move(fields)}
        }
    );
}

// Validated parameter access

std::string stringParameter(
    const json& params,
    const std::string& name
) {
    return params.at(name).get<std::string>();
}

std::string stringParameter(
    const json& params,
    const std::string& name,
    const std::string& defaultValue
) {
    const auto iterator =
        params.find(name);

    if (iterator == params.end()) {
        return defaultValue;
    }

    return iterator->get<std::string>();
}

std::optional<std::string> optionalStringParameter(
    const json& params,
    const std::string& name
) {
    const auto iterator =
        params.find(name);

    if (
        iterator == params.end() ||
        iterator->is_null()
    ) {
        return std::nullopt;
    }

    return iterator->get<std::string>();
}

bool booleanParameter(
    const json& params,
    const std::string& name,
    bool defaultValue
) {
    const auto iterator =
        params.find(name);

    if (iterator == params.end()) {
        return defaultValue;
    }

    return iterator->get<bool>();
}

std::vector<FileInput> fileArrayParameter(
    const json& params,
    const std::string& name
) {
    const auto& files =
        params.at(name);

    std::vector<FileInput> result;

    result.reserve(files.size());

    for (const auto& file : files) {
        // Structural validation has already been completed.
        // Business and filesystem validation belong to AasProject
        // and FileManager.

        result.push_back(
            FileInput{
                stringParameter(file, "path"),
                stringParameter(file, "contentType"),
                optionalStringParameter(file, "role")
            }
        );
    }

    return result;
}

// General command handlers

json getHelp();

json getCapabilities() {
    return json{
        {"name", "aas-cli"},
        {"version", AAS_CLI_VERSION},
        {"protocolVersion", "1.0.0"},
        {"profileVersion", AasProfile::profileVersion},
        {"aasMetamodelVersion", AasProfile::metamodelVersion},
        {"formats", json::array({"JSON"})},
        {"persistent", true},
        {"singleSession", true},
        {"resourceVersioning", true},
        {"provenance", true},
        {
            "fileIntegrityAlgorithms",
            json::array({"SHA-256"})
        }
    };
}

// Command registration

const CommandRegistry& getCommandRegistry() {
    static const CommandRegistry registry{

        // General commands

        {
            "help",
            {
                "Returns available commands",
                {},
                false,
                false,
                [](AasProject&, const json&) {
                    return getHelp();
                }
            }
        },

        {
            "getCapabilities",
            {
                "Returns available features",
                {},
                false,
                false,
                [](AasProject&, const json&) {
                    return getCapabilities();
                }
            }
        },

        {
            "create",
            {
                "Creates an empty AAS project",
                {
                    required("path"),
                    required("name"),
                    optional("description", ParameterType::String),
                    optional("discardChanges", ParameterType::Boolean)
                },
                false,
                false,
                [](AasProject& project, const json& params) {
                    return project.create(
                        stringParameter(params, "path"),
                        stringParameter(params, "name"),
                        stringParameter(params, "description", ""),
                        booleanParameter(params, "discardChanges", false)
                    );
                }
            }
        },

        {
            "load",
            {
                "Loads an AAS project",
                {
                    required("path"),
                    optional("discardChanges", ParameterType::Boolean)
                },
                false,
                false,
                [](AasProject& project, const json& params) {
                    return project.load(
                        stringParameter(params, "path"),
                        booleanParameter(params, "discardChanges", false)
                    );
                }
            }
        },

        {
            "save",
            {
                "Atomically saves the current AAS project",
                {
                    required("path"),
                    optional("overwrite", ParameterType::Boolean)
                },
                true,
                false,
                [](AasProject& project, const json& params) {
                    return project.save(
                        stringParameter(params, "path"),
                        booleanParameter(params, "overwrite", false)
                    );
                }
            }
        },

        {
            "validate",
            {
                "Validates the current AAS environment and project profile",
                {},
                true,
                false,
                [](AasProject& project, const json&) {
                    return project.validate();
                }
            }
        },

        {
            "exit",
            {
                "Terminates the process",
                {
                    optional("discardChanges", ParameterType::Boolean)
                },
                false,
                false,
                [](AasProject& project, const json& params) {
                    project.requireExit(
                        booleanParameter(params, "discardChanges", false)
                    );

                    return json::object();
                }
            }
        },

        // Project commands

        {
            "projectGet",
            {
                "Returns current project information",
                {},
                true,
                false,
                [](AasProject& project, const json&) {
                    return project.projectGet();
                }
            }
        },

        {
            "projectUpdate",
            {
                "Updates descriptive project metadata",
                {
                    optional("name"),
                    optional("description", ParameterType::String)
                },
                true,
                true,
                [](AasProject& project, const json& params) {
                    return project.projectUpdate(
                        optionalStringParameter(params, "name"),
                        optionalStringParameter(params, "description")
                    );
                }
            }
        },

        // Scene commands

        {
            "sceneGetAll",
            {
                "Returns all project scenes",
                {},
                true,
                false,
                [](AasProject& project, const json&) {
                    return project.sceneGetAll();
                }
            }
        },

        {
            "sceneGet",
            {
                "Returns a scene",
                {
                    required("id")
                },
                true,
                false,
                [](AasProject& project, const json& params) {
                    return project.sceneGet(
                        stringParameter(params, "id")
                    );
                }
            }
        },

        {
            "sceneCreate",
            {
                "Creates a scene",
                {
                    required("name"),
                    optional("description", ParameterType::String)
                },
                true,
                false,
                [](AasProject& project, const json& params) {
                    return project.sceneCreate(
                        stringParameter(params, "name"),
                        stringParameter(params, "description", "")
                    );
                }
            }
        },

        {
            "sceneUpdate",
            {
                "Updates descriptive scene metadata",
                {
                    required("id"),
                    optional("name"),
                    optional("description", ParameterType::String)
                },
                true,
                true,
                [](AasProject& project, const json& params) {
                    return project.sceneUpdate(
                        stringParameter(params, "id"),
                        optionalStringParameter(params, "name"),
                        optionalStringParameter(params, "description")
                    );
                }
            }
        },

        {
            "sceneDelete",
            {
                "Deletes an empty unreferenced scene",
                {
                    required("id")
                },
                true,
                false,
                [](AasProject& project, const json& params) {
                    return project.sceneDelete(
                        stringParameter(params, "id")
                    );
                }
            }
        },

        // Resource commands

        {
            "resourceGetAll",
            {
                "Returns project resources with optional scene filtering",
                {
                    optional("sceneId")
                },
                true,
                false,
                [](AasProject& project, const json& params) {
                    return project.resourceGetAll(
                        optionalStringParameter(params, "sceneId")
                    );
                }
            }
        },

        {
            "resourceGet",
            {
                "Returns a resource",
                {
                    required("id")
                },
                true,
                false,
                [](AasProject& project, const json& params) {
                    return project.resourceGet(
                        stringParameter(params, "id")
                    );
                }
            }
        },

        {
            "resourceCreate",
            {
                "Creates an empty resource in a scene",
                {
                    required("sceneId"),
                    required("name"),
                    required("type"),
                    optional("description", ParameterType::String)
                },
                true,
                false,
                [](AasProject& project, const json& params) {
                    return project.resourceCreate(
                        stringParameter(params, "sceneId"),
                        stringParameter(params, "name"),
                        stringParameter(params, "type"),
                        stringParameter(params, "description", "")
                    );
                }
            }
        },

        {
            "resourceUpdate",
            {
                "Updates descriptive resource metadata",
                {
                    required("id"),
                    optional("name"),
                    optional("description", ParameterType::String)
                },
                true,
                true,
                [](AasProject& project, const json& params) {
                    return project.resourceUpdate(
                        stringParameter(params, "id"),
                        optionalStringParameter(params, "name"),
                        optionalStringParameter(params, "description")
                    );
                }
            }
        },

        {
            "resourceDelete",
            {
                "Deletes an unreferenced resource without versions",
                {
                    required("id")
                },
                true,
                false,
                [](AasProject& project, const json& params) {
                    return project.resourceDelete(
                        stringParameter(params, "id")
                    );
                }
            }
        },

        {
            "resourceVerify",
            {
                "Verifies resource files against registered metadata",
                {
                    required("id"),
                    optional("versionId")
                },
                true,
                false,
                [](AasProject& project, const json& params) {
                    return project.resourceVerify(
                        stringParameter(params, "id"),
                        optionalStringParameter(params, "versionId")
                    );
                }
            }
        },

        {
            "resourceVerifyAll",
            {
                "Verifies all resource versions with optional scene filtering",
                {
                    optional("sceneId")
                },
                true,
                false,
                [](AasProject& project, const json& params) {
                    return project.resourceVerifyAll(
                        optionalStringParameter(params, "sceneId")
                    );
                }
            }
        },

        // Version commands

        {
            "versionGetAll",
            {
                "Returns all versions of a resource in numerical order",
                {
                    required("resourceId")
                },
                true,
                false,
                [](AasProject& project, const json& params) {
                    return project.versionGetAll(
                        stringParameter(params, "resourceId")
                    );
                }
            }
        },

        {
            "versionGet",
            {
                "Returns a resource version",
                {
                    required("id")
                },
                true,
                false,
                [](AasProject& project, const json& params) {
                    return project.versionGet(
                        stringParameter(params, "id")
                    );
                }
            }
        },

        {
            "versionCreate",
            {
                "Registers a new immutable resource version",
                {
                    required("resourceId"),
                    required("files", ParameterType::FileArray),
                    optional("description", ParameterType::String),
                    optional(
                        "createdBy",
                        ParameterType::NullableNonEmptyString
                    )
                },
                true,
                false,
                [](AasProject& project, const json& params) {
                    return project.versionCreate(
                        stringParameter(params, "resourceId"),
                        fileArrayParameter(params, "files"),
                        stringParameter(params, "description", ""),
                        optionalStringParameter(params, "createdBy")
                    );
                }
            }
        },

        {
            "versionActivate",
            {
                "Verifies, seals and activates a resource version",
                {
                    required("id")
                },
                true,
                false,
                [](AasProject& project, const json& params) {
                    return project.versionActivate(
                        stringParameter(params, "id")
                    );
                }
            }
        },

        // Relationship commands

        {
            "relationshipGetAll",
            {
                "Returns provenance relationships with optional endpoint filtering",
                {
                    optional("sourceId"),
                    optional("targetId")
                },
                true,
                false,
                [](AasProject& project, const json& params) {
                    return project.relationshipGetAll(
                        optionalStringParameter(params, "sourceId"),
                        optionalStringParameter(params, "targetId")
                    );
                }
            }
        },

        {
            "relationshipGet",
            {
                "Returns a provenance relationship",
                {
                    required("id")
                },
                true,
                false,
                [](AasProject& project, const json& params) {
                    return project.relationshipGet(
                        stringParameter(params, "id")
                    );
                }
            }
        },

        {
            "relationshipCreate",
            {
                "Creates a provenance relationship between resource versions",
                {
                    required("sourceId"),
                    required("targetId"),
                    required("type")
                },
                true,
                false,
                [](AasProject& project, const json& params) {
                    return project.relationshipCreate(
                        stringParameter(params, "sourceId"),
                        stringParameter(params, "targetId"),
                        stringParameter(params, "type")
                    );
                }
            }
        },

        {
            "relationshipUpdate",
            {
                "Updates the target or type of an editable relationship",
                {
                    required("id"),
                    optional("targetId"),
                    optional("type")
                },
                true,
                true,
                [](AasProject& project, const json& params) {
                    return project.relationshipUpdate(
                        stringParameter(params, "id"),
                        optionalStringParameter(params, "targetId"),
                        optionalStringParameter(params, "type")
                    );
                }
            }
        },

        {
            "relationshipDelete",
            {
                "Deletes an editable unreferenced relationship",
                {
                    required("id")
                },
                true,
                false,
                [](AasProject& project, const json& params) {
                    return project.relationshipDelete(
                        stringParameter(params, "id")
                    );
                }
            }
        },

        // Provenance commands

        {
            "provenanceGetAncestors",
            {
                "Returns direct or transitive version dependencies",
                {
                    required("id"),
                    optional("recursive", ParameterType::Boolean)
                },
                true,
                false,
                [](AasProject& project, const json& params) {
                    return project.provenanceGetAncestors(
                        stringParameter(params, "id"),
                        booleanParameter(params, "recursive", true)
                    );
                }
            }
        },

        {
            "provenanceGetDescendants",
            {
                "Returns direct or transitive dependent versions",
                {
                    required("id"),
                    optional("recursive", ParameterType::Boolean)
                },
                true,
                false,
                [](AasProject& project, const json& params) {
                    return project.provenanceGetDescendants(
                        stringParameter(params, "id"),
                        booleanParameter(params, "recursive", true)
                    );
                }
            }
        },

        {
            "provenanceGetOutdated",
            {
                "Returns active versions with outdated operational dependencies",
                {
                    optional("sceneId")
                },
                true,
                false,
                [](AasProject& project, const json& params) {
                    return project.provenanceGetOutdated(
                        optionalStringParameter(params, "sceneId")
                    );
                }
            }
        }
    };

    return registry;
}

// Command discovery

json getHelp() {
    json commands = json::array();

    // std::map guarantees lexicographical command ordering.

    for (const auto& entry : getCommandRegistry()) {
        const auto& name =
            entry.first;

        const auto& specification =
            entry.second;

        json requiredParams = json::array();
        json optionalParams = json::array();

        for (const auto& parameter : specification.parameters) {
            if (parameter.required) {
                requiredParams.push_back(
                    parameter.name
                );
            } else {
                optionalParams.push_back(
                    parameter.name
                );
            }
        }

        commands.push_back(
            json{
                {"command", name},
                {"description", specification.description},
                {"requiredParams", std::move(requiredParams)},
                {"optionalParams", std::move(optionalParams)}
            }
        );
    }

    return json{
        {"commands", std::move(commands)}
    };
}

// Command dispatch

json dispatch(
    AasProject& project,
    const ProtocolRequest& request
) {
    const auto& registry =
        getCommandRegistry();

    const auto iterator =
        registry.find(request.command);

    if (iterator == registry.end()) {
        throw ProtocolException(
            "UNKNOWN_COMMAND",
            "Unknown command: " + request.command,
            json{
                {"command", request.command}
            }
        );
    }

    const CommandSpec& specification =
        iterator->second;

    // Validate parameters before inspecting the session state.

    validateCommandParameters(
        specification,
        request.params
    );

    if (specification.requiresProject) {
        project.requireLoaded();
    }

    return specification.handler(
        project,
        request.params
    );
}

// Protocol error conversion

json createProtocolErrorResponse(
    const json& requestId,
    const ProtocolException& error
) {
    return JsonlProtocol::createErrorResponse(
        requestId.is_null()
            ? error.responseId()
            : requestId,
        ProtocolError{
            error.code(),
            error.what(),
            error.details()
        }
    );
}

json createInternalErrorResponse(
    const json& requestId
) {
    return JsonlProtocol::createErrorResponse(
        requestId,
        ProtocolError{
            "INTERNAL_ERROR",
            "An unexpected internal error occurred",
            json::object()
        }
    );
}

// Response serialization and transport

bool writeResponse(
    const json& response
) {
    std::string serialized;

    try {
        serialized =
            JsonlProtocol::serializeResponse(response);
    } catch (const std::exception& error) {
        std::cerr
            << "Response serialization failed: "
            << error.what()
            << '\n';

        const json requestId =
            response.is_object() &&
            response.contains("id")
                ? response.at("id")
                : json(nullptr);

        try {
            serialized =
                JsonlProtocol::serializeResponse(
                    createInternalErrorResponse(requestId)
                );
        } catch (const std::exception&) {
            std::cerr
                << "Cannot serialize fallback response"
                << '\n';

            return false;
        }
    }

    std::cout
        << serialized
        << '\n'
        << std::flush;

    return static_cast<bool>(std::cout);
}

// Persistent JSONL session

int run() {
    AasProject project;

    std::string line;

    while (std::getline(std::cin, line)) {
        if (JsonlProtocol::isEmptyLine(line)) {
            continue;
        }

        json requestId = nullptr;

        json response;

        bool shouldExit = false;

        try {
            const ProtocolRequest request =
                JsonlProtocol::parseRequest(line);

            requestId = request.id;

            json result =
                dispatch(
                    project,
                    request
                );

            response =
                JsonlProtocol::createSuccessResponse(
                    requestId,
                    std::move(result)
                );

            // Termination is requested only after successful dispatch.

            shouldExit =
                request.command == "exit";
        } catch (const ProtocolException& error) {
            response =
                createProtocolErrorResponse(
                    requestId,
                    error
                );
        } catch (const std::exception& error) {
            std::cerr
                << "Internal error: "
                << error.what()
                << '\n';

            response =
                createInternalErrorResponse(
                    requestId
                );
        } catch (...) {
            std::cerr
                << "Unknown internal error"
                << '\n';

            response =
                createInternalErrorResponse(
                    requestId
                );
        }

        // Every non-empty input line produces one response.
        // The response must be flushed before reading another request
        // or terminating the process.

        if (!writeResponse(response)) {
            std::cerr
                << "Cannot write JSONL response to stdout"
                << '\n';

            return 1;
        }

        if (shouldExit) {
            return 0;
        }
    }

    if (std::cin.bad()) {
        std::cerr
            << "Cannot read JSONL request from stdin"
            << '\n';

        return 1;
    }

    // EOF terminates the process without implicitly saving the model.

    return 0;
}

} // namespace

int main() {
    std::ios::sync_with_stdio(false);

    std::cin.tie(nullptr);

    try {
        return run();
    } catch (const std::exception& error) {
        std::cerr
            << "Fatal error: "
            << error.what()
            << '\n';

        return 1;
    } catch (...) {
        std::cerr
            << "Unknown fatal error"
            << '\n';

        return 1;
    }
}