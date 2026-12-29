// Added by XiaoGu Studio. Only operate on the generated Windows desktop runtime.
import { createHash } from 'node:crypto';
import { lstatSync, readFileSync, readdirSync, realpathSync, renameSync, unlinkSync, writeFileSync } from 'node:fs';
import { basename, dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, '../runtime/python');
const version = '2026.11.23';
const pins = JSON.parse(readFileSync(join(here, 'yt-dlp/pins.json'), 'utf8'));
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const encoded = hex => Buffer.from(hex, 'hex').toString('base64url');

function check(ok, what) {
  if (!ok) throw new Error('Unexpected yt-dlp runtime: ' + what);
}

function local(path, directory = false) {
  const stat = lstatSync(path);
  check(!stat.isSymbolicLink() && (directory ? stat.isDirectory() : stat.isFile()) &&
    relative(resolve(path), realpathSync.native(path)) === '', basename(path));
  return path;
}

// uv may use hard links to its cache. Never write through the installed inode.
function replace(path, bytes) {
  const temp = path + '.xiaogu-new';
  writeFileSync(temp, bytes, { flag: 'wx' });
  renameSync(temp, path);
}

export function restrictExtractors(distribution) {
  check(basename(distribution) === distribution && /^cpython-3\.12\.[\w.-]+$/.test(distribution), 'Python directory');
  const site = local(join(root, distribution, 'Lib/site-packages'), true);
  const info = 'yt_dlp-' + version + '.dist-info';
  check(readdirSync(site).filter(x => /^yt[_-]dlp-.*\.dist-info$/i.test(x)).join() === info, 'version');
  const meta = local(join(site, info, 'METADATA'));
  check(readFileSync(meta, 'utf8').split(/\r?\n\r?\n/, 1)[0].split(/\r?\n/).includes('Version: ' + version), 'metadata');
  const record = local(join(site, info, 'RECORD'));
  const lines = readFileSync(record, 'utf8').split('\n');
  const dir = local(join(site, 'yt_dlp/extractor'), true);
  const cache = join(dir, '__pycache__');
  const cached = readdirSync(dir).includes('__pycache__') ? readdirSync(local(cache, true)) : [];
  const changes = [];
  const bytecode = new Set();
  check(Object.keys(pins).length === 10, 'pin count');
  for (const [name, [original, replacement]] of Object.entries(pins)) {
    check(/^[a-z]+$/.test(name), 'extractor name');
    const file = local(join(dir, name + '.py'));
    const bytes = readFileSync(join(here, 'yt-dlp', name + '.py'));
    check(hash(bytes) === replacement && hash(readFileSync(file)) === original, name + ' digest');
    const key = 'yt_dlp/extractor/' + name + '.py,';
    const matches = lines.filter(line => line.startsWith(key));
    check(matches.length === 1 && matches[0].trimEnd() === key + 'sha256=' + encoded(original) + ',' + lstatSync(file).size, name + ' RECORD');
    const line = matches[0];
    lines[lines.indexOf(line)] = key + 'sha256=' + encoded(replacement) + ',' + bytes.length + (line.endsWith('\r') ? '\r' : '');
    changes.push([file, bytes]);
    for (const leaf of cached) {
      if (leaf.startsWith(name + '.') && leaf.endsWith('.pyc')) bytecode.add(local(join(cache, leaf)));
    }
    if (lstatSync(file + 'c', { throwIfNoEntry: false })) bytecode.add(local(file + 'c'));
  }
  // Finish all version, path and digest checks before making any change.
  for (const [file, bytes] of changes) replace(file, bytes);
  for (const path of bytecode) unlinkSync(path);
  const removed = new Set([...bytecode].map(path => relative(site, path).replaceAll('\\', '/')));
  replace(record, lines.filter(line => !removed.has(line.split(',', 1)[0])).join('\n'));
}

// A direct pack:windows on an older runtime must also fail closed.
export function verifyExtractors(runtime) {
  const manifest = JSON.parse(readFileSync(join(runtime, 'manifest.json'), 'utf8'));
  const site = local(join(runtime, dirname(manifest.python), 'Lib/site-packages'), true);
  const dir = local(join(site, 'yt_dlp/extractor'), true);
  const record = readFileSync(local(join(site, 'yt_dlp-' + version + '.dist-info/RECORD')), 'utf8').split(/\r?\n/);
  for (const [name, [, expected]] of Object.entries(pins)) {
    const file = local(join(dir, name + '.py'));
    const key = 'yt_dlp/extractor/' + name + '.py,';
    check(hash(readFileSync(file)) === expected &&
      record.filter(line => line.startsWith(key)).join() === key + 'sha256=' + encoded(expected) + ',' + lstatSync(file).size,
      name + ' packaged digest');
  }
}
