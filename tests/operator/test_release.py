"""Keep publication tied to qualified bytes and leave failed drafts unpublished."""

import zipfile
import json
import os
from pathlib import Path
import tempfile
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from infrastructure import release


class PublicationTests(unittest.TestCase):
    def candidate(self, root):
        subprocess.run(['git', 'init', '--quiet', str(root)], check=True)

        subprocess.run(['git', '-C', str(root), 'remote', 'add', 'origin',
                        'https://github.com/owner/nmr-input.git'], check=True)

        (root / 'pyproject.toml').write_text('[project]\nversion = "0.1.0"\n')
        (root / 'notes').mkdir()
        (root / 'notes/001_release_v0.1.0.md').write_text('Initial release.\n')
        candidate = root / 'candidate'
        assets = candidate / 'artifacts'

        assets.mkdir(parents=True)

        names = ['nmr_input-0.1.0-py3-none-any.whl', 'nmr_input-0.1.0.tar.gz',
                 'nmr_input-0.1.0-py3-none-any.whl.metadata', 'nmr_input-0.1.0-simple.html',
                 'qualification.lock', 'compatibility.lock']

        for name in names:
            (assets / name).write_bytes(name.encode())

        wheel = assets / names[0]

        with zipfile.ZipFile(wheel, 'w') as archive:
            archive.writestr('nmr_input-0.1.0.dist-info/METADATA', b'Name: nmr-input')

        (assets / names[2]).write_bytes(b'Name: nmr-input')
        (assets / names[3]).write_bytes(release.listing_bytes(wheel, '0.1.0', 'owner/nmr-input', b'Name: nmr-input'))
        (root / 'builds/package').mkdir(parents=True)
        (root / 'builds/package/wheelhouse.lock').write_bytes((assets / 'qualification.lock').read_bytes())
        (root / 'builds/package/runtime.toml').write_text('image="pinned"\n')
        (root / 'builds/package-py313').mkdir()
        (root / 'builds/package-py313/wheelhouse.lock').write_bytes((assets / 'compatibility.lock').read_bytes())
        (root / 'builds/package-py313/runtime.toml').write_text('image="pinned313"\n')

        (assets / 'release.json').write_text(json.dumps({'version': '0.1.0', 'release': True,
                'source_revision': 'a' * 40, 'repository': 'owner/nmr-input', 'runtime': {'image': 'pinned'}, 'compatibility_runtime': {'image': 'pinned313'}}))

        (candidate / 'release-notes.md').write_text('Initial release.\n')

        (candidate / 'qualification.log').write_text(''.join(
            f'QUALIFIED_SHA256 {release.digest(assets / name)} {name}\n' for name in names[:2]))

        (candidate / 'sha256.json').write_text(json.dumps({
            str(path.relative_to(candidate)): release.digest(path)
            for path in candidate.rglob('*') if path.is_file()}))

        return candidate

    def publish(self, root, candidate, command):
        real_command = release.command

        def dispatch(args, **kwargs):
            if (args[0] == 'git') and ('get-url' in args):
                return real_command(args, **kwargs)

            return command(args, **kwargs)

        with patch.object(release, 'ROOT', root), \
             patch.dict(os.environ, {'NMR_INPUT_TAG': 'v0.1.0'}), \
             patch.object(release, 'choose', side_effect=lambda name, **kwargs: str(candidate) if name == 'ARTIFACTS' else 'v0.1.0'), \
             patch.object(release, 'clean_revision', return_value='a' * 40), \
             patch.object(release, 'command', side_effect=dispatch):
            release.publish()

    def test_origin_cannot_publish_to_multiple_push_destinations(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            self.candidate(root)

            for url in ('https://github.com/owner/nmr-input.git',
                        'https://github.com/other/nmr-input.git'):
                subprocess.run(['git', '-C', str(root), 'config', '--add',
                                'remote.origin.pushurl', url], check=True)

            with patch.object(release, 'ROOT', root):
                with self.assertRaises(release.InputError):
                    release.repository()

    def test_changed_wheel_cannot_be_requalified_by_editing_the_inventory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            candidate = self.candidate(root)
            name = 'artifacts/nmr_input-0.1.0-py3-none-any.whl'

            (candidate / name).write_bytes(b'changed')
            inventory = json.loads((candidate / 'sha256.json').read_text())
            inventory[name] = release.digest(candidate / name)

            (candidate / 'sha256.json').write_text(json.dumps(inventory))

            with self.assertRaisesRegex(release.InputError, 'bytes recorded during qualification'):
                self.publish(root, candidate, lambda *a, **k: self.fail('No remote call is allowed'))

    def test_failed_draft_verification_does_not_publish(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            candidate = self.candidate(root)
            calls = []

            def command(args, **kwargs):
                calls.append(args)

                if args[:2] == ['gh', 'api']:
                    return SimpleNamespace(stdout='[[]]')

                if args[:3] == ['gh', 'release', 'download']:
                    destination = Path(args[args.index('--dir') + 1])

                    destination.mkdir()
                    (destination / 'unexpected').write_bytes(b'wrong')

                return SimpleNamespace(stdout='')

            with self.assertRaisesRegex(release.InputError, 'draft differs'):
                self.publish(root, candidate, command)

            self.assertTrue(any((args[:3] == ['gh', 'release', 'create']) for args in calls))
            self.assertFalse(any((args[:3] == ['gh', 'release', 'edit']) for args in calls))
            self.assertFalse((root / 'simple').exists())

    def test_existing_release_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            candidate = self.candidate(root)
            calls = []

            def command(args, **kwargs):
                calls.append(args)

                return SimpleNamespace(stdout='[[{"tag_name": "v0.1.0"}]]')

            with self.assertRaisesRegex(release.InputError, 'never replaced'):
                self.publish(root, candidate, command)

            self.assertEqual(len(calls), 1)
