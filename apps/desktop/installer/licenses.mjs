// Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
// Licence texts and corresponding source for everything the desktop installer redistributes.
//
//   node installer/licenses.mjs sources <directory>   assemble the GPL/LGPL corresponding source and its notices
//   node installer/licenses.mjs own-source <directory>  pack the source of this application itself
//   node installer/licenses.mjs bundle <runtime>      write <runtime>/licenses (prepare-runtime.mjs calls this)
//
// electron-builder loads the default export as its afterPack hook. Every step throws on a missing text.
import { verifyExtractors } from './restrict-extractors.mjs';
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdirSync, readdirSync, readFileSync, renameSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { basename, dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const installer = dirname(fileURLToPath(import.meta.url));
const desktop = resolve(installer, '..');
const root = resolve(desktop, '../..');

const LICENCE_FILE = /^(licen[sc]es?|copying|copyright|notices?|patents|authors|ftl|gpl|lgpl)([._-].*)?$/i;
// A file that only credits people or holds patents does not count as the licence text itself.
const TERMS_FILE = /^(licen[sc]es?|copying|ftl|gpl|lgpl|unlicense)([._-].*)?$/i;

const CPYTHON_COMMON = ['cpython', 'bzip2', 'expat', 'libffi', 'liblzma', 'mpdecimal', 'openssl-3', 'sqlite', 'tcl', 'zlib'];
export const CPYTHON_LICENCES = {
  win32: [...CPYTHON_COMMON, 'tix'],
  linux: [...CPYTHON_COMMON, 'bdb', 'libX11', 'libXau', 'libedit', 'libuuid', 'libxcb', 'ncurses'],
  darwin: [...CPYTHON_COMMON, 'libedit', 'ncurses'],
};
// Packages esbuild or jiti copied into the Pi bundle that npm does not install beside it. Texts are verbatim from the registry tarballs.
export const INLINED = {
  'get-tsconfig': 'get-tsconfig-4.14.0', 'resolve-pkg-maps': 'resolve-pkg-maps-1.0.0', mlly: 'mlly-1.8.2',
  'fast-sha256': 'fast-sha256-1.3.0', '@stablelib/base64': 'stablelib-base64-1.0.1',
  'supports-color': 'supports-color-10.2.2', 'has-flag': 'has-flag-5.0.1',
};

export function sourcesManifest() {
  return JSON.parse(readFileSync(join(installer, 'sources.json'), 'utf8'));
}

function nonEmpty(path, what) {
  if (!existsSync(path) || !statSync(path).isFile() || statSync(path).size === 0) throw new Error(`Missing licence text: ${what} (${path})`);
  return path;
}

function filesUnder(directory) {
  return readdirSync(directory, { withFileTypes: true }).flatMap(entry => {
    const path = join(directory, entry.name);
    return entry.isDirectory() ? filesUnder(path) : [path];
  });
}

/** Licence and notice files of one unpacked package or source tree: its top level and its licence folders. */
export function licenceFiles(directory, extraFolders = []) {
  const found = [];
  for (const entry of readdirSync(directory, { withFileTypes: true })) {
    const path = join(directory, entry.name);
    if (entry.isFile() && LICENCE_FILE.test(entry.name) && !/\.(c|h|py|js|sh|cmake|in)$/i.test(entry.name)) found.push(path);
    if (entry.isDirectory() && (/^licen[sc]es?$/i.test(entry.name) || extraFolders.includes(entry.name))) {
      found.push(...filesUnder(path).filter(file => /^licen[sc]es?$/i.test(entry.name) || LICENCE_FILE.test(basename(file))));
    }
  }
  return found.filter(file => statSync(file).size > 0).sort();
}

const holdsTerms = (files, base) => files.some(file => TERMS_FILE.test(basename(file)) || relative(base, file).split(/[\\/]/).some(part => /^licen[sc]es?$/i.test(part)));

function copyInto(files, base, target) {
  for (const file of files) {
    const destination = join(target, relative(base, file));
    mkdirSync(dirname(destination), { recursive: true });
    copyFileSync(file, destination);
  }
}

function writeText(path, text) {
  if (!text.trim()) throw new Error(`Empty licence text for ${path}`);
  mkdirSync(dirname(path), { recursive: true });
  writeFileSync(path, text);
}

export function collectWheels(sitePackages, target) {
  const names = readdirSync(sitePackages).filter(name => name.endsWith('.dist-info')).sort();
  if (!names.length) throw new Error(`No installed distributions in ${sitePackages}`);
  for (const name of names) {
    const info = join(sitePackages, name);
    const files = licenceFiles(info);
    if (!holdsTerms(files, info)) throw new Error(`Missing licence text: Python distribution ${name}`);
    copyInto(files, info, join(target, name.slice(0, -'.dist-info'.length)));
  }
  return names.map(name => name.slice(0, -'.dist-info'.length));
}

function packageDirectory(name, from) {
  for (let directory = from; ; directory = dirname(directory)) {
    const candidate = join(directory, 'node_modules', name);
    if (existsSync(join(candidate, 'package.json'))) return candidate;
    if (directory === dirname(directory)) return null;
  }
}

/** Installed production closure of the given packages. */
export function npmClosure(names, from) {
  const seen = new Map();
  const walk = directory => {
    if (seen.has(directory)) return;
    const manifest = JSON.parse(readFileSync(join(directory, 'package.json'), 'utf8'));
    seen.set(directory, manifest);
    for (const [group, optional] of [[manifest.dependencies, false], [manifest.optionalDependencies, true], [manifest.peerDependencies, true]]) {
      for (const name of Object.keys(group ?? {})) {
        const found = packageDirectory(name, directory);
        if (found) walk(found);
        else if (!optional) throw new Error(`${manifest.name} needs ${name}, which is not installed`);
      }
    }
  };
  for (const name of names) {
    const directory = packageDirectory(name, from);
    if (!directory) throw new Error(`${name} is not installed under ${from}`);
    walk(directory);
  }
  return [...seen].map(([directory, manifest]) => ({ directory, manifest }));
}

const repository = manifest => String(manifest.repository?.url ?? manifest.repository ?? '')
  .replace(/^git\+/, '').replace(/^git:/, 'https:').replace(/\.git$/, '').toLowerCase();

export function collectNpm(packages, target, piLicence = join(installer, 'LICENSE.pi')) {
  const withFiles = packages.map(item => ({ ...item, files: licenceFiles(item.directory) }));
  for (const item of withFiles) {
    const { name, version } = item.manifest;
    const destination = join(target, `${name.replace('/', '__')}-${version}`);
    if (holdsTerms(item.files, item.directory)) { copyInto(item.files, item.directory, destination); continue; }
    if (name.startsWith('@earendil-works/')) { writeText(join(destination, 'LICENSE'), readFileSync(piLicence, 'utf8')); continue; }
    const readme = readdirSync(item.directory).find(file => /^readme/i.test(file));
    const section = readme && readFileSync(join(item.directory, readme), 'utf8').split(/^(?:#+[ \t]*licen[sc]e[ \t]*|licen[sc]e[ \t]*\r?\n-+)$/im)[1]?.trim();
    if (section && /permission is hereby granted|redistribution and use/i.test(section)) { writeText(join(destination, 'LICENSE'), section); continue; }
    const sibling = repository(item.manifest) && withFiles.find(other => other !== item && repository(other.manifest) === repository(item.manifest)
      && other.manifest.license === item.manifest.license && holdsTerms(other.files, other.directory));
    if (!sibling) throw new Error(`Missing licence text: npm package ${name}@${version}`);
    copyInto(sibling.files, sibling.directory, destination);
    writeText(join(destination, 'SOURCE.txt'), `${name} ${version} ships no licence file. These are the files of ${sibling.manifest.name} ${sibling.manifest.version}, from the same repository: ${repository(item.manifest)}\n`);
  }
  return packages.map(item => `${item.manifest.name}@${item.manifest.version}`).sort();
}

/** Package names that the Pi bundle still records in its text must all be covered. */
export function checkBundleReferences(bundle, covered) {
  const pattern = /node_modules\/(?:\.pnpm\/[^/"']+\/node_modules\/)?((?:@[a-z0-9._-]+\/)?[a-z0-9][a-z0-9._-]*)/g;
  const missing = new Set();
  for (const file of filesUnder(bundle).filter(file => /\.[cm]?js$/.test(file))) {
    for (const [, name] of readFileSync(file, 'utf8').matchAll(pattern)) {
      if (name !== 'package.json' && !covered.has(name)) missing.add(name);
    }
  }
  if (missing.size) throw new Error(`Missing licence text: packages inside the Pi bundle: ${[...missing].sort().join(', ')}`);
}

export async function downloadCrate(name, version, cache) {
  const directory = join(cache, `${name}-${version}`);
  if (existsSync(directory)) return directory;
  const url = `https://static.crates.io/crates/${name}/${name}-${version}.crate`;
  let response;
  for (let attempt = 1; ; attempt += 1) {
    response = await fetch(url).catch(error => ({ ok: false, status: error.message }));
    if (response.ok || attempt === 3) break;
  }
  if (!response.ok) throw new Error(`Cannot fetch ${url} for its licence text: ${response.status}`);
  const scratch = join(cache, `.tmp-${name}-${version}`);
  rmSync(scratch, { recursive: true, force: true });
  mkdirSync(scratch, { recursive: true });
  writeFileSync(join(scratch, 'crate.tar.gz'), Buffer.from(await response.arrayBuffer()));
  const result = spawnSync('tar', ['-xzf', 'crate.tar.gz'], { cwd: scratch, stdio: 'inherit' });
  if (result.status !== 0) throw new Error(`Cannot unpack ${name} ${version}`);
  renameSync(join(scratch, `${name}-${version}`), directory);
  rmSync(scratch, { recursive: true, force: true });
  return directory;
}

/** Third-party Rust crates that a wheel's SBOM says are compiled into it. */
export function sbomCrates(sitePackages, distribution) {
  const info = readdirSync(sitePackages).find(name => name.startsWith(`${distribution}-`) && name.endsWith('.dist-info'));
  const folder = info && join(sitePackages, info, 'sboms');
  if (!folder || !existsSync(folder)) throw new Error(`Missing SBOM for ${distribution}; its compiled Rust crates cannot be listed`);
  const crates = readdirSync(folder).flatMap(file => JSON.parse(readFileSync(join(folder, file), 'utf8')).components ?? [])
    // Workspace members (download_url=file://) are covered by the wheel's own licence files.
    .filter(item => item.purl?.startsWith('pkg:cargo/') && !item.purl.includes('download_url=file'))
    .map(item => ({ name: item.name, version: item.version, licence: item.licenses?.[0]?.expression ?? item.licenses?.[0]?.license?.id ?? '' }));
  if (!crates.length) throw new Error(`The SBOM of ${distribution} lists no crates`);
  return crates;
}

export async function collectCrates(crates, target, cache, fetchCrate = downloadCrate) {
  mkdirSync(cache, { recursive: true });
  const unique = [...new Map(crates.map(crate => [`${crate.name}-${crate.version}`, crate])).values()];
  const queue = [...unique];
  const unpacked = [];
  await Promise.all(Array.from({ length: 8 }, async () => {
    for (let crate = queue.shift(); crate; crate = queue.shift()) {
      const directory = await fetchCrate(crate.name, crate.version, cache);
      const manifest = readFileSync(join(directory, 'Cargo.toml'), 'utf8');
      const field = name => new RegExp(`^${name}\\s*=\\s*(.+)$`, 'm').exec(manifest)?.[1].trim() ?? '';
      unpacked.push({ ...crate, directory, files: licenceFiles(directory), repository: field('repository').replace(/["']/g, ''), authors: field('authors') });
    }
  }));
  const missing = [];
  for (const crate of unpacked) {
    const destination = join(target, `${crate.name}-${crate.version}`);
    // junction 2.0.0 ships the full MIT terms under COPYRIGHT (upstream 8120513d).
    // A copyright attribution by itself is insufficient.
    const junctionTerms = crate.name === 'junction' && crate.version === '2.0.0' &&
      crate.files.some(file => basename(file) === 'COPYRIGHT' &&
        createHash('sha256').update(readFileSync(file)).digest('hex') ===
          'fd9d249f2332358a001c6bac6afdf5a06971fa3683085fd8aec609dd4cc264d4');
    if (junctionTerms || holdsTerms(crate.files, crate.directory)) { copyInto(crate.files, crate.directory, destination); continue; }
    const sibling = crate.repository && unpacked.find(other => other.repository === crate.repository && holdsTerms(other.files, other.directory));
    const heading = `${crate.name} ${crate.version}\nLicence: ${crate.licence}\nRepository: ${crate.repository}\nAuthors: ${crate.authors}\nThe published crate has no licence file.\n`;
    if (sibling) {
      copyInto(sibling.files, sibling.directory, destination);
      writeText(join(destination, 'SOURCE.txt'), `${heading}These are the files of ${sibling.name} ${sibling.version}, from the same repository.\n`);
    } else if (/Apache-2\.0/.test(crate.licence)) {
      writeText(join(destination, 'LICENSE-APACHE'), `${heading}It is used here under Apache-2.0:\n\n${readFileSync(nonEmpty(join(installer, 'licenses/crates/Apache-2.0.txt'), 'Apache-2.0 crate licence'), 'utf8')}`);
    } else {
      const fallback = join(installer, 'licenses/crates', `${crate.name}.txt`);
      if (existsSync(fallback)) writeText(join(destination, 'LICENSE'), `${heading}\n${readFileSync(fallback, 'utf8')}`);
      else missing.push(`${crate.name}@${crate.version} (${crate.licence}, ${crate.repository})`);
    }
  }
  if (missing.length) throw new Error(`Missing licence text for Rust crates:\n${missing.sort().join('\n')}`);
  return unique.map(crate => `${crate.name}@${crate.version} ${crate.licence}`).sort();
}

/** pillow-heif names the library versions inside its wheel; the source list has to match them. */
export function checkPillowHeif(sitePackages, manifest = sourcesManifest().pillowHeif) {
  const info = join(sitePackages, `pillow_heif-${manifest.version}.dist-info`);
  const text = readFileSync(nonEmpty(join(info, 'licenses/LICENSES_bundled.txt'), `pillow-heif ${manifest.version} bundled libraries`), 'utf8');
  for (const [name, version] of Object.entries(manifest.libraries)) {
    if (!text.includes(`${name}/tree/${version}`)) throw new Error(`pillow-heif no longer bundles ${name} ${version}; update installer/sources.json`);
  }
}

export function copySourceNotices(components, sources, target) {
  for (const { name } of components) {
    const folder = join(sources, 'notices', name);
    if (!existsSync(folder) || !holdsTerms(filesUnder(folder), folder)) {
      throw new Error(`Missing licence text: ${name}. Run: node apps/desktop/installer/licenses.mjs sources <directory>`);
    }
    copyInto(filesUnder(folder), folder, join(target, name));
  }
}

export function sourceArchiveName(version) {
  return `XiaoGu-Studio-v${version}-gpl-sources.tar.gz`;
}

export function ownSourceArchiveName(version) {
  return `XiaoGu-Studio-v${version}-source.tar.gz`;
}

export function sourceOffer(manifest, version) {
  const line = item => `  ${item.name}: ${item.url} @ ${item.ref ?? `r${item.rev}`}`;
  const msys = (manifest.pillowHeif.msys2Recipes ?? []).map(
    item => `  ${item.name} (${item.pkgver}): ${item.url} @ ${item.ref} (PKGBUILD SHA-256 ${item.pkgbuildSha256})`,
  );
  const mb = manifest.mediabunny ? [
    '',
    `mediabunny ${manifest.mediabunny.coreVersion ?? '1.62.1'} (core, MPL-2.0) and @mediabunny/aac-encoder ${manifest.mediabunny.version} (MPL-2.0 wrapper; embedded WASM SHA-256 ${manifest.mediabunny.wasmSha256}, built from unmodified FFmpeg ${manifest.mediabunny.embeddedWasmFfmpegRef} under ${manifest.mediabunny.embeddedWasmLicense}, separate from FFmpeg ${manifest.ffmpeg.build})`,
    ...manifest.mediabunny.components.map(line),
  ] : [];
  return [
    'Corresponding source for this installer',
    '',
    'XiaoGu Studio is free software under the GNU General Public License, version 3 or later. These archives are',
    'published in the same place as the installer, at no extra charge:',
    '',
    `  ${ownSourceArchiveName(version)}: XiaoGu Studio itself, with its build scripts (scripts/build_windows.ps1).`,
    `  ${sourceArchiveName(version)}: the GPL and LGPL components listed below, with their build scripts.`,
    '',
    'Other libraries are used as published. The source archive of XiaoGu Studio pins each one, in package-lock.json,',
    'apps/desktop/package-lock.json and requirements.txt. Those exact versions are free to download from npm',
    '(registry.npmjs.org) and PyPI (pypi.org), which link to their source. The versions in this build are listed in',
    `XiaoGu-Studio-v${version}-sbom.cdx.json, and their licences under resources/runtime/licenses.`,
    '',
    `FFmpeg ${manifest.ffmpeg.build} (GPL version 3, built by BtbN/FFmpeg-Builds)`,
    `Binary archive: ${manifest.ffmpeg.binaryUrl}`,
    `SHA-256: ${manifest.ffmpeg.binarySha256}`,
    ...manifest.ffmpeg.components.map(line),
    '',
    `pillow-heif ${manifest.pillowHeif.version} binary libraries (x265 is GPL version 2 or later, libheif and libde265 are LGPL version 3 or later; used here under version 3)`,
    ...manifest.pillowHeif.components.map(line),
    ...(msys.length ? ['', 'Verified MSYS2 build recipes matching pillow-heif wheel DLL .BUILDINFO:', ...msys] : []),
    ...mb,
    '',
  ].join('\n');
}

export async function bundleLicences({ runtime, platform = process.platform, sources = process.env.OPENDIRECTOR_FFMPEG_SOURCES,
  cache = join(root, 'build/licence-cache') }) {
  const out = join(runtime, 'licenses');
  rmSync(out, { recursive: true, force: true });
  mkdirSync(out, { recursive: true });
  const pythonDirectory = join(runtime, 'python');
  const [distribution, extra] = readdirSync(pythonDirectory).filter(name => name.startsWith('cpython-'));
  if (!distribution || extra) throw new Error('Expected exactly one Python distribution in the runtime');
  const python = join(pythonDirectory, distribution);
  const library = platform === 'win32' ? join(python, 'Lib') : join(python, 'lib', readdirSync(join(python, 'lib')).find(name => /^python3\.\d+$/.test(name)));
  const sitePackages = join(library, 'site-packages');

  writeText(join(out, 'cpython/LICENSE.txt'), readFileSync(nonEmpty(join(platform === 'win32' ? python : library, 'LICENSE.txt'), 'CPython'), 'utf8'));
  for (const name of CPYTHON_LICENCES[platform]) {
    const file = nonEmpty(join(installer, 'licenses/cpython-standalone', `LICENSE.${name}.txt`), `Python runtime component ${name}`);
    writeText(join(out, 'cpython', basename(file)), readFileSync(file, 'utf8'));
  }
  const wheels = collectWheels(sitePackages, join(out, 'python'));
  const crates = await collectCrates(['uv', 'pydantic_core'].flatMap(name => sbomCrates(sitePackages, name)), join(out, 'rust'), cache);

  const bundled = join(sitePackages, 'opendirector/_bundled');
  const packages = npmClosure(['@earendil-works/pi-coding-agent', 'zod'], desktop);
  const npm = collectNpm(packages, join(out, 'npm'));
  for (const file of Object.values(INLINED)) {
    writeText(join(out, 'npm', file, 'LICENSE'), readFileSync(nonEmpty(join(installer, 'licenses/npm-inlined', `${file}.txt`), file), 'utf8'));
  }
  checkBundleReferences(join(bundled, 'pi/dist'), new Set([...packages.map(item => item.manifest.name), ...Object.keys(INLINED)]));

  // The web bundle, fonts, Three.js and Pi already carry their texts inside the wheel.
  for (const path of ['web/LICENSE', 'web/LICENSES/Apache-2.0.txt', 'web/LICENSE-EXCEPTIONS.md', 'web/NOTICE', 'web/THIRD_PARTY_LICENSES.txt', 'web/fonts/LICENSE.txt',
    'web/fonts/LICENSE-fusion-pixel.txt', 'web/assets/motion-templates/LICENSE', 'pi/LICENSE.pi']) nonEmpty(join(bundled, path), path);
  nonEmpty(join(runtime, 'bin/LICENSE.ffmpeg.txt'), 'FFmpeg');

  const version = JSON.parse(readFileSync(join(root, 'package.json'), 'utf8')).version;
  if (platform === 'win32') {
    const manifest = sourcesManifest();
    nonEmpty(join(runtime, 'bin/LICENSE.BtbN.txt'), 'BtbN FFmpeg build');
    if (!readFileSync(join(runtime, 'bin/LICENSE.ffmpeg.txt'), 'utf8').includes('GNU General Public License')) throw new Error('Expected the pinned GPL FFmpeg build');
    const banner = spawnSync(join(runtime, 'bin/ffmpeg.exe'), ['-version'], { encoding: 'utf8' });
    if (!banner.stdout?.includes(manifest.ffmpeg.build)) throw new Error(`FFmpeg is not the ${manifest.ffmpeg.build} build that installer/sources.json describes`);
    checkPillowHeif(sitePackages, manifest.pillowHeif);
    if (!sources) throw new Error('Set OPENDIRECTOR_FFMPEG_SOURCES to the directory written by: node installer/licenses.mjs sources <directory>');
    copySourceNotices([...manifest.ffmpeg.components, ...manifest.pillowHeif.components, ...(manifest.mediabunny?.components ?? [])], resolve(sources), join(out, 'native-sources'));
    const recipesDir = join(installer, 'msys2-recipes');
    if (existsSync(recipesDir)) copyInto(filesUnder(recipesDir), recipesDir, join(out, 'native-sources/msys2-recipes'));
    const winNoticesDir = join(installer, 'licenses/windows-notices');
    if (existsSync(winNoticesDir)) copyInto(filesUnder(winNoticesDir), winNoticesDir, join(out, 'windows-notices'));
    writeText(join(out, 'SOURCE-OFFER.txt'), sourceOffer(manifest, version));
  }

  writeText(join(out, 'README.txt'), [
    'Licence texts and notices for the third-party software in this installation.',
    'Electron and Chromium: LICENSE.electron.txt and LICENSES.chromium.html beside the application.',
    'Web interface: THIRD_PARTY_LICENSES.txt and fonts/ inside the bundled web files.',
    '', `Python distributions (${wheels.length}):`, ...wheels.map(item => `  ${item}`),
    '', `Node packages of the bundled agent and the desktop shell (${npm.length}):`, ...npm.map(item => `  ${item}`),
    '', `Rust crates compiled into uv and pydantic-core (${crates.length}):`, ...crates.map(item => `  ${item}`), '',
  ].join('\n'));
  const index = filesUnder(out).map(file => relative(out, file).replaceAll('\\', '/')).sort();
  writeFileSync(join(out, 'INDEX.txt'), index.join('\n') + '\n');
  return { wheels: wheels.length, npm: npm.length, crates: crates.length, files: index.length };
}

export function verifyPackaged(appOutDir, platform) {
  const resources = platform === 'darwin'
    ? join(appOutDir, `${readdirSync(appOutDir).find(name => name.endsWith('.app'))}/Contents/Resources`)
    : join(appOutDir, 'resources');
  const electron = platform === 'darwin' ? resources : appOutDir;
  nonEmpty(join(electron, 'LICENSE.electron.txt'), 'Electron');
  nonEmpty(join(electron, 'LICENSES.chromium.html'), 'Chromium');
  for (const name of ['OpenDirector/LICENSE', ...['LICENSE', 'LICENSE-EXCEPTIONS.md', 'NOTICE', 'TRADEMARKS.md', 'XIAOGU.md'].map(file => `XiaoGu Studio/${file}`)]) {
    nonEmpty(join(resources, 'licenses', name), name);
  }
  const bundle = join(resources, 'runtime/licenses');
  const index = readFileSync(nonEmpty(join(bundle, 'INDEX.txt'), 'licence bundle index'), 'utf8').split('\n').filter(Boolean);
  for (const path of index) nonEmpty(join(bundle, path), path);
  if (platform === 'win32' && !index.includes('SOURCE-OFFER.txt')) throw new Error('The Windows package has no source offer');
}

export default async function afterPack(context) {
  verifyPackaged(context.appOutDir, context.electronPlatformName);
  if (context.electronPlatformName === 'win32') verifyExtractors(join(context.appOutDir, 'resources/runtime'));
}

function command(name, args, cwd) {
  return spawnSync(name, args, { cwd, stdio: 'inherit' }).status === 0;
}

function must(name, args, cwd) {
  if (!command(name, args, cwd)) throw new Error(`${name} ${args.join(' ')} failed in ${cwd}`);
}

function fetchGit(url, ref, directory) {
  rmSync(directory, { recursive: true, force: true });
  mkdirSync(directory, { recursive: true });
  // Keep bytes as published: no line-ending conversion on Windows.
  must('git', ['init', '-q'], directory);
  must('git', ['config', 'core.autocrlf', 'false'], directory);
  must('git', ['config', 'core.longpaths', 'true'], directory);
  must('git', ['remote', 'add', 'origin', url], directory);
  if (command('git', ['fetch', '-q', '--depth', '1', 'origin', ref], directory)) must('git', ['checkout', '-q', 'FETCH_HEAD'], directory);
  else {
    must('git', ['fetch', '-q', '--tags', 'origin'], directory);
    must('git', ['checkout', '-q', ref], directory);
  }
}

function gitmodulePaths(directory) {
  const file = join(directory, '.gitmodules');
  return existsSync(file) ? [...readFileSync(file, 'utf8').matchAll(/^\s*path\s*=\s*(.+?)\s*$/gm)].map(match => match[1]) : [];
}

function sourceNotices(item, directory, target) {
  // Submodules and pinned dependencies are linked in too, so their texts travel with the component's.
  const nested = item.submodules === true ? gitmodulePaths(directory) : item.submodules
    || (item.deps ? ['third_party/glslang', 'third_party/spirv-tools', 'third_party/spirv-headers'] : []);
  rmSync(target, { recursive: true, force: true });
  mkdirSync(target, { recursive: true });
  const files = licenceFiles(directory, ['docs', 'xvidcore', 'trunk']);
  copyInto(files, directory, target);
  for (const path of nested) {
    const folder = join(directory, path);
    if (existsSync(folder)) copyInto(licenceFiles(folder), directory, target);
  }
  if (item.notice) {
    // Terms kept somewhere else, or only in a header comment. These are the named files, copied as published.
    const texts = item.notice.map(path => {
      const text = readFileSync(join(directory, path), 'utf8');
      const terms = /\.[ch]$/.test(path) ? /\/\*[\s\S]*?\*\//.exec(text)?.[0] : text;
      if (!terms) throw new Error(`No notice comment in ${path} of ${item.name}`);
      return `From ${path}:\n\n${terms}`;
    });
    writeText(join(target, 'LICENSE-from-source.txt'), texts.join('\n\n'));
  } else if (!holdsTerms(files, directory)) throw new Error(`No licence text in the source of ${item.name} (${directory})`);
}

/** Fetch every pinned source, keep its licence texts, and pack the archive to publish beside the installer. */
export function collectSources(output, only) {
  const manifest = sourcesManifest();
  const version = JSON.parse(readFileSync(join(root, 'package.json'), 'utf8')).version;
  const all = [...manifest.ffmpeg.components, ...manifest.pillowHeif.components, ...(manifest.mediabunny?.components ?? [])];
  const failed = [];
  for (const item of only ? all.filter(item => only.includes(item.name)) : all) {
    const directory = join(output, 'src', item.name);
    const done = join(output, 'done', `${item.name}-${item.ref ?? item.rev}`);
    if (existsSync(done)) {
      // A stale completion marker is not evidence that its corresponding source is still present.
      if (!existsSync(directory) || !statSync(directory).isDirectory() || !readdirSync(directory).length) {
        throw new Error(`Corresponding source cache is incomplete for ${item.name}; restore the source or remove its stale completion marker before retrying`);
      }
      continue;
    }
    console.log(`== ${item.name}`);
    try {
      if (item.type === 'svn') {
        rmSync(directory, { recursive: true, force: true });
        mkdirSync(dirname(directory), { recursive: true });
        // svn.xvid.org asks for the public "anonymous" user with an empty password; the others ignore it.
        must('svn', ['export', '-q', '--non-interactive', '--no-auth-cache', '--username', 'anonymous', '--password', '', '--ignore-externals', `${item.url}@${item.rev}`, directory], output);
      } else {
        fetchGit(item.url, item.ref, directory);
        if (item.submodules) {
          const paths = item.submodules === true ? [] : ['--', ...item.submodules];
          must('git', ['submodule', 'init', ...paths], directory);
          // Some .gitmodules still name a host that no longer serves the repository.
          for (const [name, url] of Object.entries(item.submoduleUrls ?? {})) must('git', ['config', `submodule.${name}.url`, url], directory);
          must('git', ['submodule', 'update', '--init', '--recursive', '--depth', '1', ...paths], directory);
        }
        if (item.deps) {
          // shaderc pins its dependencies in DEPS; read the revisions instead of running its script.
          const deps = readFileSync(join(directory, 'DEPS'), 'utf8');
          for (const [key, repo, folder] of [['glslang_revision', 'glslang', 'glslang'], ['spirv_tools_revision', 'SPIRV-Tools', 'spirv-tools'], ['spirv_headers_revision', 'SPIRV-Headers', 'spirv-headers']]) {
            const revision = new RegExp(`'${key}':\\s*'([0-9a-f]{40})'`).exec(deps)?.[1];
            if (!revision) throw new Error(`shaderc DEPS has no ${key}`);
            fetchGit(`https://github.com/KhronosGroup/${repo}.git`, revision, join(directory, 'third_party', folder));
          }
        }
        // rav1e is linked with its crates, so they are part of its source.
        if (item.cargo) must('cargo', ['vendor', 'vendor'], directory);
      }
      sourceNotices(item, directory, join(output, 'notices', item.name));
      for (const found of [directory, ...(item.submodules || item.deps ? readdirSync(directory, { recursive: true }).map(path => join(directory, path)) : [])]) {
        if (basename(found) === '.git') rmSync(found, { recursive: true, force: true });
      }
      rmSync(join(directory, '.git'), { recursive: true, force: true });
      writeText(done, 'ok\n');
    } catch (error) {
      failed.push(`${item.name}: ${error.message}`);
    }
  }
  if (failed.length) throw new Error(`Corresponding source is incomplete:\n${failed.join('\n')}`);
  if (only) return null;
  const recipesDir = join(installer, 'msys2-recipes');
  if (existsSync(recipesDir)) copyInto(filesUnder(recipesDir), recipesDir, join(output, 'src/msys2-recipes'));
  writeText(join(output, 'src/SOURCE-OFFER.txt'), sourceOffer(manifest, version));
  const archive = sourceArchiveName(version);
  // Pack the pinned manifest, not unrelated source directories left by older builds.
  const entries = all.map(item => `src/${item.name}`);
  if (existsSync(recipesDir)) entries.push('src/msys2-recipes');
  entries.push('src/SOURCE-OFFER.txt');
  must('tar', ['-czf', archive, ...entries], output);
  return join(output, archive);
}

/** GPL version 3 asks for the source of this application too. It has to be the source that was built. */
export function packOwnSource(output, source = root) {
  const git = (...args) => spawnSync('git', args, { cwd: source, encoding: 'utf8' });
  const status = git('status', '--porcelain');
  if (status.status !== 0) throw new Error('Build the version to publish from a git checkout, so that its exact source can be packed.');
  if (status.stdout.trim()) throw new Error(`Commit these changes first; the source archive would not match the installer:\n${status.stdout}`);
  const { version } = JSON.parse(readFileSync(join(source, 'package.json'), 'utf8'));
  const archive = join(output, ownSourceArchiveName(version));
  mkdirSync(output, { recursive: true });
  must('git', ['archive', '--format=tar.gz', `--prefix=XiaoGu-Studio-v${version}/`, '-o', archive, 'HEAD'], source);
  return archive;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [action, target, ...only] = process.argv.slice(2);
  if (action === 'sources' && target) {
    mkdirSync(resolve(target), { recursive: true });
    const archive = collectSources(resolve(target), only.length ? only : null);
    console.log(archive ? `Source archive: ${archive}` : 'Selected sources collected; no archive written for a partial run.');
  } else if (action === 'own-source' && target) console.log(`Source archive: ${packOwnSource(resolve(target))}`);
  else if (action === 'bundle' && target) console.log(await bundleLicences({ runtime: resolve(target) }));
  else {
    console.error('Usage: node installer/licenses.mjs sources <directory> [component...] | own-source <directory> | bundle <runtime>');
    process.exit(2);
  }
}
