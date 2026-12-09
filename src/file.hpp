#pragma once

#include "profile.hpp"
#include "protocol.hpp"

#include <openssl/evp.h>

#include <array>
#include <cerrno>
#include <cstdint>
#include <filesystem>
#include <limits>
#include <memory>
#include <optional>
#include <string>
#include <system_error>
#include <unordered_set>
#include <utility>
#include <vector>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#else
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>
#endif

namespace aas_editor {

namespace fs = std::filesystem;

// File input

struct FileInput {
    std::string path;
    std::string contentType;
    std::optional<std::string> role;

    static FileInput fromJson(const json& value) {
        if (!value.is_object()) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "File input must be an object"
            );
        }

        static const std::unordered_set<std::string> allowedFields{
            "path",
            "contentType",
            "role"
        };

        for (
            auto iterator = value.begin();
            iterator != value.end();
            ++iterator
        ) {
            if (allowedFields.count(iterator.key()) == 0) {
                throw ProtocolException(
                    "INVALID_PARAMETERS",
                    "Unknown file input field: " + iterator.key(),
                    json{
                        {"field", iterator.key()}
                    }
                );
            }
        }

        for (const char* field : {"path", "contentType"}) {
            if (
                !value.contains(field) ||
                !value.at(field).is_string() ||
                value.at(field).get_ref<const std::string&>().empty()
            ) {
                throw ProtocolException(
                    "INVALID_PARAMETERS",
                    "Expected a non-empty string",
                    json{
                        {"field", field}
                    }
                );
            }
        }

        FileInput input{
            value.at("path").get<std::string>(),
            value.at("contentType").get<std::string>(),
            std::nullopt
        };

        if (value.contains("role") && !value.at("role").is_null()) {
            if (
                !value.at("role").is_string() ||
                value.at("role").get_ref<const std::string&>().empty()
            ) {
                throw ProtocolException(
                    "INVALID_PARAMETERS",
                    "File role must be a non-empty string or null",
                    json{
                        {"field", "role"}
                    }
                );
            }

            input.role = value.at("role").get<std::string>();
        }

        input.validate();

        return input;
    }

    void validate() const {
        if (!AasProfile::isRelativePath(path)) {
            throw ProtocolException(
                "INVALID_FILE_PATH",
                "Invalid relative resource path",
                json{
                    {"path", path}
                }
            );
        }

        if (!AasProfile::isContentType(contentType)) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Invalid file content type",
                json{
                    {"field", "contentType"},
                    {"value", contentType}
                }
            );
        }

        if (
            role.has_value() &&
            (
                role->empty() ||
                !AasProfile::isSerializableString(*role)
            )
        ) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Invalid file role",
                json{
                    {"field", "role"}
                }
            );
        }
    }

    json toJson() const {
        return json{
            {"path", path},
            {"contentType", contentType},
            {
                "role",
                role.has_value()
                    ? json(*role)
                    : json(nullptr)
            }
        };
    }
};

// File metadata

struct FileInfo {
    std::string path;
    std::string contentType;
    std::optional<std::string> role;
    std::uint64_t size = 0;
    std::string sha256;

    static FileInfo fromAas(
        const AasProfile::CollectionPtr& element
    ) {
        const json metadata =
            AasProfile::readFileEntry(element);

        FileInfo result;

        result.path =
            metadata.at("path").get<std::string>();

        result.contentType =
            metadata.at("contentType").get<std::string>();

        if (!metadata.at("role").is_null()) {
            result.role =
                metadata.at("role").get<std::string>();
        }

        result.size =
            metadata.at("size").get<std::uint64_t>();

        result.sha256 =
            metadata.at("sha256").get<std::string>();

        return result;
    }

    AasProfile::CollectionPtr toAas(
        std::uint64_t number
    ) const {
        return AasProfile::createFileEntry(
            number,
            path,
            contentType,
            role,
            size,
            sha256
        );
    }

    bool hasSameContent(
        const FileInfo& other
    ) const noexcept {
        return
            size == other.size &&
            sha256 == other.sha256;
    }

    json toJson() const {
        return json{
            {"path", path},
            {"contentType", contentType},
            {
                "role",
                role.has_value()
                    ? json(*role)
                    : json(nullptr)
            },
            {"size", size},
            {"sha256", sha256}
        };
    }
};

// File verification status

enum class FileVerificationStatus {
    Valid,
    Missing,
    SizeMismatch,
    HashMismatch,
    Unreadable,
    InvalidPath,
    ChangedDuringRead
};

inline const char* fileVerificationStatusToString(
    FileVerificationStatus status
) noexcept {
    switch (status) {
        case FileVerificationStatus::Valid:
            return "VALID";

        case FileVerificationStatus::Missing:
            return "MISSING";

        case FileVerificationStatus::SizeMismatch:
            return "SIZE_MISMATCH";

        case FileVerificationStatus::HashMismatch:
            return "HASH_MISMATCH";

        case FileVerificationStatus::Unreadable:
            return "UNREADABLE";

        case FileVerificationStatus::InvalidPath:
            return "INVALID_PATH";

        case FileVerificationStatus::ChangedDuringRead:
            return "CHANGED_DURING_READ";
    }

    return "UNREADABLE";
}

// File verification result

struct FileVerification {
    std::string path;

    FileVerificationStatus status =
        FileVerificationStatus::Unreadable;

    std::uint64_t expectedSize = 0;

    std::optional<std::uint64_t> actualSize;

    std::string expectedSha256;

    std::optional<std::string> actualSha256;

    bool isValid() const noexcept {
        return status == FileVerificationStatus::Valid;
    }

    json toJson() const {
        return json{
            {"path", path},
            {
                "status",
                fileVerificationStatusToString(status)
            },
            {"expectedSize", expectedSize},
            {
                "actualSize",
                actualSize.has_value()
                    ? json(*actualSize)
                    : json(nullptr)
            },
            {"expectedSha256", expectedSha256},
            {
                "actualSha256",
                actualSha256.has_value()
                    ? json(*actualSha256)
                    : json(nullptr)
            }
        };
    }
};

// File digest

struct FileDigest {
    std::uint64_t size = 0;
    std::string sha256;
};

// External file management

class FileManager final {
public:
    inline static constexpr std::size_t bufferSize =
        1024 * 1024;

    FileManager() = delete;

    // Path conversion

    static fs::path fromUtf8(
        const std::string& value
    ) {
        return fs::u8path(value);
    }

    static std::string toUtf8(
        const fs::path& value
    ) {
        return value.generic_u8string();
    }

    // Relative path validation

    static void validateRelativePath(
        const std::string& relativePath
    ) {
        if (!AasProfile::isRelativePath(relativePath)) {
            throw ProtocolException(
                "INVALID_FILE_PATH",
                "Invalid relative resource path",
                json{
                    {"path", relativePath}
                }
            );
        }
    }

    // Project root resolution

    static fs::path getProjectRoot(
        const fs::path& manifestPath
    ) {
        if (
            manifestPath.empty() ||
            manifestPath.filename().empty()
        ) {
            throw ProtocolException(
                "INVALID_FILE_PATH",
                "Invalid project manifest path"
            );
        }

        std::error_code error;

        const fs::path absolutePath =
            fs::absolute(
                manifestPath,
                error
            );

        if (error) {
            throw ProtocolException(
                "INVALID_FILE_PATH",
                "Cannot resolve project manifest path",
                json{
                    {"path", toUtf8(manifestPath)},
                    {"reason", error.message()}
                }
            );
        }

        const fs::path parent =
            absolutePath.parent_path();

        const fs::path root =
            fs::canonical(
                parent,
                error
            );

        if (error) {
            if (isMissingError(error)) {
                throw ProtocolException(
                    "DIRECTORY_NOT_FOUND",
                    "Project directory does not exist",
                    json{
                        {"path", toUtf8(parent)}
                    }
                );
            }

            throw ProtocolException(
                "FILE_READ_ERROR",
                "Cannot resolve project directory",
                json{
                    {"path", toUtf8(parent)},
                    {"reason", error.message()}
                }
            );
        }

        const bool directory =
            fs::is_directory(
                root,
                error
            );

        if (error) {
            throw ProtocolException(
                "FILE_READ_ERROR",
                "Cannot inspect project directory",
                json{
                    {"path", toUtf8(root)},
                    {"reason", error.message()}
                }
            );
        }

        if (!directory) {
            throw ProtocolException(
                "DIRECTORY_NOT_FOUND",
                "Project directory is not a directory",
                json{
                    {"path", toUtf8(root)}
                }
            );
        }

        return root;
    }

    // Resource path resolution

    static fs::path resolvePath(
        const fs::path& manifestPath,
        const std::string& relativePath
    ) {
        validateRelativePath(relativePath);

        const fs::path root =
            getProjectRoot(manifestPath);

        const fs::path manifest =
            root / manifestPath.filename();

        const fs::path relative =
            fromUtf8(relativePath);

        if (
            relative.is_absolute() ||
            relative.has_root_name() ||
            relative.has_root_directory()
        ) {
            invalidPath(
                relativePath,
                "Resource path must be relative"
            );
        }

        const fs::path candidate =
            (root / relative).lexically_normal();

        if (!isInsideDirectory(root, candidate)) {
            invalidPath(
                relativePath,
                "Resource path escapes the project directory"
            );
        }

        if (
            pathsEqual(candidate, manifest) ||
            equivalentIfAvailable(candidate, manifest)
        ) {
            invalidPath(
                relativePath,
                "Project manifest cannot be referenced as a resource"
            );
        }

        fs::path current = root;

        auto iterator = relative.begin();

        while (iterator != relative.end()) {
            current /= *iterator;

            ++iterator;

            const bool last =
                iterator == relative.end();

            std::error_code error;

            const fs::file_status status =
                fs::symlink_status(
                    current,
                    error
                );

            if (error) {
                if (isMissingError(error)) {
                    break;
                }

                throw ProtocolException(
                    "FILE_READ_ERROR",
                    "Cannot inspect resource path",
                    json{
                        {"path", relativePath},
                        {"component", toUtf8(current)},
                        {"reason", error.message()}
                    }
                );
            }

            if (status.type() == fs::file_type::not_found) {
                break;
            }

            if (fs::is_symlink(status)) {
                invalidPath(
                    relativePath,
                    "Symbolic links are not allowed"
                );
            }

#ifdef _WIN32
            validateWindowsPathComponent(
                current,
                relativePath
            );
#endif

            if (!last && !fs::is_directory(status)) {
                invalidPath(
                    relativePath,
                    "Resource path contains a non-directory component"
                );
            }

            if (last && !fs::is_regular_file(status)) {
                invalidPath(
                    relativePath,
                    "Resource path must reference a regular file"
                );
            }
        }

        return candidate;
    }

    // Physical file identity

    static bool samePhysicalFile(
        const fs::path& manifestPath,
        const std::string& first,
        const std::string& second
    ) {
        validateRelativePath(first);
        validateRelativePath(second);

        const fs::path firstPath =
            resolvePath(
                manifestPath,
                first
            );

        const fs::path secondPath =
            resolvePath(
                manifestPath,
                second
            );

        if (pathsEqual(firstPath, secondPath)) {
            return true;
        }

        return equivalentIfAvailable(
            firstPath,
            secondPath
        );
    }

    // File inspection

    static FileInfo inspectFile(
        const fs::path& manifestPath,
        const FileInput& input
    ) {
        input.validate();

        const FileDigest digest =
            computeDigest(
                manifestPath,
                input.path
            );

        return FileInfo{
            input.path,
            input.contentType,
            input.role,
            digest.size,
            digest.sha256
        };
    }

    static std::vector<FileInfo> inspectFiles(
        const fs::path& manifestPath,
        const std::vector<FileInput>& inputs
    ) {
        if (inputs.empty()) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "At least one file is required"
            );
        }

        std::unordered_set<std::string> paths;

        for (const auto& input : inputs) {
            input.validate();

            if (!paths.insert(input.path).second) {
                throw ProtocolException(
                    "INVALID_PARAMETERS",
                    "Duplicate file path in version",
                    json{
                        {"path", input.path}
                    }
                );
            }
        }

        std::vector<fs::path> resolvedPaths;

        resolvedPaths.reserve(inputs.size());

        for (const auto& input : inputs) {
            const fs::path resolved =
                resolvePath(
                    manifestPath,
                    input.path
                );

            for (
                std::size_t i = 0;
                i < resolvedPaths.size();
                ++i
            ) {
                if (
                    pathsEqual(
                        resolved,
                        resolvedPaths[i]
                    ) ||
                    equivalentIfAvailable(
                        resolved,
                        resolvedPaths[i]
                    )
                ) {
                    throw ProtocolException(
                        "INVALID_PARAMETERS",
                        "Multiple paths reference the same physical file",
                        json{
                            {"path", input.path},
                            {"existingPath", inputs[i].path}
                        }
                    );
                }
            }

            resolvedPaths.push_back(resolved);
        }

        std::vector<FileInfo> result;

        result.reserve(inputs.size());

        for (const auto& input : inputs) {
            result.push_back(
                inspectFile(
                    manifestPath,
                    input
                )
            );
        }

        return result;
    }

    // SHA-256 calculation

    static std::string computeSha256(
        const fs::path& manifestPath,
        const std::string& relativePath
    ) {
        return computeDigest(
            manifestPath,
            relativePath
        ).sha256;
    }

    static FileDigest computeDigest(
        const fs::path& manifestPath,
        const std::string& relativePath
    ) {
        const fs::path resolved =
            resolvePath(
                manifestPath,
                relativePath
            );

        NativeFile file(
            resolved,
            relativePath
        );

        const FileSnapshot initial =
            file.snapshot();

        return computeOpenFileDigest(
            manifestPath,
            relativePath,
            file,
            initial
        );
    }

    // File integrity verification

    static FileVerification verifyFile(
        const fs::path& manifestPath,
        const FileInfo& expected
    ) {
        FileVerification result;

        result.path = expected.path;
        result.expectedSize = expected.size;
        result.expectedSha256 = expected.sha256;

        try {
            const fs::path resolved =
                resolvePath(
                    manifestPath,
                    expected.path
                );

            NativeFile file(
                resolved,
                expected.path
            );

            const FileSnapshot initial =
                file.snapshot();

            result.actualSize = initial.size;

            // Avoid hashing when the size already differs.

            if (initial.size != expected.size) {
                result.status =
                    FileVerificationStatus::SizeMismatch;

                return result;
            }

            const FileDigest digest =
                computeOpenFileDigest(
                    manifestPath,
                    expected.path,
                    file,
                    initial
                );

            result.actualSize = digest.size;
            result.actualSha256 = digest.sha256;

            if (digest.size != expected.size) {
                result.status =
                    FileVerificationStatus::SizeMismatch;

                return result;
            }

            if (digest.sha256 != expected.sha256) {
                result.status =
                    FileVerificationStatus::HashMismatch;

                return result;
            }

            result.status =
                FileVerificationStatus::Valid;

            return result;
        } catch (const ProtocolException& error) {
            if (error.code() == "FILE_NOT_FOUND") {
                result.status =
                    FileVerificationStatus::Missing;

                result.actualSize = std::nullopt;
                result.actualSha256 = std::nullopt;

                return result;
            }

            if (
                error.code() == "INVALID_FILE_PATH" ||
                error.code() == "DIRECTORY_NOT_FOUND"
            ) {
                result.status =
                    FileVerificationStatus::InvalidPath;

                result.actualSize = std::nullopt;
                result.actualSha256 = std::nullopt;

                return result;
            }

            if (error.code() == "FILE_READ_ERROR") {
                result.status =
                    FileVerificationStatus::Unreadable;

                result.actualSha256 = std::nullopt;

                return result;
            }

            if (error.code() == "FILE_CHANGED_DURING_READ") {
                result.status =
                    FileVerificationStatus::ChangedDuringRead;

                result.actualSize = std::nullopt;
                result.actualSha256 = std::nullopt;

                return result;
            }

            // Internal errors must remain protocol errors.

            throw;
        }
    }

    static std::vector<FileVerification> verifyFiles(
        const fs::path& manifestPath,
        const std::vector<FileInfo>& expected
    ) {
        std::vector<FileVerification> result;

        result.reserve(expected.size());

        for (const auto& file : expected) {
            result.push_back(
                verifyFile(
                    manifestPath,
                    file
                )
            );
        }

        return result;
    }

    static bool allFilesValid(
        const std::vector<FileVerification>& results
    ) noexcept {
        for (const auto& result : results) {
            if (!result.isValid()) {
                return false;
            }
        }

        return true;
    }

    static json verificationResultsToJson(
        const std::vector<FileVerification>& results
    ) {
        json files = json::array();

        for (const auto& result : results) {
            files.push_back(
                result.toJson()
            );
        }

        return files;
    }

    // File version conflict detection

    static void validateVersionConflicts(
        const fs::path& manifestPath,
        const std::vector<FileInfo>& candidates,
        const std::vector<FileInfo>& existing
    ) {
        for (const auto& candidate : candidates) {
            for (const auto& registered : existing) {
                if (candidate.hasSameContent(registered)) {
                    continue;
                }

                bool sameFile =
                    candidate.path == registered.path;

                if (!sameFile) {
                    try {
                        sameFile = samePhysicalFile(
                            manifestPath,
                            candidate.path,
                            registered.path
                        );
                    } catch (const ProtocolException& error) {
                        if (
                            error.code() != "FILE_NOT_FOUND" &&
                            error.code() != "FILE_READ_ERROR" &&
                            error.code() != "INVALID_FILE_PATH"
                        ) {
                            throw;
                        }

                        // An unavailable historical file may not have
                        // a resolvable physical identity.
                    }
                }

                if (!sameFile) {
                    continue;
                }

                throw ProtocolException(
                    "FILE_VERSION_CONFLICT",
                    "File path refers to incompatible version contents",
                    json{
                        {"path", candidate.path},
                        {"existingPath", registered.path},
                        {"expectedSize", registered.size},
                        {"actualSize", candidate.size},
                        {"expectedSha256", registered.sha256},
                        {"actualSha256", candidate.sha256}
                    }
                );
            }
        }
    }

    // AAS file entry conversion

    static AasProfile::ElementList createFileEntries(
        const std::vector<FileInfo>& files
    ) {
        if (files.empty()) {
            throw ProtocolException(
                "INVALID_PARAMETERS",
                "Version must reference at least one file"
            );
        }

        AasProfile::ElementList result;

        result.reserve(files.size());

        std::uint64_t number = 1;

        for (const auto& file : files) {
            result.push_back(
                file.toAas(number)
            );

            ++number;
        }

        return result;
    }

    static std::vector<FileInfo> readFileEntries(
        const AasProfile::CollectionPtr& version
    ) {
        const auto files =
            AasProfile::getCollection(
                version,
                AasProfile::filesIdShort
            );

        const auto entries =
            AasProfile::getFileEntries(files);

        std::vector<FileInfo> result;

        result.reserve(entries.size());

        for (const auto& entry : entries) {
            result.push_back(
                FileInfo::fromAas(entry)
            );
        }

        return result;
    }

private:
    // File identity and modification metadata

    struct FileSnapshot {
        std::uint64_t size = 0;

        std::uint64_t device = 0;
        std::uint64_t identity = 0;

        std::int64_t modifiedSeconds = 0;
        std::int64_t modifiedNanoseconds = 0;

        std::int64_t changedSeconds = 0;
        std::int64_t changedNanoseconds = 0;

        bool operator==(
            const FileSnapshot& other
        ) const noexcept {
            return
                size == other.size &&
                device == other.device &&
                identity == other.identity &&
                modifiedSeconds == other.modifiedSeconds &&
                modifiedNanoseconds == other.modifiedNanoseconds &&
                changedSeconds == other.changedSeconds &&
                changedNanoseconds == other.changedNanoseconds;
        }

        bool operator!=(
            const FileSnapshot& other
        ) const noexcept {
            return !(*this == other);
        }
    };

    // Native read-only file handle

    class NativeFile final {
    public:
        NativeFile(
            const fs::path& path,
            std::string relativePath
        )
            : relativePath_(std::move(relativePath)) {
            open(path);
        }

        NativeFile(const NativeFile&) = delete;

        NativeFile& operator=(const NativeFile&) = delete;

        NativeFile(NativeFile&&) = delete;

        NativeFile& operator=(NativeFile&&) = delete;

        ~NativeFile() {
            close();
        }

        std::size_t read(
            unsigned char* buffer,
            std::size_t capacity
        ) {
#ifdef _WIN32
            if (
                capacity >
                static_cast<std::size_t>(
                    (std::numeric_limits<DWORD>::max)()
                )
            ) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "File read buffer exceeds platform limits"
                );
            }

            DWORD bytesRead = 0;

            const BOOL success = ReadFile(
                handle_,
                buffer,
                static_cast<DWORD>(capacity),
                &bytesRead,
                nullptr
            );

            if (!success) {
                const DWORD error = GetLastError();

                if (error == ERROR_HANDLE_EOF) {
                    return 0;
                }

                throwWindowsReadError(
                    error,
                    "Cannot read resource file"
                );
            }

            return static_cast<std::size_t>(bytesRead);
#else
            ssize_t bytesRead;

            do {
                bytesRead = ::read(
                    descriptor_,
                    buffer,
                    capacity
                );
            } while (bytesRead < 0 && errno == EINTR);

            if (bytesRead < 0) {
                throwPosixReadError(
                    errno,
                    "Cannot read resource file"
                );
            }

            return static_cast<std::size_t>(bytesRead);
#endif
        }

        FileSnapshot snapshot() const {
#ifdef _WIN32
            BY_HANDLE_FILE_INFORMATION information{};

            if (
                !GetFileInformationByHandle(
                    handle_,
                    &information
                )
            ) {
                throwWindowsReadError(
                    GetLastError(),
                    "Cannot inspect resource file"
                );
            }

            if (
                information.dwFileAttributes &
                (
                    FILE_ATTRIBUTE_DIRECTORY |
                    FILE_ATTRIBUTE_REPARSE_POINT
                )
            ) {
                FileManager::invalidPath(
                    relativePath_,
                    "Resource must be a regular non-reparse file"
                );
            }

            FILE_BASIC_INFO basicInformation{};

            if (
                !GetFileInformationByHandleEx(
                    handle_,
                    FileBasicInfo,
                    &basicInformation,
                    sizeof(basicInformation)
                )
            ) {
                throwWindowsReadError(
                    GetLastError(),
                    "Cannot read resource modification metadata"
                );
            }

            FileSnapshot result;

            result.size =
                (
                    static_cast<std::uint64_t>(
                        information.nFileSizeHigh
                    ) << 32
                ) |
                static_cast<std::uint64_t>(
                    information.nFileSizeLow
                );

            result.device =
                information.dwVolumeSerialNumber;

            result.identity =
                (
                    static_cast<std::uint64_t>(
                        information.nFileIndexHigh
                    ) << 32
                ) |
                static_cast<std::uint64_t>(
                    information.nFileIndexLow
                );

            // Windows timestamps use 100-nanosecond intervals.

            result.modifiedSeconds =
                basicInformation.LastWriteTime.QuadPart /
                10000000;

            result.modifiedNanoseconds =
                (
                    basicInformation.LastWriteTime.QuadPart %
                    10000000
                ) * 100;

            result.changedSeconds =
                basicInformation.ChangeTime.QuadPart /
                10000000;

            result.changedNanoseconds =
                (
                    basicInformation.ChangeTime.QuadPart %
                    10000000
                ) * 100;

            return result;
#else
            struct stat information{};

            if (
                ::fstat(
                    descriptor_,
                    &information
                ) != 0
            ) {
                throwPosixReadError(
                    errno,
                    "Cannot inspect resource file"
                );
            }

            if (!S_ISREG(information.st_mode)) {
                FileManager::invalidPath(
                    relativePath_,
                    "Resource must be a regular file"
                );
            }

            if (information.st_size < 0) {
                throw ProtocolException(
                    "FILE_READ_ERROR",
                    "Invalid physical file size",
                    json{
                        {"path", relativePath_}
                    }
                );
            }

            FileSnapshot result;

            result.size =
                static_cast<std::uint64_t>(
                    information.st_size
                );

            result.device =
                static_cast<std::uint64_t>(
                    information.st_dev
                );

            result.identity =
                static_cast<std::uint64_t>(
                    information.st_ino
                );

#ifdef __APPLE__
            result.modifiedSeconds =
                information.st_mtimespec.tv_sec;

            result.modifiedNanoseconds =
                information.st_mtimespec.tv_nsec;

            result.changedSeconds =
                information.st_ctimespec.tv_sec;

            result.changedNanoseconds =
                information.st_ctimespec.tv_nsec;
#else
            result.modifiedSeconds =
                information.st_mtim.tv_sec;

            result.modifiedNanoseconds =
                information.st_mtim.tv_nsec;

            result.changedSeconds =
                information.st_ctim.tv_sec;

            result.changedNanoseconds =
                information.st_ctim.tv_nsec;
#endif

            return result;
#endif
        }

    private:
        std::string relativePath_;

#ifdef _WIN32
        HANDLE handle_ = INVALID_HANDLE_VALUE;
#else
        int descriptor_ = -1;
#endif

        void open(
            const fs::path& path
        ) {
#ifdef _WIN32
            handle_ = CreateFileW(
                path.c_str(),
                GENERIC_READ,
                FILE_SHARE_READ,
                nullptr,
                OPEN_EXISTING,
                FILE_ATTRIBUTE_NORMAL |
                    FILE_FLAG_SEQUENTIAL_SCAN |
                    FILE_FLAG_OPEN_REPARSE_POINT,
                nullptr
            );

            if (handle_ == INVALID_HANDLE_VALUE) {
                throwWindowsReadError(
                    GetLastError(),
                    "Cannot open resource file"
                );
            }

            try {
                if (
                    GetFileType(handle_) !=
                    FILE_TYPE_DISK
                ) {
                    FileManager::invalidPath(
                        relativePath_,
                        "Resource must reference a disk file"
                    );
                }

                static_cast<void>(snapshot());
            } catch (...) {
                close();
                throw;
            }
#else
            int flags = O_RDONLY;

#ifdef O_CLOEXEC
            flags |= O_CLOEXEC;
#endif

#ifdef O_NOFOLLOW
            flags |= O_NOFOLLOW;
#endif

#ifdef O_NONBLOCK
            flags |= O_NONBLOCK;
#endif

            do {
                descriptor_ = ::open(
                    path.c_str(),
                    flags
                );
            } while (
                descriptor_ < 0 &&
                errno == EINTR
            );

            if (descriptor_ < 0) {
                throwPosixReadError(
                    errno,
                    "Cannot open resource file"
                );
            }

            try {
                static_cast<void>(snapshot());
            } catch (...) {
                close();
                throw;
            }
#endif
        }

        void close() noexcept {
#ifdef _WIN32
            if (handle_ != INVALID_HANDLE_VALUE) {
                CloseHandle(handle_);

                handle_ = INVALID_HANDLE_VALUE;
            }
#else
            if (descriptor_ >= 0) {
                ::close(descriptor_);

                descriptor_ = -1;
            }
#endif
        }

#ifdef _WIN32
        [[noreturn]] void throwWindowsReadError(
            DWORD error,
            const std::string& message
        ) const {
            std::string code =
                "FILE_READ_ERROR";

            if (
                error == ERROR_FILE_NOT_FOUND ||
                error == ERROR_PATH_NOT_FOUND
            ) {
                code = "FILE_NOT_FOUND";
            } else if (
                error == ERROR_INVALID_NAME ||
                error == ERROR_BAD_PATHNAME ||
                error == ERROR_DIRECTORY
            ) {
                code = "INVALID_FILE_PATH";
            }

            const std::error_code systemError(
                static_cast<int>(error),
                std::system_category()
            );

            throw ProtocolException(
                code,
                message,
                json{
                    {"path", relativePath_},
                    {"reason", systemError.message()},
                    {"nativeCode", error}
                }
            );
        }
#else
        [[noreturn]] void throwPosixReadError(
            int error,
            const std::string& message
        ) const {
            std::string code =
                "FILE_READ_ERROR";

            if (error == ENOENT) {
                code = "FILE_NOT_FOUND";
            } else if (
                error == ELOOP ||
                error == ENOTDIR ||
                error == ENAMETOOLONG ||
                error == EISDIR
            ) {
                code = "INVALID_FILE_PATH";
            }

            const std::error_code systemError(
                error,
                std::generic_category()
            );

            throw ProtocolException(
                code,
                message,
                json{
                    {"path", relativePath_},
                    {"reason", systemError.message()},
                    {"nativeCode", error}
                }
            );
        }
#endif
    };

    // Path helpers

    static bool isMissingError(
        const std::error_code& error
    ) noexcept {
        return
            error ==
            std::make_error_condition(
                std::errc::no_such_file_or_directory
            );
    }

    static bool pathsEqual(
        const fs::path& first,
        const fs::path& second
    ) {
#ifdef _WIN32
        const std::wstring left =
            first.lexically_normal().native();

        const std::wstring right =
            second.lexically_normal().native();

        if (
            left.size() >
                static_cast<std::size_t>(
                    (std::numeric_limits<int>::max)()
                ) ||
            right.size() >
                static_cast<std::size_t>(
                    (std::numeric_limits<int>::max)()
                )
        ) {
            return false;
        }

        return CompareStringOrdinal(
            left.c_str(),
            static_cast<int>(left.size()),
            right.c_str(),
            static_cast<int>(right.size()),
            TRUE
        ) == CSTR_EQUAL;
#else
        return
            first.lexically_normal() ==
            second.lexically_normal();
#endif
    }

    static bool equivalentIfAvailable(
        const fs::path& first,
        const fs::path& second
    ) {
        std::error_code error;

        const bool equivalent =
            fs::equivalent(
                first,
                second,
                error
            );

        return !error && equivalent;
    }

    static bool isInsideDirectory(
        const fs::path& directory,
        const fs::path& candidate
    ) {
        const fs::path normalizedDirectory =
            directory.lexically_normal();

        const fs::path normalizedCandidate =
            candidate.lexically_normal();

        auto directoryIterator =
            normalizedDirectory.begin();

        auto candidateIterator =
            normalizedCandidate.begin();

        while (
            directoryIterator !=
            normalizedDirectory.end()
        ) {
            if (
                candidateIterator ==
                normalizedCandidate.end()
            ) {
                return false;
            }

            if (
                !pathsEqual(
                    *directoryIterator,
                    *candidateIterator
                )
            ) {
                return false;
            }

            ++directoryIterator;
            ++candidateIterator;
        }

        // The resource must be a child of the directory.

        return
            candidateIterator !=
            normalizedCandidate.end();
    }

#ifdef _WIN32
    static void validateWindowsPathComponent(
        const fs::path& component,
        const std::string& relativePath
    ) {
        const DWORD attributes =
            GetFileAttributesW(component.c_str());

        if (attributes == INVALID_FILE_ATTRIBUTES) {
            const DWORD error = GetLastError();

            throw ProtocolException(
                "FILE_READ_ERROR",
                "Cannot inspect Windows resource path component",
                json{
                    {"path", relativePath},
                    {"component", toUtf8(component)},
                    {"nativeCode", error}
                }
            );
        }

        if (
            attributes &
            FILE_ATTRIBUTE_REPARSE_POINT
        ) {
            invalidPath(
                relativePath,
                "Reparse points and junctions are not allowed"
            );
        }
    }
#endif

    // SHA-256 implementation

    static FileDigest computeOpenFileDigest(
        const fs::path& manifestPath,
        const std::string& relativePath,
        NativeFile& file,
        const FileSnapshot& initial
    ) {
        using DigestContext = std::unique_ptr<
            EVP_MD_CTX,
            decltype(&EVP_MD_CTX_free)
        >;

        DigestContext context(
            EVP_MD_CTX_new(),
            &EVP_MD_CTX_free
        );

        if (!context) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Cannot allocate SHA-256 context"
            );
        }

        if (
            EVP_DigestInit_ex(
                context.get(),
                EVP_sha256(),
                nullptr
            ) != 1
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Cannot initialize SHA-256 context"
            );
        }

        std::vector<unsigned char> buffer(
            bufferSize
        );

        std::uint64_t totalBytes = 0;

        while (true) {
            const std::size_t bytesRead =
                file.read(
                    buffer.data(),
                    buffer.size()
                );

            if (bytesRead == 0) {
                break;
            }

            if (
                totalBytes >
                (std::numeric_limits<std::uint64_t>::max)() -
                    static_cast<std::uint64_t>(bytesRead)
            ) {
                throw ProtocolException(
                    "FILE_READ_ERROR",
                    "Resource file size exceeds supported limits",
                    json{
                        {"path", relativePath}
                    }
                );
            }

            if (
                EVP_DigestUpdate(
                    context.get(),
                    buffer.data(),
                    bytesRead
                ) != 1
            ) {
                throw ProtocolException(
                    "INTERNAL_ERROR",
                    "Cannot update SHA-256 digest"
                );
            }

            totalBytes +=
                static_cast<std::uint64_t>(
                    bytesRead
                );

            if (totalBytes > initial.size) {
                changedDuringRead(relativePath);
            }
        }

        const FileSnapshot final =
            file.snapshot();

        if (
            initial != final ||
            totalBytes != initial.size
        ) {
            changedDuringRead(relativePath);
        }

        verifyCurrentFileIdentity(
            manifestPath,
            relativePath,
            initial
        );

        std::array<unsigned char, EVP_MAX_MD_SIZE> digest{};

        unsigned int digestLength = 0;

        if (
            EVP_DigestFinal_ex(
                context.get(),
                digest.data(),
                &digestLength
            ) != 1
        ) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Cannot finalize SHA-256 digest"
            );
        }

        if (digestLength != 32) {
            throw ProtocolException(
                "INTERNAL_ERROR",
                "Unexpected SHA-256 digest length"
            );
        }

        return FileDigest{
            totalBytes,
            toHex(
                digest.data(),
                digestLength
            )
        };
    }

    static void verifyCurrentFileIdentity(
        const fs::path& manifestPath,
        const std::string& relativePath,
        const FileSnapshot& initial
    ) {
        try {
            const fs::path resolved =
                resolvePath(
                    manifestPath,
                    relativePath
                );

            NativeFile current(
                resolved,
                relativePath
            );

            if (current.snapshot() != initial) {
                changedDuringRead(relativePath);
            }
        } catch (const ProtocolException& error) {
            if (
                error.code() == "FILE_NOT_FOUND" ||
                error.code() == "FILE_READ_ERROR" ||
                error.code() == "INVALID_FILE_PATH" ||
                error.code() == "DIRECTORY_NOT_FOUND"
            ) {
                changedDuringRead(relativePath);
            }

            throw;
        }
    }

    static std::string toHex(
        const unsigned char* bytes,
        std::size_t count
    ) {
        static constexpr char alphabet[] =
            "0123456789abcdef";

        std::string result;

        result.reserve(count * 2);

        for (
            std::size_t i = 0;
            i < count;
            ++i
        ) {
            const unsigned char byte =
                bytes[i];

            result.push_back(
                alphabet[(byte >> 4) & 0x0F]
            );

            result.push_back(
                alphabet[byte & 0x0F]
            );
        }

        return result;
    }

    // Error helpers

    [[noreturn]] static void invalidPath(
        const std::string& relativePath,
        const std::string& message
    ) {
        throw ProtocolException(
            "INVALID_FILE_PATH",
            message,
            json{
                {"path", relativePath}
            }
        );
    }

    [[noreturn]] static void changedDuringRead(
        const std::string& relativePath
    ) {
        throw ProtocolException(
            "FILE_CHANGED_DURING_READ",
            "Resource file changed during reading",
            json{
                {"path", relativePath}
            }
        );
    }
};

} // namespace aas_editor