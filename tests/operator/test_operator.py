"""Exercise the real terminal and Make input boundary without a Docker engine."""

import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from infrastructure import operator

ROOT = Path(__file__).resolve().parents[2]


class OperatorTests(unittest.TestCase):
    def setUp(self):
        # Nested Make probes start as independent invocations, not recursive lanes.
        self.environment = {key: value for (key, value) in os.environ.items()
                            if (key not in ('MAKEFLAGS', 'MFLAGS', 'GNUMAKEFLAGS', 'MAKEOVERRIDES',
                                           'MAKELEVEL', 'MAKEFILES', 'WHEELHOUSE', 'DOCKER_CONTEXT'))
                            and not key.startswith('NMR_INPUT_')}

    def terminal(self, code, answer):
        command = shlex.join([sys.executable, '-B', '-c', code])

        return subprocess.run(['script', '--quiet', '--return', '--command', command, '/dev/null'],
                              input=answer + '\n', text=True, capture_output=True, cwd=ROOT,
                              timeout=10, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})

    def test_number_selects_from_the_menu(self):
        result = self.terminal("from infrastructure.operator import ask; print('SELECTED='+ask('CONTEXT', choices=[('one', 'First engine'), ('two', 'Second engine')]))", '2')

        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn('1) one  First engine', result.stdout)
        self.assertIn('SELECTED=two', result.stdout)

    def test_blank_eof_and_out_of_range_never_select_a_default(self):
        for answer in ('', '\x04', '0', '2'):
            with self.subTest(answer=answer):
                result = self.terminal("from infrastructure.operator import ask; print('SELECTED='+ask('CONTEXT', choices=[('only', '')]))", answer)

                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn('SELECTED=only', result.stdout)

    def test_free_value_retains_spaces_and_shell_syntax(self):
        value = '/tmp/a b/$(touch SHOULD_NOT_RUN)'
        result = self.terminal("from infrastructure.operator import ask; print('SELECTED='+ask('WHEELHOUSE'))", value)

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('SELECTED=' + value, result.stdout)

    def test_explicit_input_bypasses_terminal_but_empty_input_is_rejected(self):
        with patch.dict(os.environ, {'NMR_INPUT_WHEELHOUSE': '/tmp/a b'}), patch.object(operator, 'ask', side_effect=AssertionError('must not prompt')):
            self.assertEqual(operator.choose('WHEELHOUSE'), '/tmp/a b')

        with patch.dict(os.environ, {'NMR_INPUT_WHEELHOUSE': ''}):
            with self.assertRaisesRegex(operator.InputError, 'cannot be empty'):
                operator.choose('WHEELHOUSE')

    def test_unattended_selection_does_not_consume_piped_input(self):
        result = subprocess.run([sys.executable, '-B', '-c', "from infrastructure.operator import ask; ask('WHEELHOUSE')"],
                                input='/tmp/should-not-be-used\n', capture_output=True, text=True,
                                start_new_session=True, cwd=ROOT, timeout=10)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn('WHEELHOUSE=<value>', result.stderr)

    def test_make_help_and_dry_run_need_no_docker_or_choices(self):
        for args in (['help'], ['-n', 'test/package']):
            result = subprocess.run(['make', '--no-print-directory', '-f', str(ROOT / 'Makefile'), *args],
                                    cwd='/tmp', capture_output=True, text=True, timeout=10,
                                    start_new_session=True, env=self.environment)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn('Select ', result.stdout)

    def test_make_passes_literal_values_and_drops_ambient_selectors(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            fragment = directory / 'probe.mk'

            fragment.write_text('probe:\n\t@python3 -c \'import os; print(repr(os.environ.get("NMR_INPUT_WHEELHOUSE")))\'\n')
            command = ['make', '--no-print-directory', '-f', str(ROOT / 'Makefile'), '-f', str(fragment), 'probe']
            value = 'a b $(shell touch SHOULD_NOT_RUN) `touch SHOULD_NOT_RUN` $HOME'

            result = subprocess.run([*command, 'WHEELHOUSE=' + value], cwd=directory,
                                    capture_output=True, text=True, timeout=10, env=self.environment)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), repr(value))
            self.assertFalse((directory / 'SHOULD_NOT_RUN').exists())

            result = subprocess.run(command, cwd=directory, capture_output=True, text=True,
                                    env={**self.environment, 'WHEELHOUSE': value, 'NMR_INPUT_WHEELHOUSE': value}, timeout=10)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), 'None')
