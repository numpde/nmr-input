"""Build and qualify offline, then retain exact artifacts in the declared output mount."""

import hashlib
from importlib import import_module
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import venv
import zipfile


def run_backend(backend_command: list[str], *, cwd: Path | None = None) -> None:
    subprocess.run(backend_command, check=True, stdout=sys.stderr, cwd=cwd)


def payload(built_wheel: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(built_wheel) as artifact_archive:
        return {
            member_name: artifact_archive.read(member_name)
            for member_name in artifact_archive.namelist()
            if not member_name.endswith('/RECORD')
        }


def contracts() -> int:
    """Install the qualified artifact in the separately checked light environment."""
    (qualified_wheel,) = Path('/artifacts').glob('nmr_input-*.whl')

    # A private import prefix preserves this lightweight probe's noexec scratch.
    run_backend(
        [
            sys.executable,
            '-m',
            'pip',
            '--isolated',
            'install',
            '--root-user-action=ignore',
            '--no-index',
            '--no-deps',
            '--target',
            '/tmp/contracts',
            str(qualified_wheel),
        ]
    )

    sys.path.insert(0, '/tmp/contracts')
    operations = import_module('nmr_input.operations')
    source = import_module('nmr_input.refs').SourceRef('contracts:probe')
    access = import_module('nmr_input.access').SnapshotAccess({source.upload_ref: b'probe'})
    inventory = import_module('nmr_input.inspection').Inventory((), True, ())

    assert operations.INSPECT_SOURCE.name == 'inspect_source'
    assert operations.decode_source({'upload_ref': source.upload_ref, 'member': None}) == source
    assert access.read(source).contents == b'probe'
    assert inventory.complete
    assert not {'numpy', 'nmrglue', 'rdkit'}.intersection(sys.modules)

    print('Qualified lightweight interpreter contracts without scientific dependencies.', file=sys.stderr)

    return 0


def main() -> int:
    # The common complete-environment stage supplies dependencies. This local
    # layer admits the built wheel without exposing the editable source to imports.
    venv.create('/tmp/venv', with_pip=True, system_site_packages=True)

    package_python = '/tmp/venv/bin/python'
    pip_arguments = [package_python, '-m', 'pip', '--isolated', '--disable-pip-version-check']

    package_source = Path('/tmp/package')

    package_source.mkdir()
    shutil.copyfile('/work/pyproject.toml', package_source / 'pyproject.toml')

    for member_name in ('README.md', 'LICENSE'):
        if Path('/work', member_name).exists():
            shutil.copyfile(Path('/work', member_name), package_source / member_name)

    shutil.copytree('/work/src', package_source / 'src')
    built_artifacts = Path('/tmp/artifacts')

    built_artifacts.mkdir()

    # Call the pinned backend directly; no dependency resolution or frontend bootstrap.
    run_backend(
        [
            package_python,
            '-B',
            '/build_backend.py',
            '/tmp/artifacts',
            '--sdist',
        ],
        cwd=package_source,
    )

    (built_wheel,) = built_artifacts.glob('*.whl')
    (built_sdist,) = built_artifacts.glob('*.tar.gz')

    run_backend([*pip_arguments, 'install', '--no-index', '--no-deps', str(built_wheel)])
    run_backend([*pip_arguments, 'check'])

    run_backend(
        [
            package_python,
            '-B',
            '/shared-test-suite.py',
            '/work/tests',
            '--top-level',
            '/work',
            '--pattern',
            'test_*.py',
            '--workers',
            '1',
        ]
    )

    with tarfile.open(built_sdist) as artifact_archive:
        artifact_archive.extractall('/tmp/rebuild', filter='data')

    (rebuilt_source,) = Path('/tmp/rebuild').iterdir()

    Path('/tmp/rebuilt').mkdir()

    run_backend(
        [package_python, '-B', '/build_backend.py', '/tmp/rebuilt'],
        cwd=rebuilt_source,
    )

    (rebuilt_wheel,) = Path('/tmp/rebuilt').glob('*.whl')

    if payload(built_wheel) != payload(rebuilt_wheel):
        raise ValueError('The source archive rebuild differs from the qualified wheel contents.')

    run_backend([*pip_arguments, 'install', '--no-index', '--no-deps', '--force-reinstall', str(rebuilt_wheel)])

    run_backend(
        [
            package_python,
            '-B',
            '/shared-test-suite.py',
            '/work/tests',
            '--top-level',
            '/work',
            '--pattern',
            'test_*.py',
            '--workers',
            '1',
        ]
    )

    print('Qualified installed wheel and source rebuild.', file=sys.stderr)

    for qualified_artifact in sorted(built_artifacts.iterdir()):
        print(
            f'QUALIFIED_SHA256 {hashlib.sha256(qualified_artifact.read_bytes()).hexdigest()} {qualified_artifact.name}',
            file=sys.stderr,
        )

    if sys.argv[1] == 'build':
        for qualified_artifact in sorted(built_artifacts.iterdir()):
            shutil.copyfile(qualified_artifact, Path('/artifact-output', qualified_artifact.name))

    return 0


if __name__ == '__main__':
    raise SystemExit(contracts() if sys.argv[1] == 'contracts' else main())
