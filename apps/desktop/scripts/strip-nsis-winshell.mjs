// XiaoGu Studio — modified from OpenDirector v0.1.10 (Apache-2.0).
// Strips WinShell:: plug-in calls from electron-builder 26.18.0 NSIS templates
// so neither the installer nor the embedded uninstaller bundles WinShell.dll.
// Native NSIS Start Menu / Desktop shortcut creation and deletion remain intact.
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const desktopDir = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const ebPkgPath = join(desktopDir, 'node_modules/electron-builder/package.json');
const ebVersion = JSON.parse(readFileSync(ebPkgPath, 'utf8')).version;
if (ebVersion !== '26.18.0') {
  throw new Error(`Expected electron-builder 26.18.0, found ${ebVersion}`);
}

const templatesRoot = join(desktopDir, 'node_modules/app-builder-lib/templates/nsis');
const targets = [
  {
    rel: 'include/installer.nsh',
    originalSha: '0e319437dd01dcbf911f3f48f664fde0cefbaef704f1cdb1739f63d563f5d4a0',
    expectedRemovals: 7,
    expectedStrippedLines: 240,
  },
  {
    rel: 'uninstaller.nsh',
    originalSha: '9ee2dac4593478083e8aa6f8487287ce9401006ccd50ecc538871d133ea4a42c',
    expectedRemovals: 3,
    expectedStrippedLines: 260,
  },
];

const sha256 = buf => createHash('sha256').update(buf).digest('hex');

for (const target of targets) {
  const fullPath = join(templatesRoot, target.rel);
  const raw = readFileSync(fullPath);
  const currentSha = sha256(raw);
  const text = raw.toString('utf8');

  if (currentSha === target.originalSha) {
    let removed = 0;
    const stripped = text.replace(/^.*WinShell::.*(?:\r?\n|$)/gm, () => {
      removed += 1;
      return '';
    });
    if (removed !== target.expectedRemovals) {
      throw new Error(`${target.rel}: expected to remove ${target.expectedRemovals} WinShell:: lines, removed ${removed}`);
    }
    if (stripped.includes('WinShell')) {
      throw new Error(`${target.rel}: unexpected WinShell reference remained after stripping`);
    }
    const outBuf = Buffer.from(stripped, 'utf8');
    writeFileSync(fullPath, outBuf);
    console.log(`strip-nsis-winshell: patched ${target.rel} (-${removed} lines, sha256=${sha256(outBuf)})`);
  } else if (!text.includes('WinShell') && text.split(/\r?\n/).filter((_, i, a) => i < a.length - 1 || a[i] !== '').length === target.expectedStrippedLines) {
    console.log(`strip-nsis-winshell: already stripped ${target.rel} (lines=${target.expectedStrippedLines}, sha256=${currentSha})`);
  } else {
    throw new Error(`${target.rel}: unexpected SHA-256 ${currentSha} (expected ${target.originalSha}); refusing to patch`);
  }
}
