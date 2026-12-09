cmake_minimum_required(VERSION 3.21)

project(
    aas-cli
    VERSION 0.1.0
    LANGUAGES CXX
)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

find_package(nlohmann_json 3.11 CONFIG REQUIRED)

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

target_link_libraries(
    aas-cli
    PRIVATE
        nlohmann_json::nlohmann_json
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
