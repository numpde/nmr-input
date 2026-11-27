"""Prepare immutable release candidates, then publish their verified bytes as a draft."""

import hashlib
import html
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import zipfile

from infrastructure.container import ROOT, command, docker_endpoint, run_package
from infrastructure.operator import InputError, choose, explicit


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def git(*arguments):
    return command(['git', '-C', str(ROOT), *arguments]).stdout.strip()


def clean_revision():
    if git('status', '--porcelain'):
        raise InputError('Release preparation requires committed changes and a clean checkout.')
    return git('rev-parse', 'HEAD')


def empty_output(tag=None):
    automatic = tag is not None and explicit('OUTPUT') is None
    selected = ROOT / 'tmp/release' / tag if automatic else Path(choose('OUTPUT')).expanduser().absolute()
    if automatic:
        if selected != selected.resolve():
            raise InputError('Release output must be a canonical directory without symlinks.')
        selected.mkdir(mode=0o700, parents=True, exist_ok=True)
    output = selected.resolve(strict=True)
    if selected != output or output.stat().st_uid != os.getuid():
        raise InputError('OUTPUT must be a canonical directory owned by the caller, without symlinks.')
    if not output.is_dir() or any(output.iterdir()):
        raise InputError(f'OUTPUT={output} must be an existing empty directory; previous runs are preserved.')
    return output


def tag_for(version):
    guidance = None
    if explicit('TAG') is None:
        tags = git('tag', '--list', '--sort=-version:refname').splitlines()
        last = next((tag for tag in tags if re.fullmatch(r'v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)', tag)), None)
        guidance = f'Last release tag (local): {last or "none"}'
    tag = choose('TAG', choices=[('v' + version, 'New release (pyproject.toml)')], guidance=guidance)
    if not re.fullmatch(r'v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)', tag) or tag != 'v' + version:
        raise InputError(f'TAG must match the package version: v{version}.')
    return tag


def repository():
    url = git('remote', 'get-url', '--push', 'origin')
    match = re.fullmatch(r'(?:https://github.com/|git@github.com:)([A-Za-z0-9_.-]+/nmr-input)(?:\.git)?', url)
    if not match:
        raise InputError('The origin push URL must identify a GitHub nmr-input repository.')
    return match[1]


def listing_bytes(wheel, version, repo, metadata):
    url = f'https://github.com/{repo}/releases/download/v{version}/{wheel.name}'
    return (f'<!doctype html>\n<a href="{html.escape(url)}#sha256={digest(wheel)}" '
            f'data-core-metadata="sha256={hashlib.sha256(metadata).hexdigest()}">{wheel.name}</a>\n').encode()


def check_derived(artifacts, version, repo):
    wheel = artifacts / f'nmr_input-{version}-py3-none-any.whl'
    with zipfile.ZipFile(wheel) as archive:
        metadata = archive.read(f'nmr_input-{version}.dist-info/METADATA')
    expected = {
        wheel.name + '.metadata': metadata,
        f'nmr_input-{version}-simple.html': listing_bytes(wheel, version, repo, metadata),
        'qualification.lock': (ROOT / 'builds/package/wheelhouse.lock').read_bytes(),
        'compatibility.lock': (ROOT / 'builds/package-py313/wheelhouse.lock').read_bytes(),
    }
    for name, contents in expected.items():
        if (artifacts / name).read_bytes() != contents:
            raise InputError(f'{name} differs from the qualified wheel or committed build inputs.')


def build(*, release=False):
    version = tomllib.loads((ROOT / 'pyproject.toml').read_text())['project']['version']
    revision = clean_revision() if release else git('rev-parse', 'HEAD')
    tag = tag_for(version) if release else None
    repo = repository() if release else None
    note = None
    if release:
        notes = list((ROOT / 'notes').glob(f'[0-9][0-9][0-9]_release_{tag}.md'))
        if len(notes) != 1:
            raise InputError(f'Commit one authored notes/NNN_release_{tag}.md before preparing this release.')
        note = notes[0].read_bytes()
    output = empty_output(tag)
    print(f'Preparing artifacts in {output}', flush=True)
    endpoint = docker_endpoint()
    pool = Path(choose('WHEELHOUSE')).expanduser().resolve(strict=True)
    scratch_root = ROOT / 'tmp/build'
    scratch_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='run-', dir=scratch_root) as temporary:
        temporary = Path(temporary)
        source = ROOT
        if release:
            snapshot = temporary / 'source.tar'
            command(['git', '-C', str(ROOT), 'archive', '--format=tar', f'--output={snapshot}', revision])
            source = temporary / 'source'
            source.mkdir()
            with tarfile.open(snapshot) as archive:
                archive.extractall(source, filter='data')
        bundle = temporary / 'artifacts.tar'
        with bundle.open('wb') as stream, (output / 'qualification.log').open('wb') as log:
            status = run_package('build', source=source, archive=stream, log=log, endpoint=endpoint, pool=pool)
        if status:
            raise InputError(f'Package qualification failed (exit {status}); see {output / "qualification.log"}.')
        artifacts = output / 'artifacts'
        artifacts.mkdir()
        with tarfile.open(bundle) as archive:
            expected = {f'nmr_input-{version}-py3-none-any.whl', f'nmr_input-{version}.tar.gz'}
            members = archive.getmembers()
            if {item.name for item in members} != expected or len(members) != 2 or not all(item.isfile() for item in members):
                raise InputError('Build returned an unexpected artifact set; qualification log retained.')
            archive.extractall(artifacts, filter='data')
        with (output / 'qualification.log').open('ab') as log:
            status = run_package('qualify', source=source, candidate=artifacts, profile='package-py313',
                                 log=log, endpoint=endpoint, pool=pool)
        if status:
            raise InputError(f'Python 3.13 qualification failed; see {output / "qualification.log"}.')
        wheel = artifacts / f'nmr_input-{version}-py3-none-any.whl'
        with zipfile.ZipFile(wheel) as archive:
            metadata = archive.read(f'nmr_input-{version}.dist-info/METADATA')
        (artifacts / (wheel.name + '.metadata')).write_bytes(metadata)
        shutil.copyfile(ROOT / 'builds/package/wheelhouse.lock', artifacts / 'qualification.lock')
        shutil.copyfile(ROOT / 'builds/package-py313/wheelhouse.lock', artifacts / 'compatibility.lock')
        record = {'version': version, 'source_revision': revision, 'release': release,
                  'runtime': tomllib.loads((ROOT / 'builds/package/runtime.toml').read_text()),
                  'compatibility_runtime': tomllib.loads((ROOT / 'builds/package-py313/runtime.toml').read_text())}
        if release:
            record['repository'] = repo
            (artifacts / f'nmr_input-{version}-simple.html').write_bytes(listing_bytes(wheel, version, repo, metadata))
            (output / 'release-notes.md').write_bytes(note)
            if clean_revision() != revision:
                raise InputError('Source changed during preparation; prepare again from a clean checkout.')
        (artifacts / 'release.json').write_text(json.dumps(record, indent=2) + '\n')
        hashes = {str(path.relative_to(output)): digest(path) for path in sorted(output.rglob('*')) if path.is_file()}
        (output / 'sha256.json').write_text(json.dumps(hashes, indent=2) + '\n')
    print(f'Qualified artifacts: {output}')
    if release:
        print('After reviewing the candidate, publish with:\n  ' + shlex.join([
            'make', 'publish/release', f'TAG={tag}', f'ARTIFACTS={output}']))


def publish():
    prepared = Path(choose('ARTIFACTS')).expanduser().resolve(strict=True)
    revision = clean_revision()
    version = tomllib.loads((ROOT / 'pyproject.toml').read_text())['project']['version']
    tag = tag_for(version)
    repo = repository()
    # Snapshot reviewed files so subsequent uploads cannot observe edits to the candidate.
    with tempfile.TemporaryDirectory(prefix='nmr-input-publish-') as directory:
        snapshot = Path(directory)
        hashes = json.loads((prepared / 'sha256.json').read_text())
        names = {f'nmr_input-{version}-py3-none-any.whl', f'nmr_input-{version}.tar.gz',
                 f'nmr_input-{version}-py3-none-any.whl.metadata',
                 f'nmr_input-{version}-simple.html', 'qualification.lock', 'compatibility.lock', 'release.json'}
        expected_paths = {'artifacts/' + name for name in names} | {'qualification.log', 'release-notes.md'}
        if set(hashes) != expected_paths:
            raise InputError('Prepared release has an incomplete or unexpected file inventory.')
        for name, expected in hashes.items():
            relative = Path(name)
            if relative.is_absolute() or '..' in relative.parts:
                raise InputError(f'Invalid prepared artifact path: {name!r}.')
            source = prepared / relative
            if source.is_symlink() or not source.is_file():
                raise InputError(f'Prepared artifact is missing or is not a regular file: {source}.')
            target = snapshot / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            if digest(target) != expected:
                raise InputError(f'Prepared artifact changed: {name}; prepare a new candidate.')
        receipts = {name: checksum for checksum, name in re.findall(
            r'^QUALIFIED_SHA256 ([0-9a-f]{64}) (\S+)$',
            (snapshot / 'qualification.log').read_text(), re.MULTILINE)}
        for name in (f'nmr_input-{version}-py3-none-any.whl', f'nmr_input-{version}.tar.gz'):
            if receipts.get(name) != digest(snapshot / 'artifacts' / name):
                raise InputError(f'{name} differs from the bytes recorded during qualification.')
        record = json.loads((snapshot / 'artifacts/release.json').read_text())
        if (record.get('source_revision'), record.get('release'), record.get('version'), record.get('repository')) != (revision, True, version, repo):
            raise InputError('Candidate does not describe a qualified release of the current commit and repository.')
        if record.get('runtime') != tomllib.loads((ROOT / 'builds/package/runtime.toml').read_text()):
            raise InputError('Candidate runtime differs from the committed build environment.')
        if record.get('compatibility_runtime') != tomllib.loads((ROOT / 'builds/package-py313/runtime.toml').read_text()):
            raise InputError('Candidate compatibility runtime differs from the committed build environment.')
        check_derived(snapshot / 'artifacts', version, repo)
        notes, = (ROOT / 'notes').glob(f'[0-9][0-9][0-9]_release_{tag}.md')
        if notes.read_bytes() != (snapshot / 'release-notes.md').read_bytes():
            raise InputError('Prepared release notes differ from the committed authored note.')
        # Listing releases propagates authentication/network failures instead of treating them as absence.
        pages = json.loads(command(['gh', 'api', '--paginate', '--slurp', f'repos/{repo}/releases']).stdout)
        existing = [item for page in pages for item in page]
        if any(item['tag_name'] == tag for item in existing):
            raise InputError(f'{repo} already has release {tag}; existing assets are never replaced.')
        if clean_revision() != revision:
            raise InputError('Source changed before publication.')
        remote = f'https://github.com/{repo}.git'
        routed = command(['git', '-C', str(ROOT), '-c', f'remote.nmr-input-release.url={remote}',
                          'remote', 'get-url', '--push', 'nmr-input-release']).stdout.strip()
        if routed != remote:
            raise InputError('Git URL rewrite rules redirect the release tag push; remove the redirect before publishing.')
        if command(['git', '-C', str(ROOT), 'ls-remote', '--tags', remote, f'refs/tags/{tag}']).stdout.strip():
            raise InputError(f'Remote tag {tag} already exists; inspect it before publishing.')
        command(['git', '-C', str(ROOT), 'push', remote, f'{revision}:refs/tags/{tag}'], timeout=120)
        assets = sorted((snapshot / 'artifacts').iterdir()) + [snapshot / 'qualification.log']
        command(['gh', 'release', 'create', tag, '--repo', repo, '--verify-tag', '--draft',
                 '--title', f'nmr-input {version}', '--notes-file', str(snapshot / 'release-notes.md'),
                 *map(str, assets)], timeout=120)
        downloaded = snapshot / 'downloaded'
        command(['gh', 'release', 'download', tag, '--repo', repo, '--dir', str(downloaded)], timeout=120)
        if {path.name for path in downloaded.iterdir()} != {path.name for path in assets} or any(
            digest(downloaded / path.name) != digest(path) for path in assets
        ):
            raise InputError('Uploaded draft differs from the qualified files; the draft is retained for inspection.')
        command(['gh', 'release', 'edit', tag, '--repo', repo, '--draft=false'], timeout=120)
        listing = ROOT / 'simple/nmr-input.html'
        listing.parent.mkdir(exist_ok=True)
        shutil.copyfile(snapshot / f'artifacts/nmr_input-{version}-simple.html', listing)
        print(f'Published {repo} {tag}. Commit the generated simple/nmr-input.html listing.')


if __name__ == '__main__':
    try:
        action = sys.argv[1]
        if action == 'publish':
            publish()
        else:
            build(release=action == 'prepare')
    except (InputError, OSError, ValueError, subprocess.SubprocessError) as error:
        print(f'Cannot {sys.argv[1]} package: {error}', file=sys.stderr)
        if isinstance(error, subprocess.CalledProcessError) and error.stderr:
            print(error.stderr.rstrip(), file=sys.stderr)
        raise SystemExit(2)
