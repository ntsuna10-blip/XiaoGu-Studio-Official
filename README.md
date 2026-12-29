<!-- Modified for XiaoGu Studio; based on OpenDirector v0.1.10 (Apache-2.0). -->
# XiaoGu Studio 1.0.0

**XiaoGu Studio** is a local-first AI filmmaking workspace for editing, review, and complete audiovisual export. It is a personal, modified derivative of [OpenDirector](https://github.com/ThinkFlowLab/OpenDirector) v0.1.10 and is not affiliated with or endorsed by ThinkFlowLab or the OpenDirector contributors.

XiaoGu uses one local Project Host, one project/data contract, a native CLI/API and the existing responsive browser interface across clients. Linux x86-64 is the verified release platform. A Windows x64 native installer, if built on a reliable native runner and delivered, is a separately labeled unsigned candidate until Windows 11 installation is verified. macOS, Android, iPhone and iPad can use the existing browser interface on a compatible authorized host; native packages and mobile-browser/PWA acceptance are not claimed. No GPU generation support is implied.

[Release and traditional Chinese guide / 繁體中文（臺灣）](XIAOGU.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [Upstream Chinese README](README.zh-CN.md)

## Verified Linux capabilities

The 1.0 release-candidate code was tested on x86-64 Linux, using Python 3.12.16 and 3.13.18 in independent clean environments:

- Native installed CLI, local HTTP service, bundled browser interface and OpenCode 1.19.5 loaded successfully.
- Clean installation, dependency check, application uninstall and offline reinstallation succeeded; all 11 files in the isolated test project remained byte-identical.
- Native recovery and complete production export worked on a real existing project: 23 unique resources, 21 visual clips, and four audio tracks. In a two-CPU cloud Linux runtime with 12.67 GB RAM, Chromium exported a 107.520-second, 1280×720 H.264 video at 24 fps (2,580 frames), with stereo AAC at 48 kHz; process exit 0 and full FFmpeg decoding passed. This was CPU production and technical acceptance, not GPU generation, final artistic adoption, or publication of the private film.
- Project management, persisted timeline, separate audio, subtitles, cancellation and retry were also exercised on CPU test inputs. Existing language options include English, Traditional Chinese (Taiwan), Simplified Chinese, Japanese and Korean (the last two beta).

Earlier Windows/RTX 5070 measurements belong to the historic `.2` build and external engine runs, not verified 1.0 features or minimum hardware requirements; see [the guide](XIAOGU.md#verification-status). No owner-approved public film or official showcase account is claimed here.

## One workspace, multiple devices

| Client | Entry point and current evidence |
| --- | --- |
| Linux x86-64 | Native wheel, CLI/API and local Web. Clean installation and real CPU production/export verified on release-candidate code. |
| Windows 11 x64 | The existing NSIS/Electron route remains available in source; any 1.0 unsigned native candidate needs actual Windows-specific acceptance. A Windows cloud-runner build is not proof of Win11 desktop operation. |
| macOS | Use the Web client on an authorized host; a native package is optional and has not been validated for 1.0. |
| Android, iPhone and iPad | Prefer the same responsive Web client (including Safari where applicable). Remote access, touch/media behavior and any browser-installed/home-screen/PWA behavior have not been validated here; no APK/IPA is claimed. |

Keep one authoritative project and original assets on a compatible host; use its native CLI/API or Web to enter any supported production stage. Existing engines, compatible native assets and non-linear workflows are not artificially restricted, but individual model, hardware, format and feature abilities require evidence. For intentional remote access use only the existing [single-owner private HTTPS/LAN or authenticated SSH entry](docs/guides/local-models.md#single-owner-lan-preview-on-linux), not an anonymous public API; keep credentials and native execution with the authorized owner. See [cross-device access](XIAOGU.md#cross-device-access).

## Install on Linux

Use the wheel and its checksum from the approved release artifacts. It requires Python, an external FFmpeg/ffprobe installation, and a compatible Linux x86-64 system. The tested Python versions are listed above; no broader ABI guarantee is made.

```sh
sha256sum -c opendirector-1.0.0-py3-none-linux_x86_64.whl.sha256
python3 -m venv .venv
.venv/bin/python -m pip install ./opendirector-1.0.0-py3-none-linux_x86_64.whl
.venv/bin/python -m pip check
ffmpeg -version
ffprobe -version
.venv/bin/opendirector serve --port 8000
```

Open <http://127.0.0.1:8000>. Read [installation, backup, and rollback details](XIAOGU.md#install) before opening a production workspace. No model weight or API key is installed with the wheel. Configure a model separately only when needed; external services may have charges and terms of their own.

## Licence and source

XiaoGu Studio uses [GPL-3.0-or-later](LICENSE) with the original OpenDirector portions retained under [Apache-2.0](LICENSES/Apache-2.0.txt) and their [NOTICE](NOTICE). Commercial use and paid redistribution are permitted under the applicable licences; the [project's output permission](LICENSE-EXCEPTIONS.md) and [trademark policy](TRADEMARKS.md) are separate. Models and third-party assets retain their own terms. The Linux wheel bundles separately licensed Web JavaScript, AAC WebAssembly, fonts, and the agent executable; the full applicable notices and corresponding source must accompany the offered binary. The operator's system FFmpeg and Python dependencies are separately installed.

## Security

Report suspected vulnerabilities privately as described in [SECURITY.md](SECURITY.md), without credentials or private media.
