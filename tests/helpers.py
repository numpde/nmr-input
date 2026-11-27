"""Arrange source bytes for direct input-package tests."""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from nmr_input.access import SourceAccess
from nmr_input.refs import SourceRef
from nmr_input.session import InputSession

FIXTURES = Path(__file__).resolve().parent / 'fixtures'
CONTEXT = 'inspection:one'

SPECIMENS = {
    'alternate.jdx': 'secs-repro/jcamp/alternate-proton/alternate.jdx',
    'annotations.sdf': 'secs-repro/nmredata/assigned-spectrum/annotations.sdf',
    'ascending.jdx': 'secs-repro/jcamp/ascending-axis/ascending.jdx',
    'bruker-1r.bin': 'secs-repro/bruker/processed/dataset/pdata/1/1r',
    'bruker-acqus.txt': 'secs-repro/bruker/zero-group-delay/dataset/acqus',
    'bruker-fid.bin': 'secs-repro/bruker/zero-group-delay/dataset/fid',
    'bruker-procs.txt': 'secs-repro/bruker/processed/dataset/pdata/1/procs',
    'carbon.jdx': 'secs-repro/jcamp/processed-carbon/carbon.jdx',
    'complex.jdx': 'secs-repro/jcamp/complex-spectrum/complex.jdx',
    'encoded-dif.jdx': 'secs-repro/jcamp/encoded-dif/encoded-dif.jdx',
    'encoded-difdup.jdx': 'secs-repro/jcamp/encoded-difdup/encoded-difdup.jdx',
    'encoded-fix.jdx': 'secs-repro/jcamp/encoded-fix/encoded-fix.jdx',
    'encoded-pac.jdx': 'secs-repro/jcamp/encoded-pac/encoded-pac.jdx',
    'encoded-sqz.jdx': 'secs-repro/jcamp/encoded-sqz/encoded-sqz.jdx',
    'ethanol.mol': 'secs-repro/structures/ethanol/ethanol.mol',
    'ethanol.sdf': 'secs-repro/structures/ethanol/ethanol.sdf',
    'fid-magnitude.jdx': 'secs-repro/jcamp/magnitude-fid/fid-magnitude.jdx',
    'fid.jdx': 'secs-repro/jcamp/fid/fid.jdx',
    'linked.jdx': 'secs-repro/jcamp/linked-spectrum-and-peaks/linked.jdx',
    'mixed.nmrium': 'secs-repro/nmrium/multiple-nuclei/mixed.nmrium',
    'peaks.jdx': 'secs-repro/jcamp/peak-table/peaks.jdx',
    'proton.jdx': 'secs-repro/jcamp/processed-proton/proton.jdx',
    'resource-embedded.nmrium.zip': 'secs-repro/nmrium/embedded-resource/resource-embedded.nmrium.zip',
    'resource-wrapper.nmrium': 'secs-repro/nmrium/url-resource/resource-wrapper.nmrium',
    'stored-shift.nmrium': 'secs-repro/nmrium/stored-shift/stored-shift.nmrium',
    'structures.smi': 'secs-repro/structures/multiple-records/structures.smi',
    'synthetic-2d.jdx': 'secs-repro/jcamp/two-dimensional/synthetic-2d.jdx',
    'synthetic.jdf': 'secs-repro/jeol/processed/synthetic.jdf',
    'upstream-4-chlorobenzylamine.jdx': 'elucidation-cheminfo/jcamp/4-chlorobenzylamine/upstream-4-chlorobenzylamine.jdx',
    'varian-fid.bin': 'secs-repro/varian/centered-fid/dataset/fid',
    'varian-procpar.txt': 'secs-repro/varian/centered-fid/dataset/procpar',
}


def specimen(name):
    return FIXTURES / SPECIMENS[name]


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
            for name, data in members:
                archive.writestr(name, data)
        self.snapshots[ref] = contents.getvalue()
        return ref

    def access(self):
        return SourceAccess(self.snapshots, self.root)

    def discover(self, ref='upload:sample', member=None, *, context=CONTEXT):
        return self.session.discover(self.access(), context, SourceRef(ref, member))

    def decode(self, item, *, processing='as_stored'):
        return self.session.resolve(self.access(), CONTEXT, item['id']).decode(self.root, processing=processing)

    def assert_safe_reason(self, reason):
        self.assertIsInstance(reason, str)
        self.assertTrue(reason.strip(), 'A diagnostic reason must explain the blocked operation')
        self.assertTrue(reason.isprintable(), 'A diagnostic reason must not contain control characters')
        self.assertNotIn(str(self.root), reason, 'A diagnostic reason exposed the private workspace path')
        self.assertNotIn(str(FIXTURES), reason, 'A diagnostic reason exposed the internal fixture path')

    def assert_issue_mentions(self, facts, source, *evidence):
        issues = [issue for issue in facts['issues'] if issue['source'] == source]
        self.assertTrue(issues, f'No issue was attributed to {source!r}')
        self.assertTrue(any(all(term.lower() in issue['reason'].lower() for term in evidence)
                            for issue in issues),
                        f'One attributed issue must name {evidence!r}')

    def one(self, facts, kind='spectrum', nucleus='1H'):
        matches = [item for item in facts['representations'] if item['kind'] == kind
                   and (nucleus is None or item['metadata'].get('nucleus') == nucleus)]
        self.assertEqual(len(matches), 1, f'Expected one {nucleus} {kind}, found {len(matches)}')
        return matches[0]
