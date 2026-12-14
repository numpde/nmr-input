"""Release policy binds public artifacts to installed qualification evidence."""

import json
from pathlib import Path
import tempfile
import unittest
from contextlib import nullcontext
from unittest.mock import patch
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
        (checkout / 'builds/package/minimum-wheelhouse.lock').write_bytes(b'complete minimum environment')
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
        (candidate_assets / 'minimum.lock').write_bytes(b'complete minimum environment')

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

    def test_qualification_refuses_unmatched_or_unsuccessful_runtime_sources_before_sealing(self) -> None:
        for (minimum_outcome, minimum_source) in (('failure', 'a' * 64), ('success', 'b' * 64)):
            with self.subTest(minimum_outcome=minimum_outcome), tempfile.TemporaryDirectory() as temporary_run:
                operation_run = Path(temporary_run)
                outputs = operation_run / 'outputs'

                outputs.mkdir()
                (operation_run / 'inputs').mkdir()
                (outputs / 'request.json').write_text('{}')
                (operation_run / 'tests.json').write_text(json.dumps({'source_sha256': 'a' * 64}))

                (operation_run / 'inputs/minimum-runtime.json').write_text(
                    json.dumps({'outcome': minimum_outcome, 'source_sha256': minimum_source})
                )

                with self.assertRaisesRegex(ValueError, 'identical captured source bytes'):
                    release.qualify(
                        package_source=operation_run,
                        release_outputs=outputs,
                        qualification_log=outputs / 'raw.log'
                    )

                self.assertFalse((outputs / 'qualification.log').exists())
                self.assertFalse((outputs / 'sha256.json').exists())

    def test_minimum_runtime_proof_cannot_read_outside_its_retained_logs(self) -> None:
        for worker_log in ('../private', '/private', 'logs/../private', 'inputs/private'):
            with self.subTest(worker_log=worker_log), tempfile.TemporaryDirectory() as temporary_run:
                operation_run = Path(temporary_run)
                receipt = operation_run / 'tests.json'

                receipt.write_text('{}')

                with (
                    patch.object(
                        release,
                        'selected_output',
                        return_value=nullcontext((receipt, {'workers': [{'logs': worker_log}]})),
                    ),
                    self.assertRaisesRegex(ValueError, 'retained logs directory'),
                ):
                    release.capture_minimum_runtime(
                        repository_root=operation_run,
                        operation_run=operation_run,
                        engine_endpoint='unix:///fixture.sock',
                    )

                self.assertFalse((operation_run / 'inputs/minimum-runtime.log').exists())

    def test_reviewed_candidate_preserves_qualified_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_checkout:
            checkout = Path(temporary_checkout)
            prepared_candidate = self.prepared_candidate(checkout)

            (checkout / 'inputs').mkdir()
            minimum_image = 'sha256:' + 'c' * 64
            source_sha256 = 'a' * 64

            (checkout / 'inputs/minimum-runtime.json').write_text(
                json.dumps({'outcome': 'success', 'source_sha256': source_sha256, 'image': minimum_image})
            )

            (checkout / 'tests.json').write_text(json.dumps({'source_sha256': source_sha256}))

            (prepared_candidate / 'request.json').write_bytes(
                (prepared_candidate / 'artifacts/release.json').read_bytes()
            )

            qualification_log = checkout / 'raw-qualification.log'

            qualification_log.write_bytes((prepared_candidate / 'qualification.log').read_bytes())
            (prepared_candidate / 'sha256.json').unlink()

            release.qualify(
                package_source=checkout,
                release_outputs=prepared_candidate,
                qualification_log=qualification_log
            )

            self.admit(checkout=checkout, prepared_candidate=prepared_candidate)

            qualified_record = json.loads((checkout / 'captured/artifacts/release.json').read_text())

            self.assertEqual(source_sha256, qualified_record['source_sha256'])
            self.assertEqual(minimum_image, qualified_record['minimum_image'])

            self.assertEqual(
                (checkout / 'builds/package/minimum-wheelhouse.lock').read_bytes(),
                (checkout / 'captured/artifacts/minimum.lock').read_bytes(),
            )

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
