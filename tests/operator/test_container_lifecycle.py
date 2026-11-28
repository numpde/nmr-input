"""Keep cleanup attached to the invocation, even when Docker creation is interrupted."""

from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from infrastructure.container import run_container


class ContainerLifecycleTests(unittest.TestCase):
    def test_interrupted_create_reconciles_only_the_named_and_labelled_container(self):
        with tempfile.TemporaryDirectory() as directory:
            calls = []
            identity = 'a' * 64

            def command(args, **kwargs):
                calls.append(args)

                if args[1] == 'create':
                    raise KeyboardInterrupt()

                return SimpleNamespace(stdout=identity + '\n')

            with patch('infrastructure.container.command', side_effect=command):
                with self.assertRaises(KeyboardInterrupt):
                    run_container(['docker'], ['image'], Path(directory))

            self.assertIn('name=^/nmr-input-' + Path(directory).parent.name + '-' + Path(directory).name + '$', calls[1])
            self.assertIn('label=org.nmr-input.run=' + Path(directory).name, calls[1])
            self.assertEqual(calls[2], ['docker', 'rm', '--force', identity])

    def test_cleanup_failure_does_not_replace_the_test_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            primary = subprocess.CalledProcessError(1, ['docker', 'start'])

            def command(args, **kwargs):
                if args[1] == 'create':
                    (directory / 'container-id').write_text('b' * 64)

                    return SimpleNamespace(stdout='')

                if args[1] == 'start':
                    raise primary

                raise subprocess.CalledProcessError(2, args)

            with patch('infrastructure.container.command', side_effect=command):
                with self.assertRaises(subprocess.CalledProcessError) as caught:
                    run_container(['docker'], ['image'], directory)

            self.assertIs(caught.exception, primary)
            self.assertIn('cleanup also failed', primary.__notes__[0])
