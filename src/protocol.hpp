#pragma once

#include <nlohmann/json.hpp>

#include <stdexcept>
#include <string>
#include <unordered_set>
#include <utility>
#include <vector>

namespace aas_editor {

using json = nlohmann::json;

struct ProtocolRequest {
    std::string id;
    std::string command;
    json params;
};

struct ProtocolError {
    std::string code;
    std::string message;
    json details = json::object();
};

class ProtocolException final : public std::runtime_error {
public:
    ProtocolException(
        std::string code,
        std::string message,
        json details = json::object(),
        json responseId = nullptr
    )
        : std::runtime_error(message),
          code_(std::move(code)),
          details_(normalizeDetails(std::move(details))),
          responseId_(normalizeResponseId(std::move(responseId))) {}

    const std::string& code() const noexcept {
        return code_;
    }

    const json& details() const noexcept {
        return details_;
    }

    const json& responseId() const noexcept {
        return responseId_;
    }

private:
    std::string code_;
    json details_;
    json responseId_;

    static json normalizeDetails(json details) {
        if (!details.is_object()) {
            return json::object();
        }

        return details;
    }

    static json normalizeResponseId(json id) {
        if (!id.is_string()) {
            return nullptr;
        }

        if (id.get_ref<const std::string&>().empty()) {
            return nullptr;
        }

        return id;
    }
};

class JsonlProtocol final {
public:
    JsonlProtocol() = delete;

    static ProtocolRequest parseRequest(const std::string& line) {
        const ParseResult parsed = parseJson(line);

        const json& document = parsed.document;

        if (!document.is_object()) {
            throw ProtocolException(
                "INVALID_JSON",
                "JSONL request must be a JSON object"
            );
        }

        const json responseId = parsed.duplicateRootId
            ? json(nullptr)
            : extractResponseId(document);

        if (parsed.hasDuplicateKey) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Duplicate JSON object key",
                json{
                    {"field", parsed.duplicateKey}
                },
                responseId
            );
        }

        validateRequestFields(document, responseId);
        validateRequestId(document);
        validateCommand(document, responseId);
        validateParameters(document, responseId);

        return ProtocolRequest{
            document.at("id").get<std::string>(),
            document.at("command").get<std::string>(),
            document.at("params")
        };
    }

    static json createSuccessResponse(
        const json& id,
        json result
    ) {
        return json{
            {"id", normalizeResponseId(id)},
            {"ok", true},
            {"result", std::move(result)}
        };
    }

    static json createErrorResponse(
        const json& id,
        const ProtocolError& error
    ) {
        return json{
            {"id", normalizeResponseId(id)},
            {"ok", false},
            {"error", {
                {"code", error.code},
                {"message", error.message},
                {
                    "details",
                    error.details.is_object()
                        ? error.details
                        : json::object()
                }
            }}
        };
    }

    static json createErrorResponse(
        const ProtocolException& error
    ) {
        return createErrorResponse(
            error.responseId(),
            ProtocolError{
                error.code(),
                error.what(),
                error.details()
            }
        );
    }

    static std::string serializeResponse(const json& response) {
        return response.dump(
            -1,
            ' ',
            false,
            json::error_handler_t::strict
        );
    }

    static bool isEmptyLine(const std::string& line) noexcept {
        return line.find_first_not_of(" \t\r\n")
            == std::string::npos;
    }

private:
    struct ParseResult {
        json document;
        bool hasDuplicateKey = false;
        bool duplicateRootId = false;
        std::string duplicateKey;
    };

    static ParseResult parseJson(const std::string& line) {
        ParseResult result;

        std::vector<std::unordered_set<std::string>> objectKeys;

        const json::parser_callback_t callback = [
            &result,
            &objectKeys
        ](
            int depth,
            json::parse_event_t event,
            json& value
        ) -> bool {
            switch (event) {
                case json::parse_event_t::object_start:
                    objectKeys.emplace_back();
                    break;

                case json::parse_event_t::key: {
                    if (objectKeys.empty()) {
                        throw std::logic_error(
                            "Unexpected JSON object key"
                        );
                    }

                    const auto& key =
                        value.get_ref<const std::string&>();

                    auto& keys = objectKeys.back();

                    const bool inserted = keys.insert(key).second;

                    if (!inserted) {
                        if (!result.hasDuplicateKey) {
                            result.hasDuplicateKey = true;
                            result.duplicateKey = key;
                        }

                        if (
                            depth == 1 &&
                            objectKeys.size() == 1 &&
                            key == "id"
                        ) {
                            result.duplicateRootId = true;
                        }
                    }

                    break;
                }

                case json::parse_event_t::object_end:
                    if (objectKeys.empty()) {
                        throw std::logic_error(
                            "Unexpected JSON object end"
                        );
                    }

                    objectKeys.pop_back();
                    break;

                case json::parse_event_t::array_start:
                case json::parse_event_t::array_end:
                case json::parse_event_t::value:
                    break;
            }

            return true;
        };

        try {
            result.document = json::parse(
                line,
                callback,
                true,
                false
            );
        } catch (const json::exception&) {
            throw ProtocolException(
                "INVALID_JSON",
                "Invalid JSONL request",
                json::object(),
                nullptr
            );
        }

        return result;
    }

    static json normalizeResponseId(const json& id) {
        if (!id.is_string()) {
            return nullptr;
        }

        if (id.get_ref<const std::string&>().empty()) {
            return nullptr;
        }

        return id;
    }

    static json extractResponseId(const json& document) {
        if (!document.is_object()) {
            return nullptr;
        }

        const auto iterator = document.find("id");

        if (iterator == document.end()) {
            return nullptr;
        }

        return normalizeResponseId(*iterator);
    }

    static void validateRequestFields(
        const json& document,
        const json& responseId
    ) {
        static const std::unordered_set<std::string> allowedFields{
            "id",
            "command",
            "params"
        };

        for (
            auto iterator = document.begin();
            iterator != document.end();
            ++iterator
        ) {
            if (allowedFields.count(iterator.key()) == 0) {
                throw ProtocolException(
                    "INVALID_PARAMETERS",
                    "Unknown request field: " + iterator.key(),
                    json{
                        {"field", iterator.key()}
                    },
                    responseId
                );
            }
        }

        for (const char* field : {"id", "command", "params"}) {
            if (!document.contains(field)) {
                throw ProtocolException(
                    "INVALID_PARAMETERS",
                    "Missing required request field: " +
                        std::string(field),
                    json{
                        {"field", field}
                    },
                    responseId
                );
            }
        }
    }

    static void validateRequestId(const json& document) {
        const json& id = document.at("id");

        if (
            !id.is_string() ||
            id.get_ref<const std::string&>().empty()
        ) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Request id must be a non-empty string",
                json{
                    {"field", "id"},
                    {"expectedType", "non-empty string"},
                    {"actualType", id.type_name()}
                },
                nullptr
            );
        }
    }

    static void validateCommand(
        const json& document,
        const json& responseId
    ) {
        const json& command = document.at("command");

        if (
            !command.is_string() ||
            command.get_ref<const std::string&>().empty()
        ) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Request command must be a non-empty string",
                json{
                    {"field", "command"},
                    {"expectedType", "non-empty string"},
                    {"actualType", command.type_name()}
                },
                responseId
            );
        }
    }

    static void validateParameters(
        const json& document,
        const json& responseId
    ) {
        const json& params = document.at("params");

        if (!params.is_object()) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Request params must be a JSON object",
                json{
                    {"field", "params"},
                    {"expectedType", "object"},
                    {"actualType", params.type_name()}
                },
                responseId
            );
        }
    }
};

} // namespace aas_editor
