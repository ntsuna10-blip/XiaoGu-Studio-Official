// Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
import assert from 'node:assert/strict';
import { cpSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { differences, pythonVersion, setVersion, windowsNumber } from '../../../scripts/product-version.mjs';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../../..');
const FILES = ['package.json', 'package-lock.json', 'apps/desktop/package.json', 'apps/desktop/package-lock.json',
  'pyproject.toml', 'packages/core/src/opendirector/product.py'];

test('every place carries the one product version', () => {
  assert.deepEqual(differences().wrong, []);
});

test('Python and Windows spellings', () => {
  assert.equal(pythonVersion('1.0.0-rc.1'), '1.0.0rc1');
  assert.equal(pythonVersion('1.2.3-beta.10'), '1.2.3b10');
  assert.equal(pythonVersion('1.0.0'), '1.0.0');
  assert.equal(windowsNumber('1.0.0-rc.1'), '1.0.0.0');
  for (const wrong of ['1.0', 'v1.0.0', '1.0.0-rc1', '1.0.0-xiaogu.3', '01.0.0', '']) assert.throws(() => pythonVersion(wrong));
});

test('changing the version changes every place and nothing else', t => {
  const copy = mkdtempSync(join(tmpdir(), 'xiaogu-version-'));
  t.after(() => rmSync(copy, { recursive: true, force: true }));
  for (const file of FILES) {
    mkdirSync(dirname(join(copy, file)), { recursive: true });
    cpSync(join(root, file), join(copy, file));
  }
  const old = differences(copy).version;
  const before = FILES.map(file => readFileSync(join(copy, file), 'utf8').split('\n'));
  setVersion('9.8.7-rc.6', copy);
  assert.deepEqual(differences(copy), { version: '9.8.7-rc.6', wrong: [] });
  const changed = FILES.map((file, index) => readFileSync(join(copy, file), 'utf8').split('\n').filter((line, at) => line !== before[index][at]).length);
  assert.deepEqual(changed, [1, 2, 1, 2, 1, 1]);
  setVersion(old, copy);
  FILES.forEach((file, index) => assert.equal(readFileSync(join(copy, file), 'utf8'), before[index].join('\n')));
  writeFileSync(join(copy, 'pyproject.toml'), 'version = "0.1.10"\n');
  assert.equal(differences(copy).wrong.length, 1);
});

test('identity and publishing stay as they were', () => {
  const { build } = JSON.parse(readFileSync(join(root, 'apps/desktop/package.json'), 'utf8'));
  assert.equal(build.appId, 'studio.xiaogu.desktop');
  assert.equal(build.productName, 'XiaoGu Studio');
  assert.equal(build.nsis.artifactName, 'XiaoGu-Studio-v${version}-win-${arch}-unsigned.${ext}');
  assert.equal(build.nsis.deleteAppDataOnUninstall, false);
  assert.equal(build.publish, undefined);
});
