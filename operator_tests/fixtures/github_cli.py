#!/usr/bin/env python3
"""Model GitHub release effects for the real offline publication controller."""

import json
import os
from pathlib import Path
import shutil
import sys


remote = Path(os.environ['PUBLICATION_TEST_REMOTE'])
arguments = sys.argv[1:]
metadata = remote / 'release.json'

if Path(sys.argv[0]).name == 'git':
    # The publisher clears inherited Git settings before inspecting its source.
    os.environ['GIT_ALLOW_PROTOCOL'] = 'file'
    if arguments[-5:] == ['remote', 'get-url', '--push', '--all', 'origin']:
        print('https://github.com/owner/nmr-input.git')
        raise SystemExit(0)

    if 'push' not in arguments:
        os.execv(os.environ['PUBLICATION_TEST_GIT'], ['git', *arguments])

with (remote / 'calls.jsonl').open('a') as trace:
    trace.write(json.dumps(arguments) + '\n')

if Path(sys.argv[0]).name == 'git':
    os.execv(os.environ['PUBLICATION_TEST_GIT'], ['git', *arguments])
elif arguments[0] == 'api':
    print(json.dumps([[json.loads(metadata.read_text())]] if metadata.exists() else [[]]))
elif arguments[:2] == ['release', 'create']:
    notes_index = arguments.index('--notes-file')
    assets = remote / 'assets'

    assets.mkdir()

    for artifact in arguments[notes_index + 2 :]:
        shutil.copyfile(artifact, assets / Path(artifact).name)

    metadata.write_text(
        json.dumps(
            {
                'tag_name': arguments[2],
                'draft': True,
                'name': arguments[arguments.index('--title') + 1],
                'body': Path(arguments[notes_index + 1]).read_text(),
            }
        )
    )
elif arguments[:2] == ['release', 'download']:
    shutil.copytree(remote / 'assets', Path(arguments[arguments.index('--dir') + 1]))
elif arguments[:2] == ['release', 'edit']:
    state = json.loads(metadata.read_text())
    state['draft'] = False

    metadata.write_text(json.dumps(state))
else:
    raise AssertionError(f'{arguments=} is outside the fixture release protocol')
