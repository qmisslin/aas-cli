#include "protocol.hpp"

#include <exception>
#include <iostream>
#include <string>

using namespace aas_editor;

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    std::string line;
    bool running = true;

    while (running && std::getline(std::cin, line)) {
        if (line.find_first_not_of(" \t\r\n") == std::string::npos) {
            continue;
        }

        json requestId = nullptr;
        json response;

        try {
            const ProtocolRequest request = JsonlProtocol::parseRequest(line);
            requestId = request.id;

            if (request.command == "help") {
                if (!request.params.empty()) {
                    throw ProtocolException(
                        "INVALID_PARAMETERS",
                        "help expects an empty params object"
                    );
                }

                response = JsonlProtocol::createSuccessResponse(
                    requestId,
                    json{
                        {"commands", json::array({
                            {
                                {"command", "exit"},
                                {"description", "Terminates the process"},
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
                    }
                );
            } else if (request.command == "exit") {
                if (!request.params.empty()) {
                    throw ProtocolException(
                        "INVALID_PARAMETERS",
                        "exit expects an empty params object"
                    );
                }

                response = JsonlProtocol::createSuccessResponse(
                    requestId,
                    json::object()
                );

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
        } catch (const ProtocolException& error) {
            response = JsonlProtocol::createErrorResponse(
                requestId.is_null() ? error.responseId() : requestId,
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
