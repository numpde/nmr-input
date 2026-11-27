"""Run package tests offline with read-only inputs and container-local installation."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import tomllib

from infrastructure.operator import InputError, ask, choose, explicit

ROOT = Path(__file__).resolve().parents[1]


def environment():
    return {name: os.environ[name] for name in ('PATH', 'HOME', 'LANG', 'XDG_RUNTIME_DIR')
            if name in os.environ}


def command(arguments, *, timeout=30, capture=True):
    return subprocess.run(arguments, env=environment(), check=True, text=True,
                          capture_output=capture, timeout=timeout)


def docker_endpoint():
    """Use one selected context's local endpoint for the whole operation."""
    context = explicit('DOCKER_CONTEXT')
    if context is None:
        # Open the terminal before enumeration so unattended failure needs no Docker.
        # ask() owns the actual prompt; checking availability does not consume input.
        try:
            with open('/dev/tty'):
                pass
        except OSError as error:
            raise InputError('Supply DOCKER_CONTEXT=<name>; no terminal is available.') from error
        rows = command(['docker', 'context', 'ls', '--format', '{{json .}}']).stdout.splitlines()
        choices = []
        for row in rows:
            try:
                record = json.loads(row)
            except ValueError as error:
                raise InputError('Docker returned an invalid context inventory.') from error
            if not isinstance(record, dict) or not all(isinstance(record.get(key), str) for key in ('Name', 'DockerEndpoint')):
                raise InputError('Docker context inventory is missing a name or endpoint.')
            if record['DockerEndpoint'].startswith('unix:///'):
                choices.append((record['Name'], record['DockerEndpoint']))
        if not choices:
            raise InputError('Docker lists no local Unix-socket contexts. Configure one before running tests.')
        context = ask('DOCKER_CONTEXT', choices=choices)
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}', context):
        raise InputError('DOCKER_CONTEXT must name one Docker context.')
    endpoint = command(['docker', 'context', 'inspect', context,
                        '--format', '{{.Endpoints.docker.Host}}']).stdout.strip()
    if not endpoint.startswith('unix:///') or not endpoint.isprintable():
        raise InputError(f'Docker context {context!r} must use a local Unix socket.')
    print(f'Using Docker context {context} ({endpoint})', file=sys.stderr)
    return endpoint


def mount(source, destination):
    if ',' in str(source):
        raise InputError(f'Cannot bind {source!s}: Docker mount paths cannot contain commas.')
    return ['--mount', f'type=bind,src={source},dst={destination},readonly']


def main():
    config = tomllib.loads((ROOT / 'builds/test/runtime.toml').read_text())
    endpoint = docker_endpoint()
    pool = Path(choose('WHEELHOUSE')).expanduser().resolve(strict=True)
    if not pool.is_dir():
        raise InputError(f'WHEELHOUSE={str(pool)!r} must be a directory.')
    tool = pool / config['wheelhouse']['name']
    if not tool.is_file():
        raise InputError(f'Missing {tool}. Acquire the pinned tool from {config["wheelhouse"]["url"]}.')
    with tool.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != config['wheelhouse']['sha256']:
            raise InputError(f'Wheelhouse checksum differs from builds/test/runtime.toml: {tool}.')

    scratch = ROOT / 'tmp/test'
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='run-', dir=scratch) as directory:
        client = Path(directory)
        (client / 'config.json').write_text('{}\n')
        docker = ['docker', '--config', str(client), '--host', endpoint]
        security = json.loads(command([*docker, 'info', '--format', '{{json .SecurityOptions}}']).stdout)
        if 'name=rootless' not in security:
            raise InputError('Package tests require a local rootless Docker engine.')
        command([*docker, 'image', 'inspect', config['image']])
        args = ['--pull', 'never', '--network', 'none', '--read-only',
                '--user', '65532:65532', '--cap-drop', 'ALL',
                '--security-opt', 'no-new-privileges:true', '--pids-limit', '128',
                '--cpus', '2', '--memory', '2g', '--memory-swap', '2g',
                '--tmpfs', '/tmp:rw,exec,nosuid,nodev,size=1g,mode=1777',
                '--env', 'PYTHONDONTWRITEBYTECODE=1', '--env', 'HOME=/tmp',
                '--env', 'OPENBLAS_NUM_THREADS=1', '--workdir', '/work']
        for source, destination in [
            (ROOT / 'src', '/work/src'), (ROOT / 'tests', '/work/tests'),
            (ROOT / 'pyproject.toml', '/work/pyproject.toml'),
            (ROOT / 'containers/test/run.py', '/run_tests.py'),
            (ROOT / 'builds/test/wheelhouse.lock', '/wheelhouse.lock'),
            (tool, '/wheelhouse.pyz'), (pool, '/wheels'),
        ]:
            args += mount(source, destination)
        args += ['--entrypoint', 'python', config['image'], '-B', '/run_tests.py']
        return run_container(docker, args, client)


def run_container(docker, args, client):
    """Retire this invocation's container, including interrupted creation."""
    name = 'nmr-input-test-' + client.name
    owner = 'org.nmr-input.test-run=' + client.name
    cidfile = client / 'container-id'
    create = [*docker, 'create', '--name', name, '--label', owner,
              '--cidfile', str(cidfile), *args]
    try:
        command(create)
        identifier = cidfile.read_text().strip()
        command([*docker, 'start', '--attach', identifier], timeout=300, capture=False)
        return int(command([*docker, 'inspect', '--format', '{{.State.ExitCode}}', identifier]).stdout)
    finally:
        primary = sys.exception()
        try:
            if cidfile.exists():
                identifiers = [cidfile.read_text().strip()]
            else:
                # Creation may have reached the daemon before the client was interrupted.
                identifiers = command([
                    *docker, 'container', 'ls', '--all', '--no-trunc',
                    '--filter', f'name=^/{name}$', '--filter', f'label={owner}',
                    '--format', '{{.ID}}',
                ]).stdout.splitlines()
            for identifier in identifiers:
                if not re.fullmatch(r'[0-9a-f]{64}', identifier):
                    raise InputError(f'Cannot retire {name}: Docker did not return a complete container ID.')
                command([*docker, 'rm', '--force', identifier])
        except (InputError, OSError, subprocess.SubprocessError) as cleanup:
            if primary is None:
                raise
            primary.add_note(f'Container cleanup also failed for {name}: {cleanup}')



if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (InputError, OSError, subprocess.SubprocessError) as error:
        print(f'Package tests failed: {error}', file=sys.stderr)
        for note in getattr(error, '__notes__', ()):
            print(note, file=sys.stderr)
        if isinstance(error, subprocess.CalledProcessError) and error.stderr:
            print(error.stderr.rstrip(), file=sys.stderr)
        raise SystemExit(2)
    except KeyboardInterrupt as error:
        for note in getattr(error, '__notes__', ()):
            print(note, file=sys.stderr)
        print('Package tests cancelled.', file=sys.stderr)
        raise SystemExit(130)
