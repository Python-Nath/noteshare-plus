# NotesShare+

[![Docker tests](https://github.com/Python-Nath/sharing-revisions-notes-site/actions/workflows/test-docker.yml/badge.svg)](https://github.com/Python-Nath/sharing-revisions-notes-site/actions/workflows/test-docker.yml)
[![GitHub stars](https://img.shields.io/github/stars/Python-Nath/sharing-revisions-notes-site)](https://github.com/Python-Nath/sharing-revisions-notes-site/stargazers)
[![Latest release](https://img.shields.io/github/v/release/Python-Nath/sharing-revisions-notes-site)](https://github.com/Python-Nath/sharing-revisions-notes-site/releases)
[![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)](#development)

**A self-hosted site for publishing, finding and sharing revision notes.**

[Installation](#install-and-run) · [Screenshots](docs/screenshots.md) · [Technical reference](documentation/reference/README.md) · [Standalone builds](#standalone-executables)

![The revision catalog in the Azur theme](docs/screenshots/azur-theme.jpg)

## Features

- Browse courses by subject, grade and specialization, or search by title, description, author and minimum stars.
- On the home page, the first twelve notes are ranked by stars until a course or search is selected. Ties are sorted by title and ID. Notes appear one per row with the course, author, file, stars and direct actions visible.
- Publish a file with a title and description. The signed-in account is recorded as its author. Public downloads use a sanitized filename.
- Student, moderator and administrator accounts with a single site owner. First login requires changing the temporary password.
- One star per account and sheet. Comments can reach students, staff or both. One handler can follow the comment and remove it after correcting the sheet.
- Global audit for the owner and a personal audit for each account. The owner can pause the service and retain access.
- Paper, Azur and Night themes. Choose a theme at first login or under Settings. Preferences follow the account.
- The interface is available in French, English, Spanish, German and Italian. Menu labels, form help, errors, audits and course names are localized. Published notes, comments and reports retain their original text.

## Moderation and storage

Members can report a note or an account. Authorized staff can warn users, resolve reports, suspend accounts and send private messages. Members read those messages under **Messages**.

The storage check sends one cleanup message per publishing account when disk usage reaches **70%**. At **90%**, the owner can review the least-starred and least-downloaded files under **Audit → Storage**. These thresholds can be configured. Deleting a document frees space inside SQLite. Reducing the database file on disk may require separate maintenance.

## Architecture

Flask provides HTML views and JSON routes. A single SQLite database stores accounts, sessions, courses, notes and their files, stars, comments, reports and settings. The instance directory also stores the local JWT key unless it is provided through the environment.

- [app.py](app.py) configures Flask, SQLite and session defenses.
- [internal/](internal/README.md) contains routes, models, the starter course catalog and reusable services.
- [templates/](templates/README.md) and [static/](static/README.md) contain views and browser assets.
- [Technical reference](documentation/reference/README.md) covers Python definitions, HTML/Jinja, CSS, JavaScript and deployment scripts. The [source inventory](documentation/reference/inventory.md) is generated from the current source tree.

## Development

Use the [Python installer](#install-and-run) to create the development environment. The first startup seeds the course catalog.

| Check | Command |
| --- | --- |
| Application flows | `python tests/test_flows.py` from the virtual environment |
| Documentation inventory | `python documentation/generate_reference.py --check` |

## Manage accounts and reports

Open **Administration → Accounts → Create account** to enter a name, username and temporary password. Use **Change role** in the account table, choose the new role and save. Use **Edit account** to correct identity details or reset a password. A reset revokes tracked sessions and requires a new password at the next login. Administrators manage students and moderators. The owner can also manage administrators.

**Report an issue** accepts a title, message, priority from 1 to 5 and an optional PNG, JPEG or WebP screenshot up to 5 MB. SQLite stores reports and attachments. Only the owner can open the private technical reports and screenshots.

## Install and run

Run one command in a terminal. It downloads the project’s installer from GitHub and executes it. The installer clones NotesShare+ into `~/noteshare-plus` (or `%USERPROFILE%\noteshare-plus` on Windows), installs the selected method, prompts for an owner only on a fresh instance, and starts the site.

| Method | Platform | Download and run |
| --- | --- | --- |
| Python | Linux / macOS | `f=$(mktemp) && curl -fsSL -H "Accept: application/vnd.github.raw+json" "https://api.github.com/repositories/1364426687/contents/scripts/install.sh?ref=main" -o "$f" && sh "$f" python` |
| Python | Windows PowerShell | `$f=Join-Path $env:TEMP ('noteshare-plus-'+[guid]::NewGuid()+'.ps1'); Invoke-WebRequest -UseBasicParsing -ErrorAction Stop -Headers @{Accept='application/vnd.github.raw+json'} -Uri 'https://api.github.com/repositories/1364426687/contents/scripts/install.ps1?ref=main' -OutFile $f; & $f -Mode python` |
| Docker | Debian / Ubuntu server | `f=$(mktemp) && curl -fsSL -H "Accept: application/vnd.github.raw+json" "https://api.github.com/repositories/1364426687/contents/scripts/install.sh?ref=main" -o "$f" && sh "$f" docker` |
| PyInstaller | Linux / macOS | `f=$(mktemp) && curl -fsSL -H "Accept: application/vnd.github.raw+json" "https://api.github.com/repositories/1364426687/contents/scripts/install.sh?ref=main" -o "$f" && sh "$f" pyinstaller` |
| Nuitka | Linux / macOS | `f=$(mktemp) && curl -fsSL -H "Accept: application/vnd.github.raw+json" "https://api.github.com/repositories/1364426687/contents/scripts/install.sh?ref=main" -o "$f" && sh "$f" nuitka` |
| PyInstaller | Windows PowerShell | `$f=Join-Path $env:TEMP ('noteshare-plus-'+[guid]::NewGuid()+'.ps1'); Invoke-WebRequest -UseBasicParsing -ErrorAction Stop -Headers @{Accept='application/vnd.github.raw+json'} -Uri 'https://api.github.com/repositories/1364426687/contents/scripts/install.ps1?ref=main' -OutFile $f; & $f -Mode pyinstaller` |
| Nuitka | Windows PowerShell | `$f=Join-Path $env:TEMP ('noteshare-plus-'+[guid]::NewGuid()+'.ps1'); Invoke-WebRequest -UseBasicParsing -ErrorAction Stop -Headers @{Accept='application/vnd.github.raw+json'} -Uri 'https://api.github.com/repositories/1364426687/contents/scripts/install.ps1?ref=main' -OutFile $f; & $f -Mode nuitka` |

Git is required for the checkout. The Python method needs Python 3.13 or later (Python 3.13 with the `py` launcher on Windows). The Docker method installs the engine if needed and requires a server account with Docker access. Windows requires a PowerShell execution policy that permits the downloaded installer. The executable methods verify the release archive’s SHA-256 before extraction and run without a Python installation.

Open [NotesShare+ on localhost](http://127.0.0.1:8000/accueil). The Python and standalone installers keep the server in the foreground. Docker runs it as a service. Set `NOTESHARE_PLUS_HOME` to choose another checkout and data directory. On an existing installation, the installer accepts a clean NotesShare+ checkout on `main` and only performs a fast-forward update. [Docker operations guide](deploy/README.md)

## Standalone executables

Find verified archives under [GitHub Releases](https://github.com/Python-Nath/sharing-revisions-notes-site/releases). Manually dispatched builds are available as [workflow artifacts](https://github.com/Python-Nath/sharing-revisions-notes-site/actions/workflows/release.yml). Download each artifact to retrieve its inner archive.

| Platform | Architecture | PyInstaller archive | Nuitka archive |
| --- | --- | --- | --- |
| Linux | x86-64 | `noteshare-plus-pyinstaller-linux-x86_64.tar.gz` | `noteshare-plus-nuitka-linux-x86_64.tar.gz` |
| Windows | x86-64 | `noteshare-plus-pyinstaller-windows-x86_64.zip` | `noteshare-plus-nuitka-windows-x86_64.zip` |
| macOS | Apple Silicon | `noteshare-plus-pyinstaller-macos-arm64.tar.gz` | `noteshare-plus-nuitka-macos-arm64.tar.gz` |
| macOS | Intel | `noteshare-plus-pyinstaller-macos-x86_64.tar.gz` | `noteshare-plus-nuitka-macos-x86_64.tar.gz` |

| Builder | How it works | Build prerequisites |
| --- | --- | --- |
| PyInstaller | Bundles the Python interpreter, application and assets into a single executable | Python and PyInstaller |
| Nuitka | Compiles Python modules to native code and packages them with the runtime | Python plus GCC and `patchelf` on Linux, MSVC on Windows, or Xcode Command Line Tools on macOS |

Both variants run the same site and use the same SQLite format. Python and Docker are unnecessary to run the extracted executable. macOS archives are command-line executables. They are not notarized. Compare release archives with the published `SHA256SUMS`.

| Task | Linux / macOS | Windows PowerShell |
| --- | --- | --- |
| Optionally copy the extracted executable into your user directory | `sh packaging/install-executable.sh ./<binary>` | `.\packaging\install-executable.ps1 .\<binary>.exe` |
| Create the first owner | `./<binary> --data-dir ./instance ensure-owner` | `.\<binary>.exe --data-dir .\instance ensure-owner` |
| Start the site | `./<binary> --data-dir ./instance --port 8000` | `.\<binary>.exe --data-dir .\instance --port 8000` |

Replace `<binary>` with the extracted executable name. Run the commands from its directory or use its full path. The optional installer copies the file to `~/.local/bin` on Linux and macOS or `%LOCALAPPDATA%\NotesSharePlus` on Windows. Use the same data directory when you initialize the owner and start the server.

## Build locally

Build on the OS and architecture you intend to use. In a checkout, run `python3 scripts/install-python.py` on Linux or macOS or `py -3.13 scripts/install-python.py` on Windows. Activate `.venv` or run its Python explicitly.

| Task | Command inside the virtual environment |
| --- | --- |
| Install build dependencies | `python -m pip install -r requirements.txt waitress pyinstaller nuitka` |
| Build with PyInstaller | `python packaging/build.py pyinstaller` |
| Build with Nuitka | `python packaging/build.py nuitka` |
| Find the filename for your platform | `python packaging/build.py pyinstaller --print-name` |
| Check a build | `python packaging/smoke.py dist/<binary>` |

Builds are written to `dist/`. The GitHub workflow runs the application flows and a standalone startup check for each variant. Pushing a version tag publishes the eight verified archives and their SHA-256 checksums. [Build reference](packaging/README.md) · [CI workflow](.github/workflows/release.yml)

## Security

Account changes are protected by role checks and CSRF. Password changes revoke other tracked sessions, and a suspended account must sign in again after reactivation. Failed login attempts are counted in SQLite across server workers for ten minutes. Report security issues privately to the maintainer.
