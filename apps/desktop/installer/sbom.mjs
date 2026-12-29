// Writes the software bill of materials (CycloneDX 1.5) for one built installer, from what is in the build itself.
// Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
//
//   node installer/sbom.mjs <runtime directory> <output.cdx.json> [installer.exe]
import { createHash } from 'node:crypto';
import { createReadStream, existsSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { npmClosure, sbomCrates } from './licenses.mjs';

const installer = dirname(fileURLToPath(import.meta.url));
const desktop = resolve(installer, '..'), root = resolve(desktop, '../..');
const json = path => JSON.parse(readFileSync(path, 'utf8'));
const npmUrl = (name, version) => `pkg:npm/${name.replace('@', '%40')}@${version}`;
const licence = value => value ? { licenses: [/^[A-Za-z0-9.+-]+$/.test(value) ? { license: { name: value } } : { expression: value }] } : {};

/** Locked npm packages that are not development tools; the web interface is bundled from these. */
export function lockedNpm(lock) {
  return Object.entries(lock.packages).filter(([path, item]) => path && !item.dev && !item.optional && !item.link)
    .map(([path, item]) => ({ group: 'web interface', type: 'library', name: path.split('node_modules/').at(-1), version: item.version,
      purl: npmUrl(path.split('node_modules/').at(-1), item.version), ...licence(item.license),
      ...(item.integrity?.startsWith('sha512-') ? { hashes: [{ alg: 'SHA-512', content: Buffer.from(item.integrity.slice(7), 'base64').toString('hex') }] } : {}) }));
}

export function pythonPackages(sitePackages) {
  return readdirSync(sitePackages).filter(name => name.endsWith('.dist-info')).map(name => {
    const header = readFileSync(join(sitePackages, name, 'METADATA'), 'utf8').split(/\r?\n\r?\n/)[0];
    const field = key => new RegExp(`^${key}: *(.+)$`, 'm').exec(header)?.[1].trim();
    return { group: 'Python', type: 'library', name: field('Name'), version: field('Version'),
      purl: `pkg:pypi/${field('Name').toLowerCase().replaceAll(/[-_.]+/g, '-')}@${field('Version')}`, ...licence(field('License-Expression')) };
  });
}

export function nativeSources(manifest) {
  const group = (name, items) => (items ?? []).map(item => ({ group: name, type: 'library', name: item.name, version: String(item.ref ?? `r${item.rev}`),
    externalReferences: [{ type: 'vcs', url: item.url }] }));
  return [
    { group: 'native', type: 'application', name: 'FFmpeg', version: manifest.ffmpeg.build, licenses: [{ license: { id: 'GPL-3.0-or-later' } }],
      externalReferences: [{ type: 'distribution', url: manifest.ffmpeg.binaryUrl, hashes: [{ alg: 'SHA-256', content: manifest.ffmpeg.binarySha256 }] }] },
    ...group('FFmpeg source', manifest.ffmpeg.components), ...group('pillow-heif source', manifest.pillowHeif.components),
    ...group('AAC encoder source', manifest.mediabunny?.components),
  ];
}

async function sha256(path) {
  const hash = createHash('sha256');
  for await (const block of createReadStream(path)) hash.update(block);
  return hash.digest('hex');
}

function sitePackagesOf(runtime) {
  const python = join(runtime, 'python', readdirSync(join(runtime, 'python')).find(name => name.startsWith('cpython-')));
  if (existsSync(join(python, 'Lib/site-packages'))) return join(python, 'Lib/site-packages');
  return join(python, 'lib', readdirSync(join(python, 'lib')).find(name => /^python3\.\d+$/.test(name)), 'site-packages');
}

export async function billOfMaterials(runtime, installerFile) {
  const { version } = json(join(root, 'package.json'));
  const built = json(join(runtime, 'manifest.json')).application;
  if (built !== version) throw new Error(`The runtime is ${built}, but the source is ${version}. Build them together.`);
  const site = sitePackagesOf(runtime);
  const crates = ['uv', 'pydantic_core'].flatMap(name => sbomCrates(site, name)).map(item => ({ group: 'Rust', type: 'library',
    name: item.name, version: item.version, purl: `pkg:cargo/${item.name}@${item.version}`, ...licence(item.licence) }));
  const agent = npmClosure(['@earendil-works/pi-coding-agent', 'zod'], desktop).map(({ manifest }) => ({ group: 'desktop and agent', type: 'library',
    name: manifest.name, version: manifest.version, purl: npmUrl(manifest.name, manifest.version), ...licence(typeof manifest.license === 'string' ? manifest.license : '') }));
  const electron = json(join(desktop, 'package-lock.json')).packages['node_modules/electron'].version;
  const all = [{ group: 'desktop and agent', type: 'framework', name: 'electron', version: electron, purl: npmUrl('electron', electron) },
    ...lockedNpm(json(join(root, 'package-lock.json'))), ...agent, ...pythonPackages(site), ...crates, ...nativeSources(json(join(installer, 'sources.json')))];
  const components = [...new Map(all.map(item => [`${item.group}/${item.name}@${item.version}`, item])).entries()]
    .sort(([a], [b]) => a < b ? -1 : 1).map(([key, { group, ...item }]) => ({ ...item, 'bom-ref': key, properties: [{ name: 'xiaogu:part', value: group }] }));
  return { bomFormat: 'CycloneDX', specVersion: '1.5', version: 1, metadata: { component: { type: 'application', name: 'XiaoGu Studio', version,
    'bom-ref': `xiaogu-studio@${version}`, description: 'Modified from OpenDirector v0.1.10',
    ...(installerFile ? { hashes: [{ alg: 'SHA-256', content: await sha256(installerFile) }],
      properties: [{ name: 'xiaogu:file', value: basename(installerFile) }] } : {}) } }, components };
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [runtime, output, file] = process.argv.slice(2);
  if (!runtime || !output) throw new Error('Use: node installer/sbom.mjs <runtime directory> <output.cdx.json> [installer.exe]');
  const bill = await billOfMaterials(resolve(runtime), file && resolve(file));
  writeFileSync(output, JSON.stringify(bill, null, 2) + '\n');
  console.log(`${bill.components.length} components in ${basename(output)}`);
}
