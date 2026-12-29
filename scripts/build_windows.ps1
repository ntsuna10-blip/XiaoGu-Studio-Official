# Builds the XiaoGu Studio installer on Windows 11 x64, in the same order as the upstream release job.
# Added for XiaoGu Studio; based on OpenDirector (Apache-2.0).
#
#   powershell -File scripts\build_windows.ps1
#
# Use Windows 11 x64, Node 24.22.1 or later 24.x with npm, uv, git, svn, cargo and about 12 GB free.
# A clean build needs network access. The media fetch uses curl.exe and Expand-Archive.
# uv stages Python 3.12 in the desktop runtime. Keep both root and desktop npm lockfiles,
# requirements.txt, LICENSE, LICENSES, LICENSE-EXCEPTIONS.md, NOTICE, TRADEMARKS.md and XIAOGU.md in the source tree.
# Build from a clean copy outside any active production workspace. It installs nothing on the system,
# starts no model and stops at the first failure. The files to publish are in apps\desktop\build\publish.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

function Invoke-Step([string] $Name, [scriptblock] $Command) {
    Write-Host "== $Name"
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "$Name failed (exit $LASTEXITCODE)" }
}

$nodeVersion = [version]((node --version).Trim().TrimStart('v'))
if ($nodeVersion.Major -ne 24 -or $nodeVersion -lt [version]'24.22.1') { throw 'Use Node 24.22.1 or later 24.x (see .nvmrc).' }
Invoke-Step 'uv' { uv --version }
Invoke-Step 'Version' { node scripts/product-version.mjs }

$media = Join-Path $root 'build\media'
if (-not (Test-Path (Join-Path $media 'bin\ffprobe.exe'))) {
    & (Join-Path $root 'apps\desktop\scripts\ffmpeg-win\fetch.ps1') $media
}
$env:OPENDIRECTOR_FFMPEG_DIR = Join-Path $media 'bin'
$env:CSC_IDENTITY_AUTO_DISCOVERY = 'false'

Invoke-Step 'Desktop dependencies' { npm ci --prefix apps/desktop }
Invoke-Step 'Desktop tests' { npm test --prefix apps/desktop }
# GPL/LGPL corresponding source for FFmpeg and pillow-heif: published beside the installer, and the
# installer takes its notices from it. Needs git, svn and cargo. Finished components are not fetched again.
$sources = Join-Path $root 'build\gpl-sources'
Invoke-Step 'Corresponding source' { node apps/desktop/installer/licenses.mjs sources $sources }
$env:OPENDIRECTOR_FFMPEG_SOURCES = $sources
Invoke-Step 'Runtime' { npm run prepare:runtime --prefix apps/desktop }
Invoke-Step 'Installer' { npm run pack:windows --prefix apps/desktop }
Invoke-Step 'Smoke test' { node apps/desktop/scripts/smoke.mjs 'apps/desktop/build/win-unpacked/XiaoGu Studio.exe' }

$package = Get-Content -LiteralPath 'apps\desktop\package.json' -Raw -Encoding UTF8 | ConvertFrom-Json
$name = $package.build.nsis.artifactName.Replace('${version}', $package.version).Replace('${arch}', 'x64').Replace('${ext}', 'exe')
$installer = Join-Path $root "apps\desktop\build\$name"
$hash = (Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash.ToLowerInvariant()
[IO.File]::WriteAllText("$installer.sha256", "$hash  $name" + [Environment]::NewLine, [Text.Encoding]::ASCII)
Write-Output "$hash  $name"
$version = $package.version
$sourceName = "XiaoGu-Studio-v$version-gpl-sources.tar.gz"
$publish = Join-Path $root 'apps\desktop\build\publish'
New-Item -ItemType Directory -Force -Path $publish | Out-Null
Copy-Item -LiteralPath $installer, "$installer.sha256", (Join-Path $sources $sourceName) -Destination $publish
Copy-Item -LiteralPath (Join-Path $root 'apps\desktop\runtime\licenses\SOURCE-OFFER.txt') -Destination $publish
$sourceHash = (Get-FileHash -LiteralPath (Join-Path $publish $sourceName) -Algorithm SHA256).Hash.ToLowerInvariant()
[IO.File]::WriteAllText((Join-Path $publish "$sourceName.sha256"), "$sourceHash  $sourceName" + [Environment]::NewLine, [Text.Encoding]::ASCII)
# Some crate notices predate the ZIP timestamp range and break Compress-Archive.
# Windows bsdtar preserves their contents without changing the installed files.
$archive = Join-Path $publish "XiaoGu-Studio-v$version-licences.zip"
$unpacked = Join-Path $root 'apps\desktop\build\win-unpacked'
Invoke-Step 'Licence archive' {
    tar.exe -a -cf $archive LICENSE LICENSES LICENSE-EXCEPTIONS.md NOTICE TRADEMARKS.md -C $unpacked LICENSE.electron.txt LICENSES.chromium.html -C (Join-Path $unpacked 'resources\runtime') licenses
}
$bill = Join-Path $publish "XiaoGu-Studio-v$version-sbom.cdx.json"
Invoke-Step 'Bill of materials' { node apps/desktop/installer/sbom.mjs apps/desktop/runtime $bill $installer }
# GPL version 3: the source of XiaoGu Studio itself goes beside the installer. Needs a git checkout with nothing uncommitted.
Invoke-Step 'Own source' { node apps/desktop/installer/licenses.mjs own-source $publish }
$ownName = "XiaoGu-Studio-v$version-source.tar.gz"
$ownHash = (Get-FileHash -LiteralPath (Join-Path $publish $ownName) -Algorithm SHA256).Hash.ToLowerInvariant()
[IO.File]::WriteAllText((Join-Path $publish "$ownName.sha256"), "$ownHash  $ownName" + [Environment]::NewLine, [Text.Encoding]::ASCII)
Write-Output "Publish together: $publish"
