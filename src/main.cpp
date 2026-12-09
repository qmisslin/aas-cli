#include "protocol.hpp"
#include "profile.hpp"

#include <exception>
#include <iostream>
#include <string>

using namespace aas_editor;

namespace {

json getHelp() {
    return json{
        {"commands", json::array({
            {
                {"command", "exit"},
                {"description", "Terminates the process"},
                {"requiredParams", json::array()},
                {"optionalParams", json::array({"discardChanges"})}
            },
            {
                {"command", "getCapabilities"},
                {"description", "Returns available features"},
                {"requiredParams", json::array()},
                {"optionalParams", json::array()}
            },
            {
                {"command", "help"},
                {"description", "Returns available commands"},
                {"requiredParams", json::array()},
                {"optionalParams", json::array()}
            }
        })}
    };
}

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
        {"resourceVersioning", false},
        {"provenance", false},
        {"fileIntegrityAlgorithms", json::array()}
    };
}

void validateEmptyParameters(
    const ProtocolRequest& request
) {
    if (!request.params.empty()) {
        throw ProtocolException(
            "INVALID_PARAMETERS",
            request.command + " expects an empty params object"
        );
    }
}

void validateExitParameters(const json& params) {
    for (auto it = params.begin(); it != params.end(); ++it) {
        if (it.key() != "discardChanges") {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Unknown parameter: " + it.key()
            );
        }

        if (!it.value().is_boolean()) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "discardChanges must be a boolean"
            );
        }
    }
}

void verifySdk() {
    const auto environment = AasProfile::createEnvironment();
    const json serialized = AasProfile::serialize(environment);
    const auto deserialized = AasProfile::deserialize(serialized);
    const json roundTrip = AasProfile::serialize(deserialized);

    if (serialized != roundTrip) {
        throw std::runtime_error(
            "AAS SDK serialization round-trip failed"
        );
    }
}

} // namespace

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    try {
        verifySdk();
    } catch (const std::exception& error) {
        std::cerr
            << "AAS SDK initialization failed: "
            << error.what()
            << '\n';

        return 1;
    }

    std::string line;
    bool running = true;

    while (running && std::getline(std::cin, line)) {
        if (line.find_first_not_of(" \t\r\n") == std::string::npos) {
            continue;
        }

        json requestId = nullptr;
        json response;

        try {
            const ProtocolRequest request =
                JsonlProtocol::parseRequest(line);

            requestId = request.id;

            json result;

            if (request.command == "help") {
                validateEmptyParameters(request);
                result = getHelp();
            } else if (request.command == "getCapabilities") {
                validateEmptyParameters(request);
                result = getCapabilities();
            } else if (request.command == "exit") {
                validateExitParameters(request.params);
                result = json::object();
                running = false;
            } else {
                throw ProtocolException(
                    "UNKNOWN_COMMAND",
                    "Unknown command: " + request.command,
                    json{
                        {"command", request.command}
                    }
                );
            }

            response = JsonlProtocol::createSuccessResponse(
                requestId,
                std::move(result)
            );
        } catch (const ProtocolException& error) {
            response = JsonlProtocol::createErrorResponse(
                requestId.is_null()
                    ? error.responseId()
                    : requestId,
                ProtocolError{
                    error.code(),
                    error.what(),
                    error.details()
                }
            );
        } catch (const std::exception& error) {
            std::cerr << error.what() << '\n';

            response = JsonlProtocol::createErrorResponse(
                requestId,
                ProtocolError{
                    "INTERNAL_ERROR",
                    "An unexpected internal error occurred",
                    json::object()
                }
            );
        }

        std::cout
            << JsonlProtocol::serializeResponse(response)
            << std::endl;
    }

    return 0;
}