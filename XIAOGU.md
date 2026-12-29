<!-- Added for XiaoGu Studio; based on OpenDirector (Apache-2.0). -->
# XiaoGu Studio 1.0.0

XiaoGu Studio is a personal, modified version of [OpenDirector](https://github.com/ThinkFlowLab/OpenDirector)
v0.1.10, using the same Project Host, native CLI/API, project contract and responsive Web interface across clients. Linux x86-64 is the verified native release platform; Windows x64 native packaging remains a target for a separately labeled candidate, not verified Windows 11 support. It is **not affiliated with or endorsed by** ThinkFlowLab or the
OpenDirector contributors. From 1.0.0 it is free software under GPL-3.0-or-later (`LICENSE`); the parts from
OpenDirector stay under Apache-2.0 (`LICENSES/Apache-2.0.txt`, `NOTICE`). The wheel includes separately licensed third-party software; see [Licences](#licences).

[繁體中文（臺灣）](#繁體中文臺灣)

## Version and compatibility

Version `1.0.0` uses one product version across native package candidates and clients. Versions follow
[SemVer 2.0](https://semver.org/): from 1.0.0 on, a change that breaks an existing project, a documented `opendirector`
command or its `--json` output, or the local HTTP API needs a new major version.

| Where | Shown as |
| --- | --- |
| App, `opendirector version`, local API, Python wheel filename | `1.0.0` |
| Python package metadata (PEP 440) | `1.0.0` |
| Numeric Windows file version (reference only; not verified for this release) | `1.0.0.0` |
| Modified from | OpenDirector `0.1.10` |

The historic desktop application ID (`studio.xiaogu.desktop`) and project format are retained. Windows in-place upgrade has not been tested for 1.0. Use a separate Linux environment and a verified copy of any existing workspace. The version is set in one place, the root `package.json`
(`node scripts/product-version.mjs --set <version>`); the build stops if another file differs.

## Verification status

**1.0 release-candidate Linux verification:** x86-64, Python 3.12.16/3.13.18, clean installation, compatible dependencies, local Web/CLI/API, bundled OpenCode 1.19.5, and safe uninstall/reinstall with an unchanged 11-file test project. Actual existing-project import recovered 23 unique resources, 21 visual clips and four audio tracks. The CPU-only two-core cloud runtime (12.67 GB RAM) rendered a 107.520-second 1280×720 H.264 export at 24 fps (2,580 frames), AAC 48 kHz stereo, native process exit 0 and full FFmpeg decode. This is a technical production closure, not a new model-generation or artistic-approval claim.

The historical Windows and external engine observations below are from `.2` and separate native runs, **not** verified 1.0 Windows/GPU capabilities.

**Tested reference hardware** (observed test environment, not a minimum requirement): Windows 11 x64 / WSL2, AMD Ryzen 7 7700, 64 GB RAM, NVIDIA GeForce RTX 5070 (12 GB VRAM).

**Public showcase status:** No owner-approved, publicly licensed finished film or official showcase account is claimed.

### XiaoGu Studio `.2` desktop app

| Item | Status |
| --- | --- |
| Windows installer (build and install) | Verified on Windows 11 x64 (unsigned NSIS installer, `win-unpacked` + SHA-256). |
| Windows smoke & link-import tests | Verified on Windows 11 (`smoke.mjs` cold launch, 5 locales + preference restore, canvas/media/fullscreen, reopen; `windows_link_import.py` 3/3). |
| Comfy online image | Previously verified with a real online job. |
| Local GPU submission | This desktop app cannot submit local GPU jobs directly. External native workflows require explicit owner authorization and remain separate from the public installer. |
| Acceptance with existing works | Verified on copies of 11 projects, including a saved edit with 5 audio tracks and 12 subtitle cues. |

### External native engine reference observations (not bundled in `.2`)

These measurements were observed in separate local/cloud native runtimes and are distinct from the `.2` desktop installer itself:

- **Local ComfyUI 0.50 — Wan2.2 I2V A14B (dual-expert FP8, 13.313 GiB each, UMT5 FP8, Wan2.1 VAE):** Two runs at 832x480, 81 frames @ 16 fps, 20 steps (10+10), 856.6 s / 840.2 s, NativeDynamic async 2 streams, 25,870 MB pinned host memory (peak VRAM: unknown).
- **Local native — LTX 2.5 22B distill INT8 ConvRot (20.027 GiB, mixed F32/BF16/I8, Gemma4 12B INT8/BF16, BF16 AV VAE):** Verified video + latent outputs at 960x544 @ 24 fps for 5 s / 10 s / 10 s configs in 41.6 s / 100.1 s / 89.9 s (exact frame count / peak VRAM: unknown).
- **Local native — Drama3 35B FP8:** Verified audio generation (two segments in 51.4 s / 55.2 s; four candidate FLAC takes in 99.9 s, pending artistic review).
- **Cloud L4 — Wan FP16 dual-14B (four weights totaling 68,776,044,287 B):** Verified cloud output; not a same-hardware benchmark against local FP8.
- **Other local models:** H3, Qwen, and SeedVR2 were only checked for installation/static wiring on this GPU (end-to-end generation not verified); MAGI-2 weights are stored locally but not loaded.

Recovering historical outputs does not run a new job. The optional connector supports receipt recovery, status checks, cancellation and opening the owner’s sign-off page. Opening the page does not grant approval.

## What changed from OpenDirector v0.1.10

- **Separate app.** Own name and desktop application ID. Linux uses a separate environment and explicit workspace root; the historical Windows directory (`%APPDATA%\XiaoGu Studio`) is retained in the source, not automatically migrated.
- **Languages.** English by default, with Traditional Chinese (Taiwan), Simplified Chinese, Japanese (Beta) and
  Korean (Beta). Untranslated Beta text shows in English. Each project records its original creative language.
- **Status & Repair.** One place to stop, cancel or hold work started in the app, and to continue it. A stop
  survives a restart. Known faults that can be undone can be repaired. The same actions exist as
  `opendirector care`, which refuses assistant sessions.
- **Online allowance.** Jobs sent to online services need a count you set yourself; it starts at zero. It limits the
  number of jobs, not the cost.
- **Comfy online image model** (`bfl/flux-2-pro`), using your own API key.
- **Review and editing.** A/B review at original speed with sound, SRT subtitle import and export, swapping one
  timeline clip for a new take, 256 kbit/s audio on video export, and timing and colour fixes in export.
- **Optional local connector.** Recovering a take from a receipt and opening a sign-off page need a connector that
  is **not included**. Without it these controls report that they are not connected.
- **Packaging.** Licence texts accompany the applicable components, and required corresponding source accompanies any distributed binary.

### Changed files without an in-file notice

Apache-2.0 section 4(b) asks changed files to say so. Source files carry a one-line notice. The files without
one are listed here.

| File | Change |
| --- | --- |
| `LICENSE` | Replaced; the Apache-2.0 text is now `LICENSES/Apache-2.0.txt` |
| `NOTICE` | Modified (its text says so) |
| `package.json` | Modified |
| `apps/desktop/package.json` | Modified (its `description` also says so) |
| `apps/desktop/package-lock.json` | Modified (generated version metadata) |
| `apps/web/artwork.json` | Modified |
| `apps/web/src/contracts/creation.schema.json` | Modified (generated) |
| `apps/web/src/features/providers/modelBrands.json` | Modified |
| `scripts/i18n-baseline.json` | Modified |
| `apps/desktop/installer/sources.json` | Added |
| `docs/guides/assets/first-open-en-US.png` | Added |
| `apps/web/src/assets/welcome/canvas-preview.svg` | Added |
| `apps/web/src/features/care/xiaogu-icons.svg` | Added |
| `.dockerignore` | Modified |
| `.github/workflows/desktop-release.yml` | Modified |
| `CONTRIBUTING.md` | Modified |
| `MANIFEST.in` | Modified |
| `README.zh-CN.md` | Modified |
| `apps/api/src/opendirector_api/motion.py` | Modified |
| `apps/desktop/tests/host.test.mjs` | Modified |
| `apps/web/src/contracts/ruleFacts.generated.ts` | Modified (generated) |
| `apps/web/src/features/assistant/questionAnswerDrafts.ts` | Modified |
| `apps/web/src/features/canvas/CharacterWorkshopEditor.tsx` | Modified |
| `apps/web/src/features/canvas/workshopResults.ts` | Modified |
| `apps/web/webNotices.ts` | Modified |
| `package-lock.json` | Modified (generated) |
| `packages/core/src/opendirector/application/motion/motion_director_agent.py` | Modified |
| `packages/core/src/opendirector/domain/creation/character_workshop.py` | Modified |
| `packages/core/src/opendirector/domain/rule_facts.py` | Modified |
| `packages/core/src/opendirector/media/download_worker.py` | Modified |
| `pyproject.toml` | Modified |
| `tests/python/agent/test_assistant_conversations.py` | Modified |
| `tests/python/ci/test_ci_scope.py` | Modified |
| `tests/python/creation/test_character_workshop.py` | Modified |
| `tests/web/agent/questionAnswerDrafts.test.ts` | Modified |
| `tests/web/creation/canvasRebase.test.ts` | Modified |
| `apps/web/src/assets/welcome/canvas-en-US.webp` | Removed |
| `apps/web/src/assets/welcome/canvas-zh-CN.webp` | Removed |

The files under `apps/desktop/installer/licenses/` other than `PROVENANCE.md` are unchanged third-party texts.

## Install

Linux x86-64, using the release wheel `opendirector-1.0.0-py3-none-linux_x86_64.whl`. Python 3.12.16 and 3.13.18 were tested; other platforms/ABI versions are not implied. Install FFmpeg and ffprobe separately (H.264 export needs libx264). Verify the release checksum before installing.

```sh
sha256sum -c opendirector-1.0.0-py3-none-linux_x86_64.whl.sha256
python3 -m venv .venv
.venv/bin/python -m pip install ./opendirector-1.0.0-py3-none-linux_x86_64.whl
.venv/bin/python -m pip check
ffmpeg -version
ffprobe -version
.venv/bin/opendirector serve --port 8000
```

Open <http://127.0.0.1:8000>. Use `OPENDIRECTOR_ROOT` with an explicit, existing absolute directory when keeping a separate production workspace. No model or API key is included. The optional model and online services need your own setup and authorization. Any 1.0 Windows unsigned NSIS installer is a distinct candidate, not a verified Windows 11 installation.

## Cross-device access

The existing local Project Host manages one project, its native assets and workflow/edition state. Use its CLI, supported API or responsive Web interface; do not copy simultaneously writable workspaces or impose a fixed production sequence. Linux x86-64 is verified. Windows x64 uses the existing native desktop route, subject to actual build and desktop acceptance. macOS can use the existing browser client on an authorized host; an independently validated native package is optional. Android, iPhone and iPad similarly use the same Web client (Safari where applicable). There is no separately verified APK/IPA, mobile PWA installation, offline browser production, or full mobile/Safari codec/interaction acceptance. Use the compatible host for actual model, GPU, render and storage work; supported formats and engine abilities must be checked against real evidence.

Local `opendirector serve --port 8000` is loopback-only. The existing [single-owner private LAN/SSH preview](docs/guides/local-models.md#single-owner-lan-preview-on-linux) is an opt-in remote entry for an isolated workspace, not public hosting. Its native `python -m opendirector_api.lan` accepts only a private IPv4 address (RFC 1918); configure a trusted TLS certificate for that address, protect the key/password file, and use a dedicated unprivileged host account. It requires HTTP Basic authentication on every request and checks scheme, exact Host and Origin, cross-site requests, and the existing API request header. The existing SSH option retains authentication and limits the HTTP endpoints to loopback. Do not expose an anonymous API, disable authentication, publish credentials, loosen origins, or bypass certificate verification. Only a trusted authorized owner can use this entry; it controls the whole workspace. No new management service is needed. Remote/mobile use is a supported design entry to be validated per environment, not an already completed cross-platform acceptance claim.

## Upgrade

1. Quit the service.
2. Copy the workspace (default `~/.opendirector`, or the explicitly selected root) to a separate backup and verify it. Use the existing `scripts/accept_upgrade.py --workspace <path> --backup <separate-path>` on a copy.
3. Keep the old environment and wheel available. Install 1.0 in a new virtual environment and first open a verified workspace copy. Dependencies, model data and credentials are not part of this wheel.

Uninstall/reinstallation was tested against an isolated workspace: all 11 project files were byte-identical after removing and restoring the wheel. Do not remove the workspace while uninstalling the package.

## Going back

1. Quit the app and make a new copy as above. **`0.1.10-xiaogu.2` and OpenDirector 0.1.10 keep five workshop
   candidates and five prompt drafts per segment, and remove the older ones the next time you generate.** A `.canvas`
   or timeline export does not replace this copy.
2. Use a separate environment with the earlier version; do not assume the older app can read projects created by 1.0.
3. Work on a copy there. To come back, use the same command with the two folders swapped, into a new folder.

A check on a small synthetic workspace (`scripts/accept_upgrade.py`, run on Linux) showed that projects that
existed before the upgrade still open in OpenDirector 0.1.10, also after editing in this version. It also compares
conversations, memory, the library, settings, skills, model entries, sound tracks, subtitles and workshop history. **Projects newly
created in this version do not open in OpenDirector 0.1.10.** To take such work back, export it as `.canvas` first;
importing that file into the old version has not been verified. Older versions also do not know the Comfy image
model setting. Run the same check on a copy of your own workspace before relying on it.

## Build

The 1.0 Linux wheel uses the existing PEP 517 backend on x86-64 Linux. Use a clean source tree, Python 3.11 or newer (3.12 and 3.13 tested for installation), Node 24.22.1 or later 24.x, and pinned package lock files. From the exact source for the release:

```sh
python -m pip install build
OPENDIRECTOR_RELEASE_WHEEL=1 python -m build --wheel --outdir release-wheels
node scripts/product-version.mjs
```

The backend runs `npm ci` and builds the bundled Web assets and OpenCode. An existing exact npm cache can be used in offline mode. The existing Windows PowerShell/NSIS packaging path remains the native candidate build route. Any output requires the same exact source and product version, isolated native Windows runner evidence and separate applicable licensing. It is not part of the completed Linux acceptance claim.

## Checks

```sh
npm ci
npm ci --prefix apps/desktop
npm test
npm run build
npm run check:i18n
npm test --prefix apps/desktop
python scripts/generate_contracts.py --check
python -m pip install -r requirements.txt OpenCC==1.4.2
python scripts/build_zh_tw.py --check
python -m pytest tests/python -n 4
python scripts/accept_upgrade.py --old <OpenDirector 0.1.10 source> --new .
```

`build_zh_tw.py --check` currently reports that the Traditional Chinese catalogue is out of date: the committed
wording differs from what the script produces.

## Known limits

The historical Windows link import did not support ABEMA, Dailymotion (including embeds), Dangal Play, Loco, NFL and team video pages, Shahid, ICI TOU.TV, Videa/Videakid, Weverse and Wykop. The corresponding extractors are replaced with URL matchers that refuse extraction. The Linux wheel uses a separately installed yt-dlp dependency; do not assume the Windows-specific restriction is applied there. Import only authorized files.

[yt-dlp 2026.11.23](https://github.com/yt-dlp/yt-dlp/tree/2026.11.23) · [Unlicense](apps/desktop/installer/yt-dlp/LICENSE). The installed text is in `resources/runtime/licenses/python/yt_dlp-2026.11.23/licenses/LICENSE`.

- Linux x86-64 is the verified release platform. Windows candidate packaging, macOS native installation, Android/iPhone/iPad browser interactions, mobile PWA behavior, GPU generation and broader ABI support remain separate unverified scopes. There are no automatic updates.
- Japanese and Korean are Beta.
- Stopping covers work started in this app. A remote service may keep running, and charging for, a job it accepted.
- The online allowance does not know prices.
- Linux uses system-provided FFmpeg/ffprobe and separately installed Python dependencies. The historical Windows BtbN download is not part of this Linux wheel.

## Licences

These are engineering findings, not legal advice.

**XiaoGu Studio itself**

- From 1.0.0: GPL-3.0-or-later for XiaoGu Studio as a whole and for its own changes. Commercial use, changes and paid
  copies are allowed. Whoever distributes a copy or a changed version offers its source under the same licence.
- OpenDirector's code stays under Apache-2.0. Apache-2.0 code can be part of a GPL version 3 work; it cannot be part of
  a GPL version 2 work. `plugins/deepseek-harness` and the motion runtime stay under Apache-2.0 as a whole.
- What you create is yours. `LICENSE-EXCEPTIONS.md` also covers the template files that an export carries.
- The name and logo are separate from the licence: `TRADEMARKS.md`.
- `0.1.10-xiaogu.1` and `0.1.10-xiaogu.2` were released under Apache-2.0, and copies of them stay under it.
- Models are not part of the wheel. Their terms apply to the models you choose, not to XiaoGu Studio.

**Linux bundled components**

The wheel contains the product licence, original Apache notice, Web component notices, font notices, OpenCode licence and AAC WASM FFmpeg notices under `licenses/FFmpeg-aac-wasm/` in the bundled Web assets. Exact AAC source revisions and the embedded WASM hash are recorded separately. Distribution must offer the required corresponding source and applicable build materials; a revision URL alone does not satisfy that requirement. System FFmpeg and Python packages are installed separately.

**Windows packaging (retained native route; not verified as a 1.0 Windows 11 installation)**

- `resources\licenses`: the licences and notices of XiaoGu Studio and OpenDirector.
- `resources\runtime\licenses`: Python and its bundled libraries, Python packages, the bundled agent's Node
  packages, Rust crates compiled into `uv` and `pydantic-core`, native library notices, and `SOURCE-OFFER.txt`.
- `LICENSE.electron.txt` and `LICENSES.chromium.html` beside the app.
- `THIRD_PARTY_LICENSES.txt` and font licences with the web interface.

**FFmpeg and GPL**

- The app ships BtbN's `ffmpeg-n6.1.2-21-gac60bc2bb0-win64-gpl-shared-6.1`: FFmpeg commit
  `ac60bc2bb0f66dfdbda51b4eef82ac6f8e8caef0`, build scripts `BtbN/FFmpeg-Builds` commit
  `e743edcfec2a776bd845c5c0c0a1e37a96cc7651`, configured with `--enable-gpl --enable-version3` (GPL version 3).
- GPL version 3 section 6(d): when the installer is offered for download, offer the complete corresponding source in
  the same place at no extra charge, and keep it available as long as the installer is.
- The app loads x265 into its own process, through `pillow-heif` 1.8.1 and libheif. The wheel's `LICENSES_bundled.txt`
  and the DLL's own properties say "GPLv2", but x265's source headers allow "version 2 or later", and version 3 is used
  here. libheif and libde265 are under LGPL version 3 or later, which GPL version 2 alone would not allow. Their sources and
  verified MSYS2 build recipes (`apps/desktop/installer/msys2-recipes/`) are part of the same archive.
- `mediabunny` 1.62.1 (core, MPL-2.0, commit `f630141a4ac2936d00af14bf8ff2c5bb62b66150`) and
  `@mediabunny/aac-encoder` 1.65.0 (MPL-2.0 wrapper, commit `cd6612380c7e3f1261d74b9b550e6fc3b65a53bc`,
  embedded WebAssembly AAC encoder built from unmodified FFmpeg commit `60a2818f76dcd1fee3155b1791304af104a0fc1b`
  under LGPLv2.1+, WASM SHA-256 `4123d56ed650255a14535d8438680a78df67ae9324e4874a88becfb37bf18c66`) are archived
  in separate source directories in the Windows packaging source manifest; the Linux distribution must supply its own applicable source obligations.
- `resources\runtime\licenses\windows-notices` includes `GCC-RUNTIME.txt` (GCC Runtime Library Exception 3.1 +
  winpthreads), `RUST-CRATES.txt` (621 crates.io crates for `uv` 0.11.16, `pydantic-core` 2.50.1, and FFmpeg's
  `rav1e`), and `NSIS.txt` (NSIS, StdUtils, UAC under zlib, and Nsis7z under LGPL). `elevate.exe` is excluded via
  `packElevateHelper: false`, and `WinShell.dll` is stripped from both the installer and embedded uninstaller via
  `apps/desktop/scripts/strip-nsis-winshell.mjs` (native NSIS Start Menu and Desktop shortcuts remain intact;
  trade-off: without `AppUserModelId` stamping on shortcuts, pinning the app to the Windows taskbar may show a
  separate running window icon).
- **An LGPL FFmpeg build would not be enough as the code stands.** H.264 output uses `libx264`, which is GPL-only,
  in `media/processing.py`, `media/character_workshop.py`, `media/workflow_assembly.py`,
  `application/motion/motion_web_render.py` and `application/media_tools/tool_video_compression.py`. No GPL-only
  FFmpeg filter was found in use.

**Not covered yet**

- The bundled agents publish no list of what was compiled into them. The package lists are their locked dependency
  trees plus the names visible in the bundles, so they can name packages that a build left out.
- OpenCode (`LICENSES/OpenCode-1.19.5-third-party-notices.txt`) contains Bun, which links WebKit's JavaScriptCore and TinyCC
  under the LGPL. Publish `XiaoGu-Studio-opencode-1.19.5-sources.tar`, written by `scripts/release/opencode-sources.sh`,
  beside every wheel or installer that contains OpenCode. Relinking with a changed library has not been tried here.

## Release checklist

Publish nothing until the technical and legal distribution requirements are completed. For Linux, record the exact source tree, build the 1.0.0 wheel, verify its version metadata, SHA-256, fresh installation and affected behaviour, preserve the accepted production evidence, and offer the wheel, matching source, dependency/notices information, and required third-party corresponding source together. Every artifact containing OpenCode must include the corresponding `XiaoGu-Studio-opencode-1.19.5-sources.tar` and its `.sha256` beside it. The release claims must match the actual wheel and verified environments. Any unsigned Windows candidate must use that same exact version/source, include applicable package-specific source and notices, and be explicitly marked as a candidate not yet validated on Windows 11. Do not claim 1.0 Windows/GPU or macOS/mobile acceptance without separate evidence. Private creative assets, credentials and unapproved showcase data are excluded.

---

# 繁體中文（臺灣）

## 這是什麼

小咕製片（XiaoGu Studio）1.0.0 是 [OpenDirector](https://github.com/ThinkFlowLab/OpenDirector) v0.1.10
的個人修改版，共用同一原生 Project Host、CLI/API、工程資料契約與響應式網頁介面。Linux x86-64 是已驗證發行平台；Windows x64 沿用原生封裝入口，若成功建置則僅列未完成 Windows 11 實機驗收的候選。**與 ThinkFlowLab 及 OpenDirector 貢獻者沒有任何關係，也未獲其背書。**
從 1.0.0 起是採用 GPL-3.0-or-later 的自由軟體（`LICENSE`）；來自 OpenDirector 的部分仍是 Apache-2.0
（`LICENSES/Apache-2.0.txt`、`NOTICE`）。安裝檔另含其他授權的第三方軟體。

## 版本與相容

`1.0.0` 為各原生候選與網頁操作端共用版本。版本依 [SemVer 2.0](https://semver.org/)：1.0.0 起，凡是讓既有專案、文件載明的
`opendirector` 指令或其 `--json` 輸出、本機 HTTP API 不相容的改變，都要升主版號。

| 位置 | 顯示 |
| --- | --- |
| 程式、檔名、`opendirector version`、本機 API | `1.0.0` |
| Python 套件資料（PEP 440） | `1.0.0` |
| Windows 數字檔案版本（放不下 rc 字樣） | `1.0.0.0` |
| 修改自 | OpenDirector `0.1.10` |

保留原有專案格式與桌面應用程式識別碼（`studio.xiaogu.desktop`）。尚未在 Windows 實測 1.0 覆蓋安裝，請使用獨立 Linux 環境及已核對的工作區副本。
版本只在根目錄 `package.json` 設定（`node scripts/product-version.mjs --set <版本>`），其他檔案不一致時建置會停止。

## 驗證狀態

**1.0 候選版在 Linux x86-64（Python 3.12.16、3.13.18）實測：** 乾淨安裝、依賴檢查、本機網頁／CLI／API、OpenCode 1.19.5、解除與重新安裝；隔離測試工程的 11 份檔案雜湊不變。既有實際工程 23 份不重複素材、21 個畫面片段、4 條音軌無損接管，雙核心／12.67 GB RAM 的 CPU 雲端環境以原生 Chromium 輸出 107.520 秒、1280×720、24 fps（2,580 格）、H.264／AAC 48 kHz 立體聲，完整解碼通過。這是製片技術閉環，不代表新模型 GPU 生成或藝術正式採納。下表是 `.2` 歷史 Windows 驗證，不宣稱為 1.0 驗收。

| 項目 | 狀態 |
| --- | --- |
| Windows 安裝檔（建置與安裝） | 已在 Windows 11 x64 測試未簽署的安裝檔。 |
| Windows 冒煙測試 | 已在 Windows 11 測試冷啟動與重新開啟已儲存的作品。 |
| Comfy 線上生圖 | 先前已以真實線上工作驗證。 |
| 本機 GPU 送件 | 桌面版無法送出本機 GPU 工作。外部流程尚未以現行簽核器完成全程驗證。 |
| 以既有作品驗收 | 已使用 11 個作品副本測試，其中一份已儲存的剪輯含 5 條音軌及 12 則字幕。 |

找回歷史結果不會執行新工作。選用的連接器支援依收據找回素材、查詢狀態、取消及開啟本人簽核頁。開啟頁面不等於核准。

## 和 OpenDirector v0.1.10 的差異

- **獨立的應用程式**：名稱、應用程式 ID、資料夾（`%APPDATA%\XiaoGu Studio`）都分開，可與 OpenDirector 並存；
  已關閉更新檢查與舊版資料的自動匯入。
- **語言**：預設英文，另有繁體中文（臺灣）、簡體中文、日文（Beta）、韓文（Beta）；Beta 語言未翻譯處顯示英文。
  每個專案會記錄原始創作語言。
- **狀態與修復**：集中停止、取消、暫緩與繼續本程式啟動的工作；停止狀態重開後仍有效；可復原的已知故障可一鍵修復。
  指令列為 `opendirector care`，助理工作階段不能使用。
- **線上生成次數**：送到線上服務的工作需要你自己設定次數，預設為零。限制的是件數，不是費用。
- **Comfy 線上圖片模型**（`bfl/flux-2-pro`），使用你自己的 API 金鑰。
- **審片與剪輯**：原速、有聲的 A/B 比較；SRT 字幕匯入匯出；單獨替換時間軸上的片段；匯出影片的音訊為
  256 kbit/s；並修正匯出的時間與顏色問題。
- **選用的本機連接器**：「依收據找回素材」與「本人簽核」需要連接器，**本版未附**；沒有時會顯示尚未接上。
- **封裝**：程式內附授權文字，GPL 原始碼與安裝檔一起發布。

無法在檔案內加註修改聲明的檔案（JSON、圖片），清單見英文版
[Changed files without an in-file notice](#changed-files-without-an-in-file-notice)。

## 安裝

Linux x86-64 wheel 是已驗證的發行入口。請依[英文安裝步驟](#install)核對安裝檔 SHA-256，在獨立 Python 虛擬環境安裝，另備 FFmpeg 與 ffprobe，執行 `opendirector serve --port 8000` 後使用瀏覽器。不包含模型權重或 API 金鑰。1.0 Windows 及 GPU 生成尚未驗證。

## 跨裝置操作

各平台共用唯一原生 Project Host、同一工程契約及現役 CLI/API/響應式網頁，不新增平行製片流程或管理服務。Linux x86-64 已實測，Windows 11 x64 沿用既有原生封裝，若出候選須單獨標示尚未實機驗收。macOS 可使用相容主機的現役 Web 介面，原生包為選項；Android、iPhone、iPad 優先使用現役 Web（適用時 Safari），不聲稱 APK/IPA、PWA 安裝、離線或全部行動影音功能已驗證。模型及運算交由使用者授權的相容主機；可從相容的原生製片環節接管，不設定僵化順序。

一般 `opendirector serve` 僅迴路介面。遠端使用既有[單一所有者私網 HTTPS／SSH 入口](#cross-device-access)，只能採 RFC 1918 私有 IPv4 位址、可信 TLS 憑證、受保護的密碼檔與必要身分驗證。SSH 選項維持驗證、HTTP 只限迴路。不可暴露匿名 API、關閉認證、放寬來源限制或繞過憑證。行動裝置遠端操作尚須依實際環境驗收。

## 升級

先停止服務，核對並備份工作區（預設 `~/.opendirector`，或 `OPENDIRECTOR_ROOT` 指定位置）。保留舊虛擬環境及安裝檔，在新的環境僅開啟已核對的工作區副本；不要因解除安裝而刪除素材或工程。

## 退回舊版

1. 結束程式，照上面的方法再備份一次。**`0.1.10-xiaogu.2` 和 OpenDirector 0.1.10 的角色工作坊，每段只保留五個候選、
   五份提示草稿，下次生成時會刪掉較舊的。** 匯出 `.canvas` 或時間軸不能代替這份備份。
2. 使用獨立虛擬環境安裝舊版，不直接覆蓋 1.0 工程。
3. 在舊版只開副本。要回到新版，把同一指令的兩個資料夾對調，還原到新的資料夾。

以小型合成工作區在 Linux 上執行 `scripts/accept_upgrade.py` 的結果：升級前就有的專案，即使在本版編輯過，
OpenDirector 0.1.10 仍可開啟；**在本版新建立的專案，OpenDirector 0.1.10 打不開。** 要帶回舊版請先匯出
`.canvas`（匯入舊版的結果尚未驗證）。舊版也不認得 Comfy 圖片模型設定。依賴這個結論前，請先用自己工作區的副本
再跑一次。

## 建置

沿用[原生 PEP 517 建置入口](#build)，使用精確來源及 npm 鎖定檔，在 Linux 建置 Python wheel；只在實際有需要時才使用雲端資源。Windows 候選沿用現役原生 PowerShell 安裝打包入口，必須使用相同精確來源與版本及可靠合法 Windows 環境，不冒稱 Linux 驗收等同 Windows 實機。

## 執行檢查

指令見英文版 [Checks](#checks)。目前 `build_zh_tw.py --check` 會回報繁中字串檔過期（已提交的用字與腳本產生的
結果不同）。

## 已知限制

歷史 Windows 版不支援從下列網站的連結匯入影片：ABEMA、Dailymotion（含嵌入影片）、Dangal Play、Loco、NFL 與球隊影音頁、Shahid、ICI TOU.TV、Videa／Videakid、Weverse、Wykop。對應模組保留網址辨識，明確拒絕擷取。Linux wheel 使用另外安裝的 yt-dlp，不宣稱 Windows 專屬擷取器限制已在 Linux 施作。只匯入有權使用的檔案。

[yt-dlp 2026.11.23 上游](https://github.com/yt-dlp/yt-dlp/tree/2026.11.23) · [Unlicense 原文](apps/desktop/installer/yt-dlp/LICENSE)。安裝版原文位於 `resources/runtime/licenses/python/yt_dlp-2026.11.23/licenses/LICENSE`。

- Linux x86-64 為已驗證發行平台；Windows 候選、macOS 原生安裝、Android/iPhone/iPad 瀏覽器/PWA 操作及 GPU 生成各自尚未驗證；沒有自動更新。
- 日文與韓文為 Beta。
- 「停止」只涵蓋本程式啟動的工作；遠端服務已受理的工作可能繼續執行並收費。
- 線上次數限制不知道價格。
- Linux 使用自行安裝的 FFmpeg／ffprobe 及 Python 依賴；歷史 Windows BtbN 封裝不在本 wheel。

## 授權

以下是工程上的查核結果，不是法律意見。

- **小咕製片本身**：從 1.0.0 起，整體和自有修改採 GPL-3.0-or-later，可以商用、修改和收費散布；散布者要依同一授權提供
  原始碼。OpenDirector 的程式碼仍是 Apache-2.0；`plugins/deepseek-harness` 和動態執行檔整份維持 Apache-2.0。
- **創作成果屬於你**，`LICENSE-EXCEPTIONS.md` 也涵蓋匯出作品內附的範本檔。名稱與圖示另見 `TRADEMARKS.md`。
- `0.1.10-xiaogu.1` 和 `0.1.10-xiaogu.2` 以 Apache-2.0 發布，既有副本維持不變。
- 模型不在安裝檔內；模型條款只適用於你選用的模型，不適用於小咕製片。
- 歷史 Windows 封裝的小咕製片與 OpenDirector 授權在 `resources\licenses`；其他授權文字在 `resources\runtime\licenses`，另有程式旁的 `LICENSE.electron.txt`、
  `LICENSES.chromium.html`，以及網頁介面的 `THIRD_PARTY_LICENSES.txt` 與字型授權。
- 歷史 Windows FFmpeg 為 GPL 第 3 版建置；`pillow-heif` 會把 x265 載入同一個程序，x265 的原始碼標示「第 2 版或之後
  版本」，這裡採第 3 版。依 GPLv3 第 6(d) 條，提供安裝檔下載時，要在同一處、不另收費提供完整的對應原始碼，且提供期間不短於
  安裝檔。
- **依目前的程式，改用 LGPL 版 FFmpeg 並不足夠**：H.264 輸出使用僅限 GPL 的 `libx264`。
- Linux wheel 包含小咕及 Apache 原件授權、Web 與字型通知、OpenCode 及 AAC WASM 的 FFmpeg 授權文字及精確來源資訊。對應原始碼及必要建置資料仍須隨合法散布提供。OpenCode 1.19.5 內含 Bun 的 JavaScriptCore 與 TinyCC（LGPL），所有含 OpenCode 發行物都須在同一處提供 `XiaoGu-Studio-opencode-1.19.5-sources.tar` 及其 SHA-256；清單取自鎖檔，可能包含未編入元件，尚未實測修改後重新連結整個執行檔。

## 發行檢查清單

依[英文版](#release-checklist)核對正式 Linux wheel 版本、SHA-256、實際安裝及製片驗收證據、原始碼、必要依賴通知及第三方對應原始碼。只在符合法律及授權條件時同步發布，Windows 安裝包若為候選必須標明未完成 Windows 11 實機驗收並提供其適用附件；不公開私人素材、憑證或未採納成片，也不宣稱其他平台已驗收。
