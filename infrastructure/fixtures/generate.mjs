// Generate specimens into private scratch, then stream the completed corpus.
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { spawnSync } from 'node:child_process';
import { generateInputFixtures } from './generate_input_fixtures.mjs';

const referenceSource = JSON.parse(await readFile('/frontend.json'));
await mkdir('/tmp/specimens');
await generateInputFixtures({
  referenceSource,
  async save(name, bytes) {
    await writeFile(`/tmp/specimens/${name}`, bytes);
  },
});
const result = spawnSync('tar', ['-C', '/tmp/specimens', '-cf', '-', '.'], { stdio: ['ignore', 'inherit', 'inherit'] });
if (result.error) throw result.error;
process.exitCode = result.status ?? 1;
