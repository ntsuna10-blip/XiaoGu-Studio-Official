// Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { billOfMaterials, lockedNpm, nativeSources, pythonPackages } from '../installer/sbom.mjs';

function folder(t) {
  const path = mkdtempSync(join(tmpdir(), 'xiaogu-sbom-'));
  t.after(() => rmSync(path, { recursive: true, force: true }));
  return path;
}

test('locked packages keep their checksum and leave development tools out', () => {
  const [only, ...rest] = lockedNpm({ packages: { '': {}, 'node_modules/a/node_modules/@x/y': { version: '1.0.0', license: 'MIT', integrity: `sha512-${Buffer.from('ab', 'hex').toString('base64')}` },
    'node_modules/dev': { version: '1', dev: true } } });
  assert.deepEqual(rest, []);
  assert.equal(only.purl, 'pkg:npm/%40x/y@1.0.0');
  assert.deepEqual(only.hashes, [{ alg: 'SHA-512', content: 'ab' }]);
});

test('Python packages are read from the built runtime', t => {
  const site = folder(t);
  mkdirSync(join(site, 'pillow_heif-1.8.1.dist-info'));
  writeFileSync(join(site, 'pillow_heif-1.8.1.dist-info/METADATA'), 'Name: pillow_heif\nVersion: 1.8.1\nLicense-Expression: BSD-3-Clause\n\nVersion: not this\n');
  assert.deepEqual(pythonPackages(site).map(item => item.purl), ['pkg:pypi/pillow-heif@1.8.1']);
});

test('native sources list the exact revisions', () => {
  const component = { name: 'x265', url: 'https://example.test/x265.git', ref: 'abc' };
  const items = nativeSources({ ffmpeg: { build: 'n6', binaryUrl: 'https://example.test/f.zip', binarySha256: '00', components: [component] }, pillowHeif: { components: [{ ...component, ref: undefined, rev: 7 }] } });
  assert.deepEqual(items.map(item => item.version), ['n6', 'abc', 'r7']);
});

test('a runtime built from another version is refused', async t => {
  const runtime = folder(t);
  writeFileSync(join(runtime, 'manifest.json'), JSON.stringify({ application: '0.0.1' }));
  await assert.rejects(billOfMaterials(runtime), /Build them together/);
});
