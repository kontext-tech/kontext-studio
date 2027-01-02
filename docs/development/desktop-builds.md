# Desktop builds

The desktop app is a Tauri 2 shell around the existing local server. It bundles
CPython and every Python package the app needs, so a user installs a macOS DMG
or a Windows NSIS installer and opens it without a Python toolchain.

## Architecture

```mermaid
flowchart LR
    App["Kontext Studio.app<br/>Tauri 2 shell"] -->|spawn + ready handshake| Py["Bundled CPython<br/>python-build-standalone"]
    Py --> Server["kontext desktop<br/>127.0.0.1:47800"]
    Server --> Worker["Embedded worker"]
    Worker --> Kernel["Kernel venv<br/>~/.kontext/python-runtimes"]
    Server --> UI["app/dist<br/>served at /"]
    App -->|webview| Server
```

- The webview navigates to the server's own origin, so the launch token,
  HttpOnly cookie, Host/Origin guard, SSE, and SPA fallback are unchanged.
- The shell reads one `@@KONTEXT_READY@@{…}` line from the server's stdout and
  navigates the window to the launch URL.
- The server exits when the shell disappears (stdin EOF or parent PID), and the
  worker exits when the server disappears.
- Data stays in `~/.kontext`; logs go to `~/Library/Logs/Kontext Studio`.

## Layout

```text
desktop/
  dmg/Read Me First.txt    # shown in the DMG window
  runtime.lock.json        # pinned python-build-standalone assets
  scripts/assemble.py      # runtime + wheelhouse assembly
  scripts/make-dmg.sh      # hdiutil-based DMG builder
  scripts/bundle-windows.mjs
  scripts/ensure-resources.mjs
  scripts/make-icon.py
  splash/index.html
  src-tauri/
    src/                   # main, backend, downloads, menu, navigation
    capabilities/, permissions/
    icons/
    resources/             # generated, gitignored
```

## Prerequisites

- Node and `pnpm` at the versions in the root `package.json`.
- `uv` and Python 3.12.
- Rust stable with `rustfmt` and `clippy`.
- macOS: Xcode command-line tools.

## Build

```bash
pnpm install
pnpm run build:shared
pnpm run desktop:assemble
pnpm run desktop:build
```

`desktop:assemble` downloads the pinned CPython, installs the desktop wheel into
that interpreter's own `site-packages`, and downloads the kernel wheelhouse.
`desktop:build` produces the `.app` under
`desktop/src-tauri/target/release/bundle/macos/` and
`dist/Kontext-Studio-<version>-macOS-<arch>.dmg`. On Windows,
`desktop:build:windows` produces the NSIS installer and copies it to
`dist/Kontext-Studio-<version>-Windows-x64.exe` (Windows-only; run it on a
Windows machine).

The DMG is created by `desktop/scripts/make-dmg.sh` with `hdiutil`, not by
Tauri's built-in DMG bundler. Tauri styles its DMG window through Finder, which
times out in headless CI sessions. The plain DMG still contains the app and an
`Applications` shortcut for drag-to-install.

For UI iteration, `pnpm run desktop:dev` starts the Tauri dev window. The shell
still expects an assembled `desktop/src-tauri/resources/` runtime.

### Assembly options

`desktop/scripts/assemble.py` accepts:

| Flag | Meaning |
| --- | --- |
| `--arch arm64\|x64\|win-x64` | Target architecture; defaults to the host |
| `--wheel PATH` | Reuse an existing desktop wheel |
| `--skip-app-build` | Reuse the current `app/dist` |
| `--skip-wheelhouse` | Reuse an existing kernel wheelhouse (must already exist) |
| `--skip-smoke` | Skip the import smoke test |

Cross-arch builds must run on a matching macOS runner; `uv pip install` needs to
run the target interpreter.

## Dependency profile

The desktop wheel is built with `--profile desktop`
(`scripts/uv/build-kontext-studio-wheel.py`). It drops these external deps:

`psycopg`, `psycopg-binary`, `pymysql`, `pyodbc`, `oracledb`.

The code paths remain, but providers whose driver is unavailable are hidden
from the provider picker in the New Data Source form. The PyPI wheel keeps every dependency.

## Offline kernel environment

The kernel venv is created from the bundled interpreter on first use.
`KONTEXT_PYTHON_RUNTIME_WHEELHOUSE` points at
`Contents/Resources/wheelhouse`; `python_environment.py` then installs with
`--no-index --find-links` and skips the pip upgrade step.

`desktop/scripts/assemble.py` asks the installed runtime for
`default_runtime_packages()` and passes those specs to `pip download`. The
wheelhouse is therefore derived from the exact code that ships in the app;
there is no separate list to keep in sync.

## CI and releases

`.github/workflows/desktop.yml` builds Apple Silicon on `macos-15` and Windows
x64 on `windows-latest`. Both entries check out the `v<version>` tag, assemble
the runtime, build the installer, verify the bundled server, and upload
`Kontext-Studio-<version>-macOS-arm64.dmg` respectively
`Kontext-Studio-<version>-Windows-x64.exe`. The Windows packaging runs
`desktop/scripts/bundle-windows.mjs`, which passes `--bundles nsis` so the
macOS-only `app` target in `tauri.conf.json` is not picked up, and renames the
NSIS setup executable to the release naming convention. Windows installers are
unsigned for now.

Pull requests that touch `desktop/`, the wheel builder, or the studio/runtime
packages run `pnpm run desktop:check` on `macos-15` (`ensure-resources`,
`rustfmt --check`, and `clippy`), a clippy pass for the Windows cfg paths on
`windows-latest` (`windows-lint` job), and the frontend bridge lint on
`macos-15`.

A manual dispatch takes a `ref` input for pre-release test builds (built from
any branch, never attached to a release), `upload` to control whether both
installers are attached to the release, and `buildMacos`/`buildWindows`
checkboxes to skip building a platform:

```bash
gh workflow run desktop.yml --ref fix-some-branch \
  -f version=<current-version> -f ref=fix-some-branch \
  -f upload=false -f buildMacos=false
```

macOS Intel is blocked until `lancedb` publishes a macOS x86_64 wheel: no 0.38+
release has one, and the project requires 0.38 or newer. The x64 assembly path
stays available (`--arch x64`) for when that changes; re-add the
`macos-15-intel` matrix entry at the same time. All Windows-facing Python
dependencies ship `win_amd64` wheels, so no equivalent blocker applies there.

Push-triggered releases dispatch it from `release.yml` after the GitHub Release
exists. A manual dispatch is the retry path:

```bash
gh workflow run desktop.yml -f version=0.262.0 -f upload=true
```

The release job downloads the DMG and Windows installer, writes
`SHA256SUMS-desktop.txt`, and attaches both assets to `v<version>`. The Python
wheel and its `SHA256SUMS` stay untouched.

## Signing

Version 1 is ad-hoc signed (`signingIdentity: "-"`) and not notarized. That is
a limited early-access beta: macOS requires System Settings → Privacy &
Security → Open Anyway, or `xattr -dr com.apple.quarantine`.

When an Apple Developer Program membership is available:

1. Create a Developer ID Application certificate.
2. Store `APPLE_CERTIFICATE`, `APPLE_CERTIFICATE_PASSWORD`,
   `APPLE_SIGNING_IDENTITY`, `APPLE_ID`, `APPLE_TEAM_ID`, and
   `APPLE_APP_SPECIFIC_PASSWORD` as repository secrets.
3. Set `hardenedRuntime: true`, apply `Entitlements.plist`, and let Tauri sign
   and notarize.
4. Verify with `codesign --verify --deep --strict` and `spctl -a -vv`, then
   remove the Gatekeeper workaround from the user guide.

The committed entitlements cover JIT, unsigned executable memory, library
validation, and network access; the bundled PBS binaries and extensions need
them.

## Verification

- `uv run --package kontext-studio pytest py/kontext-studio/tests`
- `uv run --package kontext-runtime pytest py/kontext-runtime/tests`
- `pnpm run desktop:check`
- `cargo test --manifest-path desktop/src-tauri/Cargo.toml`
- Launch the assembled app on a Mac without Python: setup, create a project,
  upload a CSV, run SQL, chart it, chat, run a Python block, download a file,
  open an external link, quit, and confirm no `kontext.studio` process remains.

## Troubleshooting

- **`cargo check` fails with "resource path does not exist"** — run
  `node desktop/scripts/ensure-resources.mjs` first.
- **The app shows the splash forever** — open File → Open Logs and inspect
  `desktop.log`. The server's ready line and stderr are written there.
- **The server port is occupied** — the app prefers `47800` and falls back to
  an ephemeral port. A fallback changes the webview origin, so UI preferences
  stored in `localStorage` may reset.
- **A blob download does nothing** — WKWebView does not honor `<a download>`
  for `blob:` URLs. The shell injects `window.__KONTEXT_DESKTOP__.saveBlob` and
  `ts/file` routes downloads through it.
- **DMG creation fails inside Finder** — the build uses `hdiutil` through
  `desktop/scripts/make-dmg.sh`; do not switch `bundle.targets` back to `dmg`
  for headless builds.
