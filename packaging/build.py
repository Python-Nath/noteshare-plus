"""Build the standalone executable for the current host and Python architecture."""

import argparse
import os
import platform
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ASSET_DIRECTORIES = ("templates", "static", "internal/auth")
ASSET_FILES = ("internal/database/courses.json", "internal/utils/translations.json")
SQLITE_DRIVER = "sqlalchemy.dialects.sqlite.pysqlite"


def executable_name(builder):
    os_name = {"Linux": "linux", "Darwin": "macos", "Windows": "windows"}[platform.system()]
    machine = platform.machine().lower()
    architecture = {"amd64": "x86_64", "x86_64": "x86_64", "arm64": "arm64", "aarch64": "arm64"}[machine]
    extension = ".exe" if os_name == "windows" else ""
    return f"noteshare-plus-{builder}-{os_name}-{architecture}{extension}"


def build(builder, filename):
    output = Path("dist") / filename
    output.unlink(missing_ok=True)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT)
    if builder == "pyinstaller":
        name = filename.removesuffix(".exe")
        flags = ["--noconfirm", "--clean", "--onefile", "--paths", str(ROOT), "--name", name,
                 "--distpath", "dist", "--workpath", "build/pyinstaller", "--specpath", "build"]
        # PyInstaller resolves relative data paths from the generated spec directory.
        for directory in ASSET_DIRECTORIES:
            flags += ["--add-data", f"../{directory}:{directory}"]
        for file in ASSET_FILES:
            flags += ["--add-data", f"../{file}:{Path(file).parent.as_posix()}"]
        # PyInstaller's dependency hooks collect PDFium and the dynamically imported lexers.
        flags += ["--hidden-import", SQLITE_DRIVER]
        flags += [flag for package in ("markdown-it-py", "Pygments", "pypdfium2", "defusedxml")
                  for flag in ("--copy-metadata", package)]
        module = "PyInstaller"
    else:
        flags = ["--onefile", "--assume-yes-for-downloads", "--output-dir=dist",
                 f"--output-filename={filename}", f"--include-module={SQLITE_DRIVER}"]
        if sys.platform == "linux":
            # Distro-managed Python may lack a static libpython development
            # archive. Standalone mode still bundles the shared runtime.
            flags.append("--static-libpython=no")
        flags += [f"--include-data-dir={directory}={directory}" for directory in ASSET_DIRECTORIES]
        flags += [f"--include-data-files={file}={file}" for file in ASSET_FILES]
        flags += [f"--include-module=PIL.{plugin}ImagePlugin" for plugin in ("Png", "Jpeg", "WebP", "Gif")]
        flags += ["--include-package=pygments.lexers", "--include-package=pygments.styles",
                  "--include-package=pygments.formatters"]
        if sys.platform == "win32":
            flags.append("--msvc=latest")
        module = "nuitka"
    subprocess.run([sys.executable, "-m", module, *flags, "packaging/launcher.py"], env=env, check=True)
    if not output.is_file():
        raise FileNotFoundError(f"Builder did not produce {output}")
    print(output.as_posix())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("builder", choices=("pyinstaller", "nuitka"))
    parser.add_argument("--print-name", action="store_true", help="Print the output filename without building.")
    args = parser.parse_args()
    try:
        name = executable_name(args.builder)
    except KeyError:
        parser.error(f"Unsupported build host: {platform.system()} {platform.machine()}")
    if args.print_name:
        print(name)
    else:
        os.chdir(ROOT)
        build(args.builder, name)


if __name__ == "__main__":
    main()
