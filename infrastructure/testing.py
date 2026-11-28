"""Run the installed package tests in the shared offline environment."""

import sys

from infrastructure.container import run_package

if __name__ == '__main__':
    profile = "package-py313" if sys.argv[1:] == ["313"] else "package"

    raise SystemExit(run_package(profile=profile))
