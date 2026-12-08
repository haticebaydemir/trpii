"""Command-line entry point (placeholder)."""

import sys

from trpii import __version__


def main() -> int:
    print(f"trpii {__version__}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
