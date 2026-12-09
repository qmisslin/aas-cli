import os
import sys
import unittest
from pathlib import Path


def main():
    if len(sys.argv) != 2:
        print("Usage: python tests/run_all.py <executable>")
        return 1

    executable = Path(sys.argv[1]).resolve()

    if not executable.is_file():
        print(f"Executable not found: {executable}")
        return 1

    os.environ["AAS_CLI_EXECUTABLE"] = str(executable)

    suite = unittest.defaultTestLoader.discover(
        str(Path(__file__).resolve().parent),
        pattern="test_*.py"
    )

    result = unittest.TextTestRunner(
        verbosity=2
    ).run(suite)

    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
