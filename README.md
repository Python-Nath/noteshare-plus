# NotesShare+

[![Docker tests](https://github.com/Python-Nath/noteshare-plus/actions/workflows/test-docker.yml/badge.svg)](https://github.com/Python-Nath/noteshare-plus/actions/workflows/test-docker.yml)
[![GitHub stars](https://img.shields.io/github/stars/Python-Nath/noteshare-plus)](https://github.com/Python-Nath/noteshare-plus/stargazers)
[![Latest release](https://img.shields.io/github/v/release/Python-Nath/noteshare-plus)](https://github.com/Python-Nath/noteshare-plus/releases)
[![License](https://img.shields.io/github/license/Python-Nath/noteshare-plus)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)](#development)

**A self-hosted site for publishing, finding and sharing revision notes.**

Current release: [NotesShare+ 1.4.2](https://github.com/Python-Nath/noteshare-plus/releases/tag/v1.4.2).

NotesShare+ is available under the [MIT License](LICENSE). Third-party libraries retain their own licenses.

[Installation](#install-and-run) · [Screenshots](docs/screenshots.md) · [Technical reference](documentation/reference/README.md) · [Standalone builds](#standalone-executables)

![The revision catalog in the Azur theme](docs/screenshots/azur-theme.jpg)

## Features

- Browse courses by subject, grade and specialization, or search by title, description, author and minimum stars.
- On the home page, the first twelve notes are ranked by stars until a course or search is selected. Ties are sorted by title and ID. Notes appear one per row with the course, author, file, stars and direct actions visible.
- Publish a file with a title and description. The signed-in account is recorded as its author. Public downloads use a sanitized filename.
- Create and edit `.note` documents in the browser with headings, formatted text, callouts, images, and syntax-highlighted code.
- Read notes, PDFs, Markdown, source files, images, and common office documents directly on the site.
- Student, moderator and administrator accounts with a single site owner. First login requires changing the temporary password.
- One star per account and sheet. Comments can reach students, staff or both. One handler can follow the comment and remove it after correcting the sheet.
- Global audit for the owner and a personal audit for each account. The owner can pause the service and retain access.
- Paper, Azur and Night themes. Choose a theme at first login or under Settings. Preferences follow the account.
- A dedicated phone layout: compact menu, foldable course filters, full-width sheet cards and tables shown as cards.
- The interface is available in French, English, Spanish, German and Italian. Menu labels, form help, errors, audits and course names are localized. Published notes, comments and reports retain their original text.

## Create, edit, and read notes

These features are available in the current `main` branch.

1. Sign in and choose **Create a note** on the home page or in your workspace. Enter a title and description and choose the course.
2. Add headings, formatted text, callouts, images, and code. Use the arrows to change the order and set each block to full or half width. On a phone, the blocks stack in reading order.
3. Use **Preview** to check the layout, then **Publish**. The resulting `.note` is stored in SQLite and can be downloaded. To revise it, open it and choose **Edit my note**. Only the account that owns the note can change its content.

Choose **Read note** on a card to open the reader. Opening a preview leaves the file’s download count and your download history as they were.

| File | In-browser preview |
| --- | --- |
| `.note` | Formatted blocks, images and highlighted code |
| PDF | Page navigation, page-number entry and zoom |
| Markdown | Headings, lists, tables, links and highlighted fenced code blocks |
| PNG, JPEG, GIF, WebP | Image and zoom. Animated files show a still frame |
| Source code and plain text | Syntax by file extension or by a selected language in the editor. Unknown languages display as plain text |
| CSV and modern Office or OpenDocument | Basic content, including table or paragraph excerpts |
| ZIP | File list |

Uploaded files remain available through **Publish a file**. Legacy Office formats, oversized previews and files the reader cannot open can be downloaded from the same page. The editor accepts up to 80 blocks, including 12 images, and saves up to 12 MiB per note. The attachment reader previews files up to 24 MiB.

## Theme previews

| Paper | Azur | Night |
| --- | --- | --- |
| [![Paper theme](docs/screenshots/paper-theme.jpg)](docs/screenshots/paper-theme.jpg) | [![Azur theme](docs/screenshots/azur-theme.jpg)](docs/screenshots/azur-theme.jpg) | [![Night theme](docs/screenshots/night-theme.jpg)](docs/screenshots/night-theme.jpg) |

Preview a theme in account settings or in the owner’s site configuration. [More screenshots](docs/screenshots.md)

## Moderation and storage

Members can report a note or an account. Authorized staff can warn users, resolve reports, suspend accounts and send private messages. Members read those messages under **Messages**.

The storage check sends one cleanup message per publishing account when disk usage reaches **70%**. At **90%**, the owner can review the least-starred and least-downloaded files under **Audit → Storage**. These thresholds can be configured. Deleting a document frees space inside SQLite. Reducing the database file on disk may require separate maintenance.

## Architecture

Flask provides HTML views and JSON routes. A single SQLite database stores accounts, sessions, courses, notes and their files, stars, comments, reports and settings. On a fresh terminal installation, the installer creates a random session-signing key and saves it in the private `.env` file. Existing installations retain their signing key. Direct launches still generate a private key in the instance directory when the environment has no override.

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

Open **Administration → Accounts → Create account** to enter a name, username and temporary password. Use **Change role** in the account table, choose the new role and save. Use **Edit account** to correct identity details or reset a password. A reset revokes tracked sessions and requires a new password at the next login. Use **Delete** to remove an account permanently. Its published notes stay online without an author name, and staff can still edit or remove them. Administrators manage and delete students and moderators. The owner can also manage and delete administrators. Moderators can only suspend students.

Moderators, administrators and the owner find notes left without an author under the **No owner** tab of their workspace, and can assign each one to an active account, edit it or delete it.

**Report an issue** accepts a title, message, priority from 1 to 5 and an optional PNG, JPEG or WebP screenshot up to 5 MB. SQLite stores reports and attachments. Only the owner can open the private technical reports and screenshots.

## Install and run

### Graphical installer

Download the installer archive for your system, extract it, and open the installer. The French setup window includes method descriptions, local or public HTTPS, the installation folder, the first owner account, live progress, and a help button. [Download the installers on GitHub Releases](https://github.com/Python-Nath/noteshare-plus/releases/latest)

![NotesShare+ installer with the self-signed HTTPS option](docs/screenshots/graphical-installer.png)

| Platform | Archive | Open after extraction |
| --- | --- | --- |
| Windows x86-64 | `noteshare-plus-installer-windows-x86_64.zip` | `noteshare-plus-installer-windows-x86_64.exe` |
| macOS Apple Silicon | `noteshare-plus-installer-macos-arm64.zip` | `NotesShare+ Installer.app` |
| macOS Intel | `noteshare-plus-installer-macos-x86_64.zip` | `NotesShare+ Installer.app` |
| Linux x86-64 | `noteshare-plus-installer-linux-x86_64.tar.gz` | `./noteshare-plus-installer-linux-x86_64` from the extracted directory, or launch it in your file manager |

The window can run without Python. Git is required for the project checkout. Docker Compose is required for Docker and the two HTTPS options. When a system prerequisite requires administrator approval, the log explains what to prepare before rerunning the installer. The macOS application is distributed without Apple notarization. On Linux, use a graphical session with X11 or XWayland.

### APT repository for Debian and Ubuntu

The latest published APT package is **NotesShare+ 1.4.2** for **Debian 13** and **Ubuntu 24.04 or later** on **amd64**.

#### First installation

Register the repository once using `curl` and `gpg`, then install the package.

```bash
curl -1sLf https://raw.githubusercontent.com/Python-Nath/noteshare-plus/main/scripts/add-apt-repository.sh | sudo -E bash
sudo apt install noteshare-plus
```

As your normal user, run `noteshare-plus setup` to create the owner and `noteshare-plus` to start the site. Open `http://127.0.0.1:8000/accueil`. Your data stays under `${XDG_DATA_HOME:-$HOME/.local/share}/noteshare-plus` unless you set `SITE_DATA_DIR`. [APT archive and signing guide](packaging/debian/README.md)

#### Update an existing APT installation

```bash
sudo apt update
sudo apt install --only-upgrade noteshare-plus
```

If the server is running, restart it after the update to use the new executable.

### Terminal installers

Run the command for your platform and choose an installation method in the menu. The assistant displays progress, downloads NotesShare+ into `~/noteshare-plus` (or `%USERPROFILE%\noteshare-plus`), prepares its environment and dependencies, and prompts for the first owner account. It then prints the address to open. Sign in as the owner to finish setup.

| Platform | Download and run |
| --- | --- |
| Linux | `curl -fsSL https://raw.githubusercontent.com/Python-Nath/noteshare-plus/main/scripts/install.sh \| bash` |
| macOS | `curl -fsSL https://raw.githubusercontent.com/Python-Nath/noteshare-plus/main/scripts/install.sh \| bash` |
| Windows PowerShell | `irm https://raw.githubusercontent.com/Python-Nath/noteshare-plus/main/scripts/install.ps1 \| iex` |

The menu offers **Python**, **Docker**, **PyInstaller**, and **Nuitka**. Use **↑** or **↓** and press **Enter** to confirm, or use the displayed shortcut. The default installation method is Python. Select **Exit** or press **Q**, then **Enter**, to quit from the installation or HTTPS menu.

Choose **Python** to work with the source, **Docker** to keep the server running in the background, or a **standalone executable** to run without Python. Standalone downloads are verified against the release's SHA-256 manifest. The installer uses APT where supported, Homebrew on macOS, and Windows Package Manager to install missing prerequisites when available. Python mode requires Python 3.13 or later with virtual-environment support (Python 3.13 with the `py` launcher on Windows). Docker may require administrator approval or a first launch of Docker Desktop.

For scripted method selection, set `NOTESHARE_PLUS_MODE` to `python`, `docker`, `pyinstaller`, or `nuitka` in the installer's environment.

| Terminal | Example selecting Docker |
| --- | --- |
| Linux or macOS | `curl -fsSL https://raw.githubusercontent.com/Python-Nath/noteshare-plus/main/scripts/install.sh \| NOTESHARE_PLUS_MODE=docker bash` |
| Windows PowerShell | `$env:NOTESHARE_PLUS_MODE = 'docker'; irm https://raw.githubusercontent.com/Python-Nath/noteshare-plus/main/scripts/install.ps1 \| iex` |

### Local HTTP or HTTPS

Choose an option when the installer asks about HTTPS.

| Option | Use it for | Certificate |
| --- | --- | --- |
| **N** or **Enter** | Local access at `http://127.0.0.1:8000/accueil` | None |
| **S** | `localhost`, a private IP or an internal name | The installer creates a self-signed local CA and uses it to sign the site's certificate. Choose whether to import it into this machine’s trust store. The exported `noteshare-local-ca.crt` is available for other devices |
| **L** | A domain or IP reachable from the internet | Let's Encrypt. Enter the public address and a contact email |

Both HTTPS options set up Nginx, enable secure cookies, redirect HTTP to HTTPS, and check certificate renewal every six hours. The application backend stays on loopback. [HTTPS requirements and operations](deploy/https/README.md)

The terminal installer starts the server in the background and returns to the prompt once the site responds. You can close the terminal and finish setup in the browser. Python and standalone modes print the server process ID and log path. Docker manages its server with Compose. Once NotesShare+ answers, the installer opens it in your default browser when a desktop session is available. Set `NOTESHARE_PLUS_OPEN_BROWSER=no` to leave the browser closed. Set `NOTESHARE_PLUS_HOME` to choose another checkout and `SITE_PORT` to require a specific loopback port. A local installation can use another free port when its usual port is occupied. The installer persists the port and cookie security in `.env` and reuses the data on a clean existing checkout of `main`.

For unattended HTTPS, use `NOTESHARE_PLUS_HTTPS=self-signed` for `localhost`, or also set `NOTESHARE_PLUS_HOST` for another local address. For Let’s Encrypt, set `NOTESHARE_PLUS_HTTPS=letsencrypt`, `NOTESHARE_PLUS_HOST`, and `NOTESHARE_PLUS_EMAIL`. Use `NOTESHARE_PLUS_HTTPS=no` to skip the prompt. A new database still prompts for owner credentials locally. [Docker operations guide](deploy/README.md)

## Standalone executables

Find verified archives under [GitHub Releases](https://github.com/Python-Nath/noteshare-plus/releases). Manually dispatched builds are available as [workflow artifacts](https://github.com/Python-Nath/noteshare-plus/actions/workflows/release.yml). Download each artifact to retrieve its inner archive.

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

Builds are written to `dist/`. The GitHub workflow runs the application flows and a standalone startup check for each variant. Pushing a version tag builds eight executable variants and four graphical installers, then publishes all twelve archives with SHA-256 checksums. [Build reference](packaging/README.md) · [CI workflow](.github/workflows/release.yml)

## Security

Account changes are protected by role checks and CSRF. Password changes revoke other tracked sessions, and a suspended account must sign in again after reactivation. Failed login attempts are counted in SQLite across server workers for ten minutes. Report security issues privately to the maintainer.
