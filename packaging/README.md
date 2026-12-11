# Native executables

The [installation table](../README.md#install-and-run) lists the available launch methods. The [archive matrix](../README.md#standalone-executables) explains the OS, architecture and builder choices.

| File | Purpose |
| --- | --- |
| [build.py](build.py) | Builds a native single-file executable with PyInstaller or Nuitka. Run `python packaging/build.py pyinstaller` or `python packaging/build.py nuitka` from the checkout. Add `--print-name` to print the expected filename for this host |
| [smoke.py](smoke.py) | Starts the built binary, initializes an isolated SQLite instance and verifies pages and bundled assets. Pass the binary path as its argument |
| [launcher.py](launcher.py) | Starts Waitress on localhost or forwards a CLI command to Flask. Use `--data-dir`, `--host` and `--port` before the command |
| [install-executable.sh](install-executable.sh) | Copies a previously extracted Linux or macOS binary to `~/.local/bin`. Set `NOTESHARE_PLUS_BIN_DIR` to choose another user-owned directory |
| [install-executable.ps1](install-executable.ps1) | Copies a previously extracted Windows binary to `%LOCALAPPDATA%\NotesSharePlus` |

Both builders bundle the same templates, browser assets, course catalog and translations, as well as PDFium and the dynamically loaded Pygments lexers used by the document reader. The [release workflow](../.github/workflows/release.yml) validates eight combinations on native GitHub runners and publishes portable ZIP or tar.gz archives on version tags. Manually dispatched runs retain the verified archives as workflow artifacts.


## Graphical installer

[GitHub Releases](https://github.com/Python-Nath/noteshare-plus/releases/latest) contains GUI archives for Linux x86-64, Windows x86-64, macOS Apple Silicon, and macOS Intel. The window uses Tk and embeds the two terminal bootstraps. The selected settings travel as environment values. First-owner credentials travel through stdin, and the installer reports the web address once the backend answers.

Run `python packaging/installer.py` from source with Tk available. To package the installer on its target platform, use `python packaging/build-installer.py --target <platform-architecture> --smoke` with PyInstaller installed. The builder writes the archive under `dist/installer/`. Linux headless tests use Xvfb. The macOS build creates an app bundle and the Windows build creates an executable.

The desktop Docker flow starts Compose in the background. A Linux systemd update timer can be configured later through the [server setup guide](../deploy/README.md).

Use the [Apple Silicon recovery workflow](../.github/workflows/recover-apple-silicon-release.yml) if the Apple Silicon PyInstaller or Nuitka jobs fail or are cancelled. Supply the original tag and native workflow run ID, and select `rebuild_nuitka` if that archive also needs to be rebuilt. The workflow rebuilds the selected Apple Silicon archives from the tagged commit and checks the other jobs before publishing.
