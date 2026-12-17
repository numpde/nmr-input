"""Release policy binds public artifacts to installed qualification evidence."""

import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import unittest
from contextlib import nullcontext
from unittest.mock import patch
import zipfile

from hub import work
from infrastructure import release


class PublicationTests(unittest.TestCase):
    def test_host_recipe_modules_import_with_the_pinned_sdk(self) -> None:
        recipe_directory = Path(__file__).resolve().parents[1] / 'infrastructure'

        for recipe_path in sorted(recipe_directory.rglob('*.py')):
            with self.subTest(recipe_path=recipe_path.relative_to(recipe_directory)):
                runpy.run_path(str(recipe_path), run_name='host_recipe_import')

    def test_published_listing_failure_retries_without_remote_writes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_workspace:
            workspace = Path(temporary_workspace)
            checkout = workspace / 'checkout'

            checkout.mkdir()
            candidate = self.prepared_candidate(checkout)
            source_root = Path(__file__).resolve().parents[1]

            for relative in ('infrastructure/release.py', 'make/release.sh'):
                destination = checkout / relative

                destination.parent.mkdir(exist_ok=True)
                shutil.copyfile(source_root / relative, destination)

            (checkout / '.gitignore').write_text('candidate/\n'
                'tmp/\n'
                'simple/\n')

            hub_root = Path(work.__file__).resolve().parents[1]

            (checkout / 'hub').mkdir()
            shutil.copyfile(source_root / 'hub/release.json', checkout / 'hub/release.json')

            # Do not inherit credentials, URL rewrites or signing settings.
            isolated = {'HOME': str(workspace), 'PATH': os.environ['PATH'], 'GIT_CONFIG_NOSYSTEM': '1'}

            def git(*arguments):
                return (
                    subprocess
                    .check_output(
                        ['git', '-C', str(checkout), *arguments],
                        env=isolated,
                        text=True,
                        stderr=subprocess.PIPE
                    )
                    .strip()
                )

            git('init', '--initial-branch=main')
            git('config', 'user.name', 'Publication fixture')
            git('config', 'user.email', 'fixture@example.invalid')
            git('remote', 'add', 'origin', 'https://github.com/owner/nmr-input.git')
            git_remote = workspace / 'git-remote'

            git('init', '--bare', str(git_remote))
            git('config', f'url.{git_remote.as_uri()}.insteadOf', 'https://github.com/owner/nmr-input.git')
            git('add', '.')
            git('commit', '-m', 'Qualify fixture source')
            revision = git('rev-parse', 'HEAD')
            candidate_record = candidate / 'artifacts/release.json'

            candidate_record.write_text(
                json.dumps(json.loads(candidate_record.read_text()) | {'source_revision': revision})
            )

            (candidate / 'sha256.json').write_text(
                json.dumps(
                    {
                        str(path.relative_to(candidate)): release.digest(path)
                        for path in candidate.rglob('*')
                        if path.is_file() and (path.name != 'sha256.json')
                    }
                )
            )

            remote = workspace / 'github'

            remote.mkdir()
            commands = workspace / 'bin'

            commands.mkdir()
            (commands / 'gh').symlink_to(Path(__file__).parent / 'fixtures/github_cli.py')
            (commands / 'git').symlink_to(Path(__file__).parent / 'fixtures/github_cli.py')

            environment = isolated | {
                'PATH': os.pathsep.join((str(commands), os.environ['PATH'])),
                'HUB_RELEASE_ROOT': str(hub_root),
                'HUB_RELEASE_PIN': (checkout / 'hub/release.json').read_text(),
                'HUB_CHECKOUT_ROOT': str(checkout),
                'REPRO_TAG': 'v0.1.0',
                'PUBLICATION_TEST_REMOTE': str(remote),
                'PUBLICATION_TEST_GIT': shutil.which('git'),
            }
            for tool in ('git', 'gh'):
                self.assertEqual(str(commands / tool), shutil.which(tool, path=environment['PATH']))

            def publish():
                return subprocess.run(
                    ['bash', str(checkout / 'make/release.sh'), 'publish', '', '', str(candidate)],
                    cwd=checkout,
                    env=environment,
                    capture_output=True,
                    text=True,
                    timeout=60,
                    check=False,
                )

            listing = checkout / 'simple/nmr-input.html'

            listing.mkdir(parents=True)
            failed = publish()

            self.assertEqual(2, failed.returncode, failed.stderr)
            self.assertIn('is public', failed.stderr)
            self.assertIn(f'ARTIFACTS={candidate}', failed.stderr)
            self.assertFalse(json.loads((remote / 'release.json').read_text())['draft'])
            self.assertTrue(listing.is_dir())
            self.assertEqual([], list(checkout.glob('tmp/*_package-publish.in-progress')))
            listing.rmdir()
            (remote / 'calls.jsonl').write_text('')
            resumed = publish()

            self.assertEqual(0, resumed.returncode, resumed.stderr)
            self.assertEqual((candidate / 'artifacts/nmr_input-0.1.0-simple.html').read_bytes(), listing.read_bytes())
            calls = [json.loads(line) for line in (remote / 'calls.jsonl').read_text().splitlines()]

            self.assertTrue(
                all(
                    (((call[0] == 'api') and ('--method' not in call)) or (call[:2] == ['release', 'download']))
                    for call in calls
                ),
                msg=f'{calls=} must contain only release reads',
            )

            listing.write_bytes(b'previous release')
            (remote / 'assets/nmr_input-0.1.0-py3-none-any.whl').write_bytes(b'changed remote wheel')
            (remote / 'calls.jsonl').write_text('')
            refused = publish()

            self.assertNotEqual(0, refused.returncode, refused.stderr)
            self.assertIn('release assets differ', refused.stderr)
            self.assertEqual(b'previous release', listing.read_bytes())
            calls = [json.loads(line) for line in (remote / 'calls.jsonl').read_text().splitlines()]

            self.assertTrue(
                all(
                    (((call[0] == 'api') and ('--method' not in call)) or (call[:2] == ['release', 'download']))
                    for call in calls
                ),
                msg=f'{calls=} must not replace changed public assets',
            )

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

            (remote_observations / 'releases.json').write_text('[[{"tag_name":"v0.1.0","draft":true}]]')
            (remote_observations / 'tags').write_text('')

            with self.assertRaisesRegex(ValueError, 'never replaced'):
                release.admit_remote(
                    release_inventory=remote_observations / 'releases.json',
                    remote_tags=remote_observations / 'tags',
                    release_tag='v0.1.0',
                    source_revision='a' * 40,
                    captured_candidate=remote_observations,
                )

    def test_published_repair_requires_the_qualified_source_and_release_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_checkout:
            checkout = Path(temporary_checkout)
            candidate = self.prepared_candidate(checkout)

            remote_release = {
                'tag_name': 'v0.1.0',
                'draft': False,
                'name': 'nmr-input 0.1.0',
                'body': 'Initial release.\n',
            }

            inventory = checkout / 'releases.json'
            tags = checkout / 'tags'
            expected_tag = f'{"a" * 40}\trefs/tags/v0.1.0\n'

            inventory.write_text(json.dumps([[remote_release]]))
            tags.write_text(expected_tag)

            arguments = dict(
                release_inventory=inventory,
                remote_tags=tags,
                release_tag='v0.1.0',
                source_revision='a' * 40,
                captured_candidate=candidate,
            )

            self.assertEqual('published', release.admit_remote(**arguments))

            for changed_field in ('draft', 'name', 'body'):
                with self.subTest(changed_field=changed_field):
                    changed_release = remote_release | {changed_field: True if changed_field == 'draft' else 'changed'}

                    inventory.write_text(json.dumps([[changed_release]]))

                    with self.assertRaises(ValueError):
                        release.admit_remote(**arguments)

            inventory.write_text(json.dumps([[remote_release]]))
            tags.write_text(expected_tag.replace('a' * 40, 'b' * 40))

            with self.assertRaisesRegex(ValueError, 'remote tag'):
                release.admit_remote(**arguments)

    def test_listing_replacement_preserves_previous_bytes_on_failure_and_can_retry(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_checkout:
            checkout = Path(temporary_checkout)
            candidate = self.prepared_candidate(checkout)
            listing = checkout / 'simple/nmr-input.html'

            listing.parent.mkdir()
            listing.write_bytes(b'previous release')

            with patch('pathlib.Path.replace', side_effect=OSError('disk write failed')), self.assertRaises(OSError):
                release.project_listing(captured_candidate=candidate, package_source=checkout)

            self.assertEqual(b'previous release', listing.read_bytes())
            self.assertEqual([listing], list(listing.parent.iterdir()))
            release.project_listing(captured_candidate=candidate, package_source=checkout)
            self.assertEqual((candidate / 'artifacts/nmr_input-0.1.0-simple.html').read_bytes(), listing.read_bytes())

    def test_failed_draft_readback_cannot_publish(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_checkout:
            checkout = Path(temporary_checkout)
            prepared_candidate = self.prepared_candidate(checkout)

            (prepared_candidate / 'downloaded').mkdir()
            (prepared_candidate / 'downloaded/wrong').write_bytes(b'wrong')

            with self.assertRaisesRegex(ValueError, 'release assets differ'):
                release.verify_download(prepared_candidate)
