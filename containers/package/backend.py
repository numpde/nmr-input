"""Call this source tree's declared backend in its checked offline environment."""

import argparse
from importlib import import_module
from pathlib import Path
import tomllib


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument('output', type=Path)
    parser.add_argument('--sdist', action='store_true')
    arguments = parser.parse_args()
    build_system = tomllib.loads(Path('pyproject.toml').read_text(encoding='utf-8'))['build-system']
    backend = import_module(build_system['build-backend'])

    backend.build_wheel(str(arguments.output))

    if arguments.sdist:
        backend.build_sdist(str(arguments.output))


if __name__ == '__main__':
    main()
