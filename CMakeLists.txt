cmake_minimum_required(VERSION 3.21)

project(
    aas-cli
    VERSION 0.1.0
    LANGUAGES C CXX
)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

find_package(nlohmann_json 3.11 CONFIG REQUIRED)
find_package(OpenSSL REQUIRED COMPONENTS Crypto)

include(FetchContent)

set(BUILD_TESTS OFF CACHE BOOL "Build dependency tests" FORCE)

FetchContent_Declare(
    aas_core
    GIT_REPOSITORY https://github.com/eclipse-aascw/aas-core3.1-cpp.git
    GIT_TAG 23da0acdfc81ebcac5d9a36887d2d6db2143c484
)

FetchContent_GetProperties(aas_core)

if(NOT aas_core_POPULATED)
    FetchContent_Populate(aas_core)

    add_subdirectory(
        "${aas_core_SOURCE_DIR}"
        "${aas_core_BINARY_DIR}"
        EXCLUDE_FROM_ALL
    )
endif()

# Enforce ABI compatibility with the AAS SDK
# The SDK defaults to C++11 and uses tl::optional instead of std::optional.

set_target_properties(
    aas_core3_1_static
    aas_core3_1
    PROPERTIES
        CXX_STANDARD 17
        CXX_STANDARD_REQUIRED ON
        CXX_EXTENSIONS OFF
)

add_executable(
    aas-cli
    src/main.cpp
    src/protocol.hpp
    src/project.hpp
    src/scene.hpp
    src/resource.hpp
    src/version.hpp
    src/relationship.hpp
    src/provenance.hpp
    src/file.hpp
    src/profile.hpp
)

target_include_directories(
    aas-cli
    PRIVATE
        src
)

target_compile_features(
    aas-cli
    PRIVATE
        cxx_std_17
)

target_compile_definitions(
    aas-cli
    PRIVATE
        AAS_CLI_VERSION="${PROJECT_VERSION}"
)

target_link_libraries(
    aas-cli
    PRIVATE
        nlohmann_json::nlohmann_json
        aas_core3_1_static
        OpenSSL::Crypto
)

if(MSVC)
    target_compile_options(
        aas-cli
        PRIVATE
            /W4
            /permissive-
            /utf-8
    )

    target_compile_definitions(
        aas-cli
        PRIVATE
            NOMINMAX
            WIN32_LEAN_AND_MEAN
            _CRT_SECURE_NO_WARNINGS
    )
else()
    target_compile_options(
        aas-cli
        PRIVATE
            -Wall
            -Wextra
            -Wpedantic
    )
endif()

include(GNUInstallDirs)

install(
    TARGETS aas-cli
    RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR}
)