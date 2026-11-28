"""Arrange source bytes for direct input-package tests."""

from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from nmr_diagnostics import Sensitivity, render
from zipfile import ZipFile

from nmr_input.access import SourceAccess
from nmr_input.refs import SourceRef
from nmr_input.session import InputSession

FIXTURES = Path(__file__).resolve().parent / 'fixtures'
CONTEXT = 'inspection:one'

SPECIMENS = json.loads((FIXTURES / 'specimens.json').read_text())


def specimen(name):
    return FIXTURES / SPECIMENS[name][0]


class InputCase(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()

        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.snapshots = {}
        self.session = InputSession()

    def upload(self, name, ref='upload:sample', *, contents=None):
        if contents is None:
            contents = (name if isinstance(name, Path) else specimen(name)).read_bytes()

        self.snapshots[ref] = contents.encode() if isinstance(contents, str) else contents

        return ref

    def archive(self, members, ref='upload:sample'):
        contents = BytesIO()

        with ZipFile(contents, 'w') as archive:
            for (name, data) in members:
                archive.writestr(name, data)

        self.snapshots[ref] = contents.getvalue()

        return ref

    def access(self):
        return SourceAccess(self.snapshots, self.root)

    def discover(self, ref='upload:sample', member=None, *, context=CONTEXT):
        return self.session.discover(self.access(), context, SourceRef(ref, member))

    def decode(self, item, *, processing='as_stored'):
        return self.session.resolve(self.access(), CONTEXT, item.id).decode(self.root, processing=processing)

    def issue_text(self, issue):
        return render(issue.diagnostic, allowed=frozenset({Sensitivity.INPUT, Sensitivity.PUBLIC}))

    def assert_safe_issue(self, issue):
        reason = self.issue_text(issue)

        self.assertTrue(reason.strip(), 'A diagnostic reason must explain the blocked operation')
        self.assertTrue(all(line.isprintable() for line in reason.splitlines()),
                        'Rendered diagnostic lines must not contain control characters')
        self.assertNotIn(str(self.root), reason, 'A diagnostic reason exposed the private workspace path')
        self.assertNotIn(str(FIXTURES), reason, 'A diagnostic reason exposed the internal fixture path')

    def assert_issue_mentions(self, facts, source, *evidence):
        issues = [issue for issue in facts.issues if issue.source == source]

        self.assertTrue(issues, f'No issue was attributed to {source!r}')

        observed = tuple(self.issue_text(issue) for issue in issues)

        self.assertTrue(any(all((term.lower() in text.lower()) for term in evidence) for text in observed),
                        f'Expected {evidence=} for {source.upload_ref=} {source.member=}; {observed=}')

    def one(self, facts, kind='spectrum', nucleus='1H'):
        matches = [item for item in facts.representations if (item.kind == kind)
                   and ((nucleus is None) or (item.metadata.get('nucleus') == nucleus))]

        self.assertEqual(len(matches), 1, f'Expected one {nucleus} {kind}, found {len(matches)}')

        return matches[0]
