// Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import test from 'node:test';
import {
  CPYTHON_LICENCES, INLINED, checkBundleReferences, checkPillowHeif, collectCrates, collectNpm, collectSources, collectWheels,
  copySourceNotices, packOwnSource, sourceOffer, sourcesManifest, verifyPackaged,
} from '../installer/licenses.mjs';

function tree(t, files) {
  const base = mkdtempSync(join(tmpdir(), 'licences-'));
  t.after(() => rmSync(base, { recursive: true, force: true }));
  for (const [path, text] of Object.entries(files)) {
    mkdirSync(dirname(join(base, path)), { recursive: true });
    writeFileSync(join(base, path), text);
  }
  return base;
}

test('every vendored text and pinned source is present and exact', () => {
  for (const name of new Set(Object.values(CPYTHON_LICENCES).flat())) {
    assert.ok(readFileSync(new URL(`../installer/licenses/cpython-standalone/LICENSE.${name}.txt`, import.meta.url)).length, name);
  }
  for (const name of Object.values(INLINED)) assert.ok(readFileSync(new URL(`../installer/licenses/npm-inlined/${name}.txt`, import.meta.url)).length, name);
  const manifest = sourcesManifest();
  const components = [...manifest.ffmpeg.components, ...manifest.pillowHeif.components];
  assert.equal(new Set(components.map(item => item.name)).size, components.length);
  for (const item of components) assert.ok(item.url && (item.type === 'svn' ? item.rev : item.ref), item.name);
  for (const name of ['FFmpeg', 'BtbN-FFmpeg-Builds', 'x264', 'x265']) assert.ok(components.some(item => item.name === name), name);
});

test('the pinned Windows FFmpeg and the source list describe the same archive', () => {
  const fetcher = readFileSync(new URL('../scripts/ffmpeg-win/fetch.ps1', import.meta.url), 'utf8');
  const { ffmpeg } = sourcesManifest();
  assert.ok(fetcher.includes(ffmpeg.binarySha256));
  assert.ok(fetcher.includes(ffmpeg.build));
  const offer = sourceOffer(sourcesManifest(), '1.2.3');
  assert.match(offer, /XiaoGu-Studio-v1\.2\.3-gpl-sources\.tar\.gz/);
  assert.ok(offer.includes(ffmpeg.components[0].ref));
  assert.ok(offer.includes('6957a18a07490303709e2f3b30763f792b885776'));
  assert.ok(offer.includes('c32cb4bc3e7de5dfc31415748daabe79c469d5fb'));
  assert.ok(offer.includes('cd6612380c7e3f1261d74b9b550e6fc3b65a53bc'));
  assert.ok(offer.includes('60a2818f76dcd1fee3155b1791304af104a0fc1b'));
  assert.ok(offer.includes('4123d56ed650255a14535d8438680a78df67ae9324e4874a88becfb37bf18c66'));
  for (const recipe of sourcesManifest().pillowHeif.msys2Recipes) {
    const pkgbuild = readFileSync(new URL(`../installer/msys2-recipes/${recipe.name}/PKGBUILD`, import.meta.url));
    assert.equal(createHash('sha256').update(pkgbuild).digest('hex'), recipe.pkgbuildSha256, recipe.name);
  }
});

test('a Python distribution without a licence text fails the bundle', t => {
  const base = tree(t, { 'site/good-1.0.dist-info/licenses/LICENSE': 'terms', 'site/bad-2.0.dist-info/METADATA': 'License: MIT' });
  assert.throws(() => collectWheels(join(base, 'site'), join(base, 'out')), /bad-2\.0/);
  rmSync(join(base, 'site/bad-2.0.dist-info'), { recursive: true });
  assert.deepEqual(collectWheels(join(base, 'site'), join(base, 'out')), ['good-1.0']);
  assert.equal(readFileSync(join(base, 'out/good-1.0/licenses/LICENSE'), 'utf8'), 'terms');
});

test('npm packages need their own text, a README section or a sibling from the same repository', t => {
  const base = tree(t, { 'a/LICENSE': 'terms', 'b/package.json': '{}', 'c/package.json': '{}' });
  const item = (name, url) => ({ directory: join(base, name), manifest: { name, version: '1.0.0', license: 'MIT', repository: { url } } });
  collectNpm([item('a', 'git+https://example.test/mono.git'), item('b', 'https://example.test/mono')], join(base, 'out'));
  assert.equal(readFileSync(join(base, 'out/b-1.0.0/LICENSE'), 'utf8'), 'terms');
  assert.throws(() => collectNpm([item('c', 'https://example.test/other')], join(base, 'out')), /c@1\.0\.0/);
});

test('a package recorded inside the agent bundle but not covered fails', t => {
  const base = tree(t, { 'bundle/chunk.js': '"node_modules/known/index.js"; "../node_modules/.pnpm/x@1/node_modules/@scope/other/x.js"' });
  assert.throws(() => checkBundleReferences(join(base, 'bundle'), new Set(['known'])), /@scope\/other/);
  checkBundleReferences(join(base, 'bundle'), new Set(['known', '@scope/other']));
});

test('junction attribution without its full MIT terms fails', async t => {
  const base = tree(t, { 'junction/Cargo.toml': 'license = "MIT"', 'junction/COPYRIGHT': 'Copyright (c) 2020 lzutao' });
  await assert.rejects(collectCrates([{ name: 'junction', version: '2.0.0', licence: 'MIT' }],
    join(base, 'out'), join(base, 'cache'), async name => join(base, name)), /junction@2\.0\.0/);
});

test('a Rust crate without any licence text fails', async t => {
  const base = tree(t, {
    'has/Cargo.toml': 'repository = "r1"\n', 'has/LICENSE-MIT': 'terms',
    'none/Cargo.toml': 'repository = "r2"\n',
  });
  const fetchCrate = async name => join(base, name);
  const crate = (name, licence) => ({ name, version: '1', licence });
  await assert.rejects(collectCrates([crate('has', 'MIT'), crate('none', 'MIT')], join(base, 'out'), join(base, 'cache'), fetchCrate), /none@1/);
  await collectCrates([crate('none', 'MIT OR Apache-2.0')], join(base, 'out'), join(base, 'cache'), fetchCrate);
  const notice = readFileSync(join(base, 'out/none-1/LICENSE-APACHE'), 'utf8');
  const terms = notice.split('It is used here under Apache-2.0:\n\n')[1];
  assert.equal(createHash('sha256').update(terms).digest('hex'),
    'cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30');
});

test('native libraries need their notices and matching versions', t => {
  const base = tree(t, {
    'sources/notices/x264/COPYING': 'terms',
    'site/pillow_heif-1.0.dist-info/licenses/LICENSES_bundled.txt': 'https://example.test/x265/tree/4.3',
  });
  copySourceNotices([{ name: 'x264' }], join(base, 'sources'), join(base, 'out'));
  assert.throws(() => copySourceNotices([{ name: 'x265' }], join(base, 'sources'), join(base, 'out')), /x265/);
  checkPillowHeif(join(base, 'site'), { version: '1.0', libraries: { x265: '4.3' } });
  assert.throws(() => checkPillowHeif(join(base, 'site'), { version: '1.0', libraries: { x265: '4.4' } }), /x265 4\.4/);
});

test('a packaged application missing any notice is rejected', t => {
  const files = {
    'LICENSE.electron.txt': 'x', 'LICENSES.chromium.html': 'x',
    'resources/licenses/OpenDirector/LICENSE': 'x', 'resources/licenses/XiaoGu Studio/LICENSE': 'x', 'resources/licenses/XiaoGu Studio/NOTICE': 'x',
    'resources/licenses/XiaoGu Studio/LICENSE-EXCEPTIONS.md': 'x', 'resources/licenses/XiaoGu Studio/TRADEMARKS.md': 'x',
    'resources/licenses/XiaoGu Studio/XIAOGU.md': 'x', 'resources/runtime/licenses/INDEX.txt': 'a.txt\nSOURCE-OFFER.txt\n',
    'resources/runtime/licenses/a.txt': 'x', 'resources/runtime/licenses/SOURCE-OFFER.txt': 'x',
  };
  verifyPackaged(tree(t, files), 'win32');
  for (const missing of ['LICENSES.chromium.html', 'resources/runtime/licenses/a.txt', 'resources/licenses/OpenDirector/LICENSE', 'resources/licenses/XiaoGu Studio/NOTICE']) {
    const base = tree(t, files);
    rmSync(join(base, missing));
    assert.throws(() => verifyPackaged(base, 'win32'), /Missing licence text/, missing);
  }
});

test('the root licence is the GNU text and the upstream licence and notice stay whole', () => {
  const read = path => readFileSync(new URL(`../../../${path}`, import.meta.url));
  const sha256 = data => createHash('sha256').update(data).digest('hex');
  assert.equal(sha256(read('LICENSE')), '3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986');
  assert.equal(sha256(read('LICENSES/Apache-2.0.txt')), 'cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30');
  assert.equal(sha256(read('NOTICE').subarray(-2423)), '69417e3d1940d70d169ffcc7260bd76340dbdd5f80a3f0892cabc80c39be89f5');
});

test('the source of the application is packed only when it matches what was built', t => {
  const base = tree(t, { 'repo/package.json': '{"version":"1.2.3"}', 'repo/LICENSE': 'terms' });
  const repo = join(base, 'repo');
  assert.throws(() => packOwnSource(join(base, 'out'), repo), /git checkout/);
  const git = (...args) => assert.equal(spawnSync('git', ['-c', 'user.name=x', '-c', 'user.email=x@example.test', ...args], { cwd: repo }).status, 0);
  git('init', '-q'); git('add', '.'); git('commit', '-qm', 'x');
  const archive = packOwnSource(join(base, 'out'), repo);
  assert.match(archive, /XiaoGu-Studio-v1\.2\.3-source\.tar\.gz$/);
  assert.match(spawnSync('tar', ['-tzf', archive], { encoding: 'utf8' }).stdout, /XiaoGu-Studio-v1\.2\.3\/LICENSE/);
  writeFileSync(join(repo, 'LICENSE'), 'changed');
  assert.throws(() => packOwnSource(join(base, 'out'), repo), /Commit these changes/);
});

test('source archives reject stale completion markers and include only pinned source groups', t => {
  const manifest = sourcesManifest();
  const components = [...manifest.ffmpeg.components, ...manifest.pillowHeif.components, ...manifest.mediabunny.components];
  // Fixtures represent previously fetched groups. No upstream fetch is needed or permitted by this test.
  const files = { 'src/obsolete-source/README': 'old cache' };
  for (const { name, ref, rev } of components) {
    files[`done/${name}-${ref ?? rev}`] = 'ok\n';
    files[`src/${name}/README`] = 'source fixture';
  }
  const base = tree(t, files);
  const x264 = join(base, 'src/x264');
  rmSync(x264, { recursive: true, force: true });
  assert.throws(() => collectSources(base), /source cache is incomplete for x264/);
  mkdirSync(x264);
  assert.throws(() => collectSources(base), /source cache is incomplete for x264/);
  writeFileSync(join(x264, 'README'), 'source fixture');

  const archive = collectSources(base);
  const list = spawnSync('tar', ['-tzf', archive], { encoding: 'utf8' });
  assert.equal(list.status, 0, list.stderr);
  const names = list.stdout.split(/\r?\n/).filter(Boolean);
  const groups = new Set(names.map(name => name.split('/')[1]).filter(Boolean));
  assert.deepEqual([...groups].sort(), [...components.map(item => item.name), 'msys2-recipes', 'SOURCE-OFFER.txt'].sort());
  for (const { name } of components) assert.ok(names.includes(`src/${name}/README`), name);
  assert.ok(existsSync(join(base, 'src/obsolete-source/README')), 'old cache is preserved, not archived or deleted');
  assert.ok(readFileSync(join(base, 'src/SOURCE-OFFER.txt'), 'utf8').includes(components.find(item => item.name === 'x264').ref));
});
