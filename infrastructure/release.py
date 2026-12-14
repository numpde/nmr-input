"""Admit nmr-input release artifacts; the shared shell owner runs all commands."""

import hashlib
import html
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sys
import tempfile
import tomllib
import zipfile

from acquisition_tool.context import open_regular_file
from hub.artifacts import copy_input
from hub.work import selected_output


def digest(release_artifact: Path) -> str:
    with open_regular_file(release_artifact) as artifact_stream:
        return hashlib.file_digest(artifact_stream, 'sha256').hexdigest()


def release_repository(push_urls: str) -> str:
    repository_match = re.fullmatch(
        r'(?:https://github.com/|git@github.com:)([A-Za-z0-9_.-]+/nmr-input)(?:\.git)?',
        push_urls.strip()
    )

    if repository_match is None:
        raise ValueError('The origin push URL must identify one GitHub nmr-input repository.')

    return repository_match[1]


def listing_bytes(*, qualified_wheel: Path, package_version: str, repository_slug: str, wheel_metadata: bytes) -> bytes:
    release_url = f'https://github.com/{repository_slug}/releases/download/v{package_version}/{qualified_wheel.name}'

    return (
        f'<!doctype html>\n'
        f'<a href="{html.escape(release_url)}#sha256={digest(qualified_wheel)}" '
        f'data-core-metadata="sha256={hashlib.sha256(wheel_metadata).hexdigest()}">{qualified_wheel.name}</a>\n'
    ).encode()


def validate_intent(*, package_source: Path, release_tag: str) -> tuple[str, bytes | None]:
    package_version = tomllib.loads((package_source / 'pyproject.toml').read_text())['project']['version']

    if (
        (release_tag) and
        (
            (release_tag != f'v{package_version}') or
            (re.fullmatch(r'v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)', release_tag) is None)
        )
    ):
        raise ValueError(f'TAG must match the package version: v{package_version}.')

    release_notes = None

    if release_tag:
        authored_notes = list((package_source / 'notes').glob(f'[0-9][0-9][0-9]_release_{release_tag}.md'))

        if len(authored_notes) != 1:
            raise ValueError(f'Commit one authored notes/NNN_release_{release_tag}.md before preparing this release.')

        release_notes = authored_notes[0].read_bytes()

    return (package_version, release_notes)


def prepare(
    *,
    package_source: Path,
    release_outputs: Path,
    source_revision: str,
    release_tag: str,
    repository_slug: str,
    source_dirty: bool,
    contracts_image: str,
) -> None:
    (package_version, release_notes) = validate_intent(package_source=package_source, release_tag=release_tag)

    release_request = {
        'version': package_version,
        'source_revision': source_revision,
        'release': bool(release_tag),
        'repository': repository_slug,
        'source_dirty': source_dirty,
        'contracts_image': contracts_image,
        'runtime': (package_source / 'compose/images.yaml').read_text(),
    }

    if release_notes is not None:
        (release_outputs / 'release-notes.md').write_bytes(release_notes)

    (release_outputs / 'request.json').write_text(json.dumps(release_request, indent=2) + '\n')


def capture_artifacts(*, release_outputs: Path, artifact_source: Path) -> None:
    """Retain regular artifact bytes from the retired producer's explicit file grant."""
    release_request = json.loads((release_outputs / 'request.json').read_text())
    package_version = release_request['version']
    qualified_artifacts = release_outputs / 'artifacts'

    qualified_artifacts.mkdir()
    expected_artifact_names = {f'nmr_input-{package_version}-py3-none-any.whl', f'nmr_input-{package_version}.tar.gz'}

    observed_artifact_names = {artifact_path.name for artifact_path in artifact_source.iterdir()}

    if not (observed_artifact_names == expected_artifact_names):
        raise ValueError(
            f'Cannot capture nmr-input {package_version} artifacts: '
            f'expected {sorted(expected_artifact_names)!r}; received {sorted(observed_artifact_names)!r}.'
        )

    for artifact_name in sorted(expected_artifact_names):
        copy_input(input_path=artifact_source / artifact_name, captured_path=qualified_artifacts / artifact_name)

    # The producer has retired and the admitted copies own these exact bytes.
    for artifact_name in sorted(expected_artifact_names):
        (artifact_source / artifact_name).unlink()

    artifact_source.rmdir()


def capture_minimum_runtime(*, repository_root: Path, operation_run: Path, engine_endpoint: str) -> None:
    """Retain the successful minimum-runtime proof while its logs are protected."""

    with selected_output(repository_root, 'test', engine_endpoint, 'minimum/source-access') as (result_path, facts):
        worker_log = PurePosixPath(facts['workers'][-1]['logs'])

        if worker_log.is_absolute() or ('..' in worker_log.parts) or (worker_log.parts[:1] != ('logs',)):
            raise ValueError(f'Cannot capture minimum-runtime proof: {worker_log=} must stay inside the retained logs directory.')

        copy_input(input_path=result_path, captured_path=operation_run / 'inputs/minimum-runtime.json')

        copy_input(
            input_path=result_path.parent / worker_log / 'stderr.log',
            captured_path=operation_run / 'inputs/minimum-runtime.log',
        )


def qualify(*, package_source: Path, release_outputs: Path, qualification_log: Path) -> None:
    release_request = json.loads((release_outputs / 'request.json').read_text())
    operation_run = release_outputs.parent
    minimum_runtime = json.loads((operation_run / 'inputs/minimum-runtime.json').read_text())
    package_runtime = json.loads((operation_run / 'tests.json').read_text())
    minimum_outcome = minimum_runtime['outcome']
    minimum_source_sha256 = minimum_runtime['source_sha256']
    package_source_sha256 = package_runtime['source_sha256']

    if (minimum_outcome != 'success') or (minimum_source_sha256 != package_source_sha256):
        raise ValueError(
            f'Cannot qualify different or unsuccessful source views: {minimum_outcome=}, '
            f'{minimum_source_sha256=}, {package_source_sha256=}. '
            f'Both runtime checks must succeed on identical captured source bytes.'
        )

    release_request['source_sha256'] = package_source_sha256
    release_request['minimum_image'] = minimum_runtime['image']
    package_version = release_request['version']
    qualified_artifacts = release_outputs / 'artifacts'

    shutil.copyfile(qualification_log, release_outputs / 'qualification.log')
    qualified_wheel = qualified_artifacts / f'nmr_input-{package_version}-py3-none-any.whl'

    with zipfile.ZipFile(qualified_wheel) as wheel_archive:
        wheel_metadata = wheel_archive.read(f'nmr_input-{package_version}.dist-info/METADATA')

    (qualified_artifacts / (qualified_wheel.name + '.metadata')).write_bytes(wheel_metadata)
    shutil.copyfile(package_source / 'builds/package/wheelhouse.lock', qualified_artifacts / 'qualification.lock')
    shutil.copyfile(package_source / 'builds/package/contracts-wheelhouse.lock', qualified_artifacts / 'contracts.lock')
    shutil.copyfile(package_source / 'builds/package/minimum-wheelhouse.lock', qualified_artifacts / 'minimum.lock')

    if release_request['release']:
        (qualified_artifacts / f'nmr_input-{package_version}-simple.html').write_bytes(
            listing_bytes(
                qualified_wheel=qualified_wheel,
                package_version=package_version,
                repository_slug=release_request['repository'],
                wheel_metadata=wheel_metadata,
            )
        )

    (qualified_artifacts / 'release.json').write_text(json.dumps(release_request, indent=2) + '\n')

    artifact_inventory = {
        str(release_artifact.relative_to(release_outputs)): digest(release_artifact)
        for release_artifact in sorted(release_outputs.rglob('*'))
        if release_artifact.is_file() and (release_artifact.name != 'request.json')
    }

    (release_outputs / 'sha256.json').write_text(json.dumps(artifact_inventory, indent=2) + '\n')


def admit_candidate(
    *,
    package_source: Path,
    prepared_outputs: Path,
    captured_candidate: Path,
    source_revision: str,
    release_tag: str,
    repository_slug: str,
) -> None:
    package_version = tomllib.loads((package_source / 'pyproject.toml').read_text())['project']['version']

    if release_tag != f'v{package_version}':
        raise ValueError(f'TAG must match the package version: v{package_version}.')

    artifact_inventory = json.loads((prepared_outputs / 'sha256.json').read_text())

    expected_asset_names = {
        f'nmr_input-{package_version}-py3-none-any.whl',
        f'nmr_input-{package_version}.tar.gz',
        f'nmr_input-{package_version}-py3-none-any.whl.metadata',
        f'nmr_input-{package_version}-simple.html',
        'qualification.lock',
        'contracts.lock',
        'minimum.lock',
        'release.json',
    }

    if set(artifact_inventory) != (
        {
            f'artifacts/{artifact_name}'
            for artifact_name in expected_asset_names
        }
        | {'qualification.log', 'release-notes.md'}
    ):
        raise ValueError('Prepared release has an incomplete or unexpected file inventory.')

    for (relative_name, expected_digest) in artifact_inventory.items():
        admitted_artifact = prepared_outputs / relative_name
        captured_artifact = captured_candidate / relative_name

        copy_input(input_path=admitted_artifact, captured_path=captured_artifact)

        if digest(captured_artifact) != expected_digest:
            raise ValueError(f'Prepared artifact changed: {relative_name}; prepare a new candidate.')

    qualification_receipts = {
        artifact_name: artifact_checksum
        for (artifact_checksum, artifact_name) in re.findall(
            r'^QUALIFIED_SHA256 ([0-9a-f]{64}) (\S+)$',
            (captured_candidate / 'qualification.log').read_text(),
            re.MULTILINE,
        )
    }

    for artifact_name in (f'nmr_input-{package_version}-py3-none-any.whl', f'nmr_input-{package_version}.tar.gz'):
        if qualification_receipts.get(artifact_name) != digest(captured_candidate / 'artifacts' / artifact_name):
            raise ValueError(f'{artifact_name} differs from the bytes recorded during qualification.')

    release_request = json.loads((captured_candidate / 'artifacts/release.json').read_text())

    if (
        release_request.get('source_revision'),
        release_request.get('release'),
        release_request.get('version'),
        release_request.get('repository'),
    ) != (
        source_revision,
        True,
        package_version,
        repository_slug,
    ):
        raise ValueError('Candidate does not describe a qualified release of the current commit and repository.')

    if release_request.get('runtime') != (package_source / 'compose/images.yaml').read_text():
        raise ValueError('Candidate environment differs from the committed declaration.')

    if (captured_candidate / 'artifacts/qualification.lock').read_bytes() != (
        package_source / 'builds/package/wheelhouse.lock'
    ).read_bytes():
        raise ValueError('Candidate environment lock differs from the committed selection.')

    if (captured_candidate / 'artifacts/contracts.lock').read_bytes() != (
        package_source / 'builds/package/contracts-wheelhouse.lock'
    ).read_bytes():
        raise ValueError('Candidate lightweight contract lock differs from the committed selection.')

    if (captured_candidate / 'artifacts/minimum.lock').read_bytes() != (
        package_source / 'builds/package/minimum-wheelhouse.lock'
    ).read_bytes():
        raise ValueError('Candidate minimum-runtime lock differs from the committed selection.')

    qualified_wheel = captured_candidate / 'artifacts' / f'nmr_input-{package_version}-py3-none-any.whl'

    with zipfile.ZipFile(qualified_wheel) as wheel_archive:
        wheel_metadata = wheel_archive.read(f'nmr_input-{package_version}.dist-info/METADATA')

    if (
        ((captured_candidate / 'artifacts' / (qualified_wheel.name + '.metadata')).read_bytes() != wheel_metadata) or
        (
            (captured_candidate / 'artifacts' / f'nmr_input-{package_version}-simple.html').read_bytes()
            != listing_bytes(
                qualified_wheel=qualified_wheel,
                package_version=package_version,
                repository_slug=repository_slug,
                wheel_metadata=wheel_metadata,
            )
        )
    ):
        raise ValueError('Release index differs from the qualified wheel metadata.')

    authored_notes = list((package_source / 'notes').glob(f'[0-9][0-9][0-9]_release_{release_tag}.md'))

    if (
        (len(authored_notes) != 1) or
        (
            authored_notes[0].read_bytes() != (captured_candidate / 'release-notes.md').read_bytes()
        )
    ):
        raise ValueError('Prepared release notes differ from the committed authored note.')


def admit_remote(
    *,
    release_inventory: Path,
    remote_tags: Path,
    release_tag: str,
    source_revision: str,
    captured_candidate: Path,
) -> str:
    release_pages = json.loads(release_inventory.read_text())

    matching_releases = [
        published_release
        for release_page in release_pages
        for published_release in release_page
        if published_release['tag_name'] == release_tag
    ]

    observed_tag = remote_tags.read_text().strip()

    if matching_releases:
        (published_release,) = matching_releases

        if published_release['draft']:
            raise ValueError(f'Cannot resume {release_tag=}: its draft must be inspected. Existing assets are never replaced.')

        if observed_tag != f'{source_revision}\trefs/tags/{release_tag}':
            raise ValueError(f'Cannot repair the listing for {release_tag=}: its remote tag must identify {source_revision=}.')

        if (
            (published_release['name'] != f'nmr-input {release_tag.removeprefix("v")}') or
            (
                published_release['body'] != (captured_candidate / 'release-notes.md').read_text()
            )
        ):
            raise ValueError(f'Cannot repair the listing for {release_tag=}: published metadata differs from the reviewed candidate.')

        return 'published'

    if observed_tag:
        raise ValueError(f'Remote tag {release_tag} already exists; inspect it before publishing.')

    return 'new'


def project_listing(*, captured_candidate: Path, package_source: Path) -> None:
    """Replace the local index only after its complete bytes are written."""
    version = json.loads((captured_candidate / 'artifacts/release.json').read_text())['version']
    listing = package_source / 'simple/nmr-input.html'

    listing.parent.mkdir(parents=True, exist_ok=True)
    (descriptor, temporary_name) = tempfile.mkstemp(prefix='.nmr-input.', dir=listing.parent)
    temporary = Path(temporary_name)

    try:
        with (
            os.fdopen(descriptor, 'wb') as output,
            open_regular_file(
                captured_candidate / f'artifacts/nmr_input-{version}-simple.html',
            ) as source,
        ):
            shutil.copyfileobj(source, output)
            os.fchmod(output.fileno(), 0o644)

        temporary.replace(listing)
    finally:
        temporary.unlink(missing_ok=True)


def verify_download(captured_candidate: Path) -> None:
    upload_assets = list((captured_candidate / 'artifacts').iterdir()) + [captured_candidate / 'qualification.log']
    downloaded_assets = captured_candidate / 'downloaded'

    if (
        (
            {
                release_artifact.name
                for release_artifact in downloaded_assets.iterdir()
            }
            != {
                release_artifact.name
                for release_artifact in upload_assets
            }
        ) or
        any(
            (digest(downloaded_assets / release_artifact.name) != digest(release_artifact))
            for release_artifact in upload_assets
        )
    ):
        raise ValueError('Downloaded release assets differ from the qualified files; retained evidence requires inspection.')


def main(phase_arguments: list[str]) -> None:
    match phase_arguments:
        case ['intent', package_source, release_tag]:
            validate_intent(package_source=Path(package_source), release_tag=release_tag)
        case ['repository', push_urls]:
            print(release_repository(Path(push_urls).read_text()))
        case [
            'prepare',
            package_source,
            release_outputs,
            source_revision,
            release_tag,
            repository_slug,
            source_status,
            contracts_image,
        ]:
            prepare(
                package_source=Path(package_source),
                release_outputs=Path(release_outputs),
                source_revision=source_revision,
                release_tag=release_tag,
                repository_slug=repository_slug,
                source_dirty=bool(Path(source_status).read_bytes()),
                contracts_image=contracts_image,
            )
        case ['capture', release_outputs, artifact_source]:
            capture_artifacts(release_outputs=Path(release_outputs), artifact_source=Path(artifact_source))
        case ['minimum', repository_root, operation_run, engine_endpoint]:
            capture_minimum_runtime(
                repository_root=Path(repository_root),
                operation_run=Path(operation_run),
                engine_endpoint=engine_endpoint,
            )
        case ['qualify', package_source, release_outputs, qualification_log]:
            qualify(
                package_source=Path(package_source),
                release_outputs=Path(release_outputs),
                qualification_log=Path(qualification_log),
            )
        case [
            'admit',
            package_source,
            prepared_outputs,
            captured_candidate,
            source_revision,
            release_tag,
            repository_slug,
        ]:
            admit_candidate(
                package_source=Path(package_source),
                prepared_outputs=Path(prepared_outputs),
                captured_candidate=Path(captured_candidate),
                source_revision=source_revision,
                release_tag=release_tag,
                repository_slug=repository_slug,
            )
        case ['remote', release_inventory, remote_tags, release_tag, source_revision, captured_candidate]:
            state = admit_remote(
                release_inventory=Path(release_inventory),
                remote_tags=Path(remote_tags),
                release_tag=release_tag,
                source_revision=source_revision,
                captured_candidate=Path(captured_candidate),
            )

            print(state)
        case ['download', captured_candidate]:
            verify_download(Path(captured_candidate))
        case ['listing', captured_candidate, package_source]:
            project_listing(captured_candidate=Path(captured_candidate), package_source=Path(package_source))
        case _:
            raise ValueError('Choose one complete nmr-input release admission phase.')


if __name__ == '__main__':
    main(sys.argv[1:])
