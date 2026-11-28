"""Run the installed package tests in the shared offline environment."""

from infrastructure.container import run_package

if __name__ == '__main__':
    raise SystemExit(run_package())
