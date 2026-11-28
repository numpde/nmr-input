"""Reviewed Cheminfo fixture facts and uploaded-byte arrangements.

Runtime wrappers inherit the corpus license.
"""

from pathlib import Path
from zipfile import ZipFile

from tests.helpers import InputCase


CORPUS = Path(__file__).resolve().parent / 'fixtures/cheminfo-bruker-data-test'
DATA = CORPUS / 'data'

# Reviewed acquisition/processing declarations, independent of runtime decoding.
PROCESSED = (
    ('aspirin-1h-processed.zip', (('1/pdata/1', '1H', 32768),)),
    ('cyclosporin/cyclosporin_1h.zip', (('cyclosporin_1h/1/pdata/1', '1H', 32768),)),
    ('ibuprofen/processed/carbon.zip', (('2/pdata/1', '13C', 32768),)),
    ('ibuprofen/processed/proton.zip', (('1/pdata/1', '1H', 65536), ('1/pdata/700', '1H', 512))),
    ('rb87.zip', (('rb87/13/pdata/1', '87Rb', 32768),)),
    ('strychnine-1h.zip', (('strychnine/10/pdata/1', '1H', 131072),)),
    ('topspin365.zip', (('topspin365/10/pdata/1', '1H', 65536),
                        ('topspin365/11/pdata/1', '13C', 131072))),
)


class CheminfoFixtures:
    def fixture(self, path, ref='upload:sample'):
        return self.upload(DATA / path, ref)

    def processed_members(self, path, directory='1/pdata/1'):
        with ZipFile(DATA / path) as archive:
            return [(f'{directory}/{name}', archive.read(f'{directory}/{name}'))
                    for name in ('1r', 'procs')]


class CheminfoCase(CheminfoFixtures, InputCase):
    """Discover the reviewed corpus through the input package directly."""
