"""Build and qualify installed artifacts offline; emit only the artifact tar on stdout."""

import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import venv
import zipfile


def run(arguments, **kwargs):
    subprocess.run(arguments, check=True, stdout=sys.stderr, **kwargs)


def payload(wheel):
    with zipfile.ZipFile(wheel) as archive:
        return {name: archive.read(name) for name in archive.namelist()
                if not name.endswith('/RECORD')}


def main():
    run([sys.executable, '-S', '/wheelhouse.pyz', 'check', '--lock', '/wheelhouse.lock',
         '--pool', '/wheels', '--requirements', '/tmp/install.txt'])

    venv.create('/tmp/venv', with_pip=True)
    python = '/tmp/venv/bin/python'
    pip = [python, '-m', 'pip', '--isolated', '--disable-pip-version-check']

    run([*pip, 'install', '--no-index', '--no-deps', '--require-hashes',
         '--no-cache-dir', '-r', '/tmp/install.txt'])

    source = Path('/tmp/package')

    source.mkdir()
    shutil.copyfile('/work/pyproject.toml', source / 'pyproject.toml')

    for name in ('README.md', 'LICENSE'):
        if Path('/work', name).exists():
            shutil.copyfile(Path('/work', name), source / name)

    shutil.copytree('/work/src', source / 'src')
    artifacts = Path('/tmp/artifacts')

    artifacts.mkdir()

    if Path('/candidate').exists():
        for path in Path('/candidate').iterdir():
            if path.name.endswith(('.whl', '.tar.gz')):
                shutil.copyfile(path, artifacts / path.name)
    else:
        # Call the pinned backend directly; no dependency resolution or frontend bootstrap.
        run([python, '-c', 'from setuptools.build_meta import build_wheel, build_sdist; '
             'build_wheel("/tmp/artifacts"); build_sdist("/tmp/artifacts")'], cwd=source)

    (wheel,) = artifacts.glob('*.whl')
    (sdist,) = artifacts.glob('*.tar.gz')

    run([*pip, 'install', '--no-index', '--no-deps', str(wheel)])
    run([*pip, 'check'])

    run([python, '-B', '-m', 'unittest', 'discover', '-v',
         '-t', '/work', '-s', '/work/tests', '-p', 'test_*.py'])

    # Lightweight interpreter contracts must work without any scientific installation.
    venv.create('/tmp/contracts', with_pip=True)

    run(['/tmp/contracts/bin/python', '-m', 'pip', '--isolated', 'install',
         '--no-index', '--no-deps', str(wheel)])

    run(['/tmp/contracts/bin/python', '-I', '-c',
         'from nmr_input.operations import INSPECT_SOURCE, decode_source; '
         'from nmr_input.refs import SourceRef; import sys; '
         'assert not {"numpy", "nmrglue", "rdkit"}.intersection(sys.modules)'])

    with tarfile.open(sdist) as archive:
        archive.extractall('/tmp/rebuild', filter='data')

    (rebuilt_source,) = Path('/tmp/rebuild').iterdir()

    Path('/tmp/rebuilt').mkdir()

    run([python, '-c', 'from setuptools.build_meta import build_wheel; '
         'build_wheel("/tmp/rebuilt")'], cwd=rebuilt_source)

    (rebuilt,) = Path('/tmp/rebuilt').glob('*.whl')

    if payload(wheel) != payload(rebuilt):
        raise ValueError('The source archive rebuild differs from the qualified wheel contents.')

    run([*pip, 'install', '--no-index', '--no-deps', '--force-reinstall', str(rebuilt)])

    run([python, '-B', '-m', 'unittest', 'discover', '-v',
         '-t', '/work', '-s', '/work/tests', '-p', 'test_*.py'])

    print('Qualified wheel, lightweight contracts, and source rebuild.', file=sys.stderr)

    for path in sorted(artifacts.iterdir()):
        print(f'QUALIFIED_SHA256 {hashlib.sha256(path.read_bytes()).hexdigest()} {path.name}', file=sys.stderr)

    if sys.argv[1] == 'build':
        with tarfile.open(fileobj=sys.stdout.buffer, mode='w|') as archive:
            for path in sorted(artifacts.iterdir()):
                archive.add(path, arcname=path.name)

    return 0


if __name__ == '__main__':
    raise SystemExit(main())
