# Native executables

The [installation table](../README.md#install-and-run) lists the available launch methods. The [archive matrix](../README.md#standalone-executables) explains the OS, architecture and builder choices.

| File | Purpose |
| --- | --- |
| [build.py](build.py) | Builds a native single-file executable with PyInstaller or Nuitka. Run `python packaging/build.py pyinstaller` or `python packaging/build.py nuitka` from the checkout. Add `--print-name` to print the expected filename for this host |
| [smoke.py](smoke.py) | Starts the built binary, initializes an isolated SQLite instance and verifies pages and bundled assets. Pass the binary path as its argument |
| [launcher.py](launcher.py) | Starts Waitress on localhost or forwards a CLI command to Flask. Use `--data-dir`, `--host` and `--port` before the command |
| [install-executable.sh](install-executable.sh) | Copies a previously extracted Linux or macOS binary to `~/.local/bin`. Set `NOTESHARE_PLUS_BIN_DIR` to choose another user-owned directory |
| [install-executable.ps1](install-executable.ps1) | Copies a previously extracted Windows binary to `%LOCALAPPDATA%\NotesSharePlus` |

Both builders bundle the same templates, browser assets, course catalog and translations. The [release workflow](../.github/workflows/release.yml) validates eight combinations on native GitHub runners and publishes portable ZIP or tar.gz archives on version tags. Manually dispatched runs retain the verified archives as workflow artifacts.
