"""Install the checked scientific environment and package in disposable tmpfs."""

from pathlib import Path
import shutil
import subprocess
import sys
import venv


def main():
    # Wheels include native libraries, so /tmp must permit execution.
    subprocess.run([
        sys.executable, '-S', '/wheelhouse.pyz', 'check', '--lock', '/wheelhouse.lock',
        '--pool', '/wheels', '--requirements', '/tmp/install.txt',
    ], check=True, stdout=subprocess.DEVNULL)
    venv.create('/tmp/venv', with_pip=True)
    python = '/tmp/venv/bin/python'
    pip = [python, '-m', 'pip', '--isolated', '--disable-pip-version-check']
    subprocess.run([*pip, 'install', '--no-index', '--no-deps', '--require-hashes',
                    '--no-cache-dir', '-r', '/tmp/install.txt'], check=True)
    source = Path('/tmp/package')
    source.mkdir()
    shutil.copyfile('/work/pyproject.toml', source / 'pyproject.toml')
    shutil.copytree('/work/src', source / 'src')
    subprocess.run([*pip, 'install', '--no-index', '--no-deps', '--no-build-isolation',
                    '--no-cache-dir', str(source)], check=True)
    subprocess.run([*pip, 'check'], check=True)
    return subprocess.call([python, '-B', '-m', 'unittest', 'discover', '-v',
                            '-t', '/work', '-s', '/work/tests', '-p', 'test_*.py'])


if __name__ == '__main__':
    raise SystemExit(main())
