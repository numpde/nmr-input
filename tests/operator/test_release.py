"""Release policy binds public artifacts to installed qualification evidence."""

import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from infrastructure import release


class PublicationTests(unittest.TestCase):
    def prepared_candidate(self, checkout: Path) -> Path:
        (checkout / 'pyproject.toml').write_text('[project]\n'
            'version="0.1.0"\n')

        (checkout / 'compose').mkdir()
        (checkout / 'compose/images.yaml').write_text('services: {}\n')
        (checkout / 'notes').mkdir()
        (checkout / 'notes/001_release_v0.1.0.md').write_text('Initial release.\n')
        (checkout / 'builds/package').mkdir(parents=True)
        (checkout / 'builds/package/wheelhouse.lock').write_bytes(b'complete environment')
        (checkout / 'builds/package/contracts-wheelhouse.lock').write_bytes(b'complete light environment')
        prepared_candidate = checkout / 'candidate'
        candidate_assets = prepared_candidate / 'artifacts'

        candidate_assets.mkdir(parents=True)
        wheel = candidate_assets / 'nmr_input-0.1.0-py3-none-any.whl'

        with zipfile.ZipFile(wheel, 'w') as wheel_archive:
            wheel_archive.writestr('nmr_input-0.1.0.dist-info/METADATA', b'Name: nmr-input')

        sdist = candidate_assets / 'nmr_input-0.1.0.tar.gz'

        sdist.write_bytes(b'qualified source archive')
        wheel_metadata = b'Name: nmr-input'

        (candidate_assets / (wheel.name + '.metadata')).write_bytes(wheel_metadata)

        (candidate_assets / 'nmr_input-0.1.0-simple.html').write_bytes(
            release.listing_bytes(
                qualified_wheel=wheel,
                package_version='0.1.0',
                repository_slug='owner/nmr-input',
                wheel_metadata=wheel_metadata,
            )
        )

        (candidate_assets / 'qualification.lock').write_bytes(b'complete environment')
        (candidate_assets / 'contracts.lock').write_bytes(b'complete light environment')

        (candidate_assets / 'release.json').write_text(
            json.dumps(
                {
                    'version': '0.1.0',
                    'release': True,
                    'source_revision': 'a' * 40,
                    'repository': 'owner/nmr-input',
                    'runtime': 'services: {}\n',
                }
            )
        )

        (prepared_candidate / 'release-notes.md').write_text('Initial release.\n')

        (prepared_candidate / 'qualification.log').write_text(
            ''.join(
                f'QUALIFIED_SHA256 {release.digest(qualified_artifact)} {qualified_artifact.name}\n'
                for qualified_artifact in (wheel, sdist)
            )
        )

        (prepared_candidate / 'sha256.json').write_text(
            json.dumps(
                {
                    str(qualified_artifact.relative_to(prepared_candidate)): release.digest(qualified_artifact)
                    for qualified_artifact in prepared_candidate.rglob('*')
                    if qualified_artifact.is_file()
                }
            )
        )

        return prepared_candidate

    def admit(self, *, checkout: Path, prepared_candidate: Path) -> None:
        release.admit_candidate(
            package_source=checkout,
            prepared_outputs=prepared_candidate,
            captured_candidate=checkout / 'captured',
            source_revision='a' * 40,
            release_tag='v0.1.0',
            repository_slug='owner/nmr-input',
        )

    def test_origin_requires_one_nmr_input_push_destination(self) -> None:
        self.assertEqual('owner/nmr-input', release.release_repository('https://github.com/owner/nmr-input.git\n'))

        with self.assertRaises(ValueError):
            release.release_repository(
                'https://github.com/owner/nmr-input.git\n'
                'https://github.com/other/nmr-input.git\n'
            )

    def test_reviewed_candidate_preserves_qualified_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_checkout:
            checkout = Path(temporary_checkout)
            prepared_candidate = self.prepared_candidate(checkout)

            self.admit(checkout=checkout, prepared_candidate=prepared_candidate)

            self.assertEqual(
                (prepared_candidate / 'artifacts/qualification.lock').read_bytes(),
                (checkout / 'captured/artifacts/qualification.lock').read_bytes(),
            )

    def test_changed_wheel_cannot_be_requalified_by_editing_inventory(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_checkout:
            checkout = Path(temporary_checkout)
            prepared_candidate = self.prepared_candidate(checkout)
            wheel = prepared_candidate / 'artifacts/nmr_input-0.1.0-py3-none-any.whl'

            wheel.write_bytes(b'changed')
            artifact_inventory = json.loads((prepared_candidate / 'sha256.json').read_text())
            artifact_inventory['artifacts/' + wheel.name] = release.digest(wheel)

            (prepared_candidate / 'sha256.json').write_text(json.dumps(artifact_inventory))

            with self.assertRaisesRegex(ValueError, 'bytes recorded during qualification'):
                self.admit(checkout=checkout, prepared_candidate=prepared_candidate)

    def test_existing_release_is_never_replaced(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_checkout:
            remote_observations = Path(temporary_checkout)

            (remote_observations / 'releases.json').write_text('[[{"tag_name":"v0.1.0"}]]')
            (remote_observations / 'tags').write_text('')

            with self.assertRaisesRegex(ValueError, 'never replaced'):
                release.admit_remote(
                    release_inventory=remote_observations / 'releases.json',
                    remote_tags=remote_observations / 'tags',
                    release_tag='v0.1.0',
                )

    def test_failed_draft_readback_cannot_publish(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_checkout:
            checkout = Path(temporary_checkout)
            prepared_candidate = self.prepared_candidate(checkout)

            (prepared_candidate / 'downloaded').mkdir()
            (prepared_candidate / 'downloaded/wrong').write_bytes(b'wrong')

            with self.assertRaisesRegex(ValueError, 'draft differs'):
                release.verify_download(prepared_candidate)
