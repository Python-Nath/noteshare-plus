"""Build and smoke-test the graphical installer on the current release runner."""

import argparse
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True)
    parser.add_argument("--smoke", action="store_true", help="Run the packaged Tk window test.")
    args = parser.parse_args()
    system = platform.system()
    name = f"noteshare-plus-installer-{args.target}"
    app_name = "NotesShare+ Installer" if system == "Darwin" else name
    output = ROOT / "dist" / "installer"
    flags = ["--noconfirm", "--name", app_name, "--distpath", str(output),
             "--workpath", str(ROOT / "build" / "installer"), "--specpath", str(ROOT / "build")]
    if system == "Darwin":
        flags += ["--windowed", "--onedir", "--osx-bundle-identifier", "io.github.python-nath.noteshare-plus.installer"]
    else:
        flags.append("--onefile")
        if system == "Windows":
            flags.append("--windowed")
    for filename in ("install.sh", "install.ps1"):
        flags += ["--add-data", f"{ROOT / 'scripts' / filename}:scripts"]
    subprocess.run([sys.executable, "-m", "PyInstaller", *flags, str(ROOT / "packaging/installer.py")], cwd=ROOT, check=True)

    if system == "Darwin":
        bundle = output / f"{app_name}.app"
        resource_dir = bundle / "Contents" / "Resources"
        resource_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / "LICENSE", resource_dir / "LICENSE")
        executable = bundle / "Contents" / "MacOS" / app_name
    else:
        executable = output / (name + (".exe" if system == "Windows" else ""))
    if args.smoke:
        with tempfile.TemporaryDirectory() as work:
            marker = Path(work) / "smoke.txt"
            executable_args = [str(executable), "--self-test", str(marker)]
            if system == "Linux" and not os.environ.get("DISPLAY"):
                if not shutil.which("xvfb-run"):
                    parser.error("Install xvfb to smoke-test the Linux Tk window in headless mode.")
                executable_args = ["xvfb-run", "-a", *executable_args]
            subprocess.run(executable_args, check=True, timeout=90)
            if marker.read_text(encoding="utf-8").strip() != "NotesShare+ installer OK":
                raise RuntimeError("Graphical installer did not complete its smoke test.")
    if system == "Darwin":
        archive = output / f"{name}.zip"
        archive.unlink(missing_ok=True)
        subprocess.run(["ditto", "-c", "-k", "--sequesterRsrc", "--keepParent", bundle, archive], check=True)
    elif system == "Windows":
        archive = output / f"{name}.zip"
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as package:
            package.write(executable, executable.name)
            package.write(ROOT / "LICENSE", "LICENSE")
    else:
        archive = output / f"{name}.tar.gz"
        with tarfile.open(archive, "w:gz") as package:
            package.add(executable, arcname=executable.name)
            package.add(ROOT / "LICENSE", arcname="LICENSE")
    print(archive)


if __name__ == "__main__":
    main()
