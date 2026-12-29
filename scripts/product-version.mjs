// The product version is `version` in the root package.json (SemVer 2.0). Every other place follows it.
// Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
//
//   node scripts/product-version.mjs                 show the version and check every place
//   node scripts/product-version.mjs --set 1.0.0     change it everywhere
//
// OpenDirector's own number is separate: UPSTREAM in packages/core/src/opendirector/product.py.
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const NUMBER = '(0|[1-9][0-9]*)';
const PRODUCT = new RegExp(`^${NUMBER}\\.${NUMBER}\\.${NUMBER}(?:-(alpha|beta|rc)\\.${NUMBER})?$`);

function parts(version) {
  const match = PRODUCT.exec(version);
  if (!match) throw new Error(`${version} is not a product version. Use 1.2.3 or 1.2.3-rc.1 (alpha, beta, rc).`);
  return match.slice(1);
}

/** The same version as Python packages spell it (PEP 440), in the same order: 1.0.0-rc.1 is 1.0.0rc1. */
export function pythonVersion(version) {
  const [major, minor, patch, stage, number] = parts(version);
  return `${major}.${minor}.${patch}${stage ? { alpha: 'a', beta: 'b', rc: 'rc' }[stage] + number : ''}`;
}

/** What electron-builder writes as the numeric Windows file version. It holds no stage: tell a candidate
 * from the release by ProductVersion, the file name and "Apps & features", which show the full version. */
export function windowsNumber(version) {
  return `${parts(version).slice(0, 3).join('.')}.0`;
}

const PLACES = [
  ['package.json', /^(  "version": ")([^"]+)(")/m, String],
  ['package-lock.json', /^(  "version": ")([^"]+)(")/m, String],
  ['package-lock.json', /^(      "name": "opendirector",\n      "version": ")([^"]+)(")/m, String],
  ['apps/desktop/package.json', /^(  "version": ")([^"]+)(")/m, String],
  ['apps/desktop/package-lock.json', /^(  "version": ")([^"]+)(")/m, String],
  ['apps/desktop/package-lock.json', /^(      "name": "@opendirector\/desktop",\n      "version": ")([^"]+)(")/m, String],
  ['pyproject.toml', /^(version = ")([^"]+)(")/m, pythonVersion],
  ['packages/core/src/opendirector/product.py', /^(VERSION = ')([^']+)(')/m, String],
];

const read = path => readFileSync(path, 'utf8').replaceAll('\r\n', '\n');

export function differences(root = ROOT) {
  const version = JSON.parse(read(join(root, 'package.json'))).version;
  parts(version);
  const wrong = [];
  for (const [file, pattern, spell] of PLACES) {
    const found = pattern.exec(read(join(root, file)))?.[2];
    if (found !== spell(version)) wrong.push(`${file} has ${found ?? 'no version'}; expected ${spell(version)}`);
  }
  return { version, wrong };
}

export function setVersion(version, root = ROOT) {
  parts(version);
  for (const [file, pattern, spell] of PLACES) {
    const path = join(root, file), raw = readFileSync(path, 'utf8'), text = read(path);
    if (!pattern.test(text)) throw new Error(`No version found in ${file}`);
    const changed = text.replace(pattern, (_, before, __, after) => before + spell(version) + after);
    writeFileSync(path, raw.includes('\r\n') ? changed.replaceAll('\n', '\r\n') : changed);
  }
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [option, value] = process.argv.slice(2);
  if (option === '--set') setVersion(value ?? '');
  else if (option) throw new Error('Use --set <version>, or no option to check.');
  const { version, wrong } = differences();
  console.log(`XiaoGu Studio ${version} · Python ${pythonVersion(version)} · Windows file version ${windowsNumber(version)}`);
  if (wrong.length) {
    console.error(wrong.join('\n'));
    process.exitCode = 1;
  }
}
