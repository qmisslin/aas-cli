# Build instructions

## Requirements

* C++17 compiler
* CMake 3.21 or newer
* nlohmann/json 3.11 or newer

## macOS

Install dependencies:

```bash
brew install cmake ninja nlohmann-json
```

Configure and build:

```bash
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH="$(brew --prefix)"
cmake --build build --parallel
```

Run:

```bash
./build/aas-cli
```

## Linux

Install a C++ compiler, CMake, Ninja and nlohmann/json using your package manager.

Configure and build:

```bash
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
```

Run:

```bash
./build/aas-cli
```

## Windows

Install Visual Studio 2022 with the Desktop development with C++ workload.

Install nlohmann/json and make its CMake package available to CMake.

Configure and build:

```powershell
cmake -S . -B build -G "Visual Studio 17 2022" -A x64
cmake --build build --config Release --parallel
```

Run:

```powershell
.\build\Release\aas-cli.exe
```

## Tests

```bash
python3 tests/run_all.py ./build/aas-cli
```

On Windows:

```powershell
python tests/run_all.py ./build/Release/aas-cli.exe
```
