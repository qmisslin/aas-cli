import argparse
import os
import sys
import unittest

from pathlib import Path


def main():
    parser = argparse.ArgumentParser(
        description="Run the aas-cli automated test suite."
    )

    parser.add_argument(
        "executable",
        type=Path,
        help="Path to the aas-cli executable"
    )

    parser.add_argument(
        "--include-performance",
        action="store_true",
        help="Include performance benchmarks"
    )

    args = parser.parse_args()

    executable = args.executable.resolve()

    if not executable.is_file():
        parser.error(f"Executable not found: {executable}")

    os.environ["AAS_CLI_EXECUTABLE"] = str(executable)

    test_directory = Path(__file__).resolve().parent

    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    for test_file in sorted(test_directory.glob("test_*.py")):
        if (
            test_file.name == "test_performance.py"
            and not args.include_performance
        ):
            continue

        suite.addTests(
            loader.discover(
                str(test_directory),
                pattern=test_file.name
            )
        )

    print(
        "Performance benchmarks: "
        + ("enabled" if args.include_performance else "disabled"),
        flush=True
    )

    result = unittest.TextTestRunner(
        verbosity=2
    ).run(suite)

    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())