"""Import the shared Note Editor package and browser assets from its Git repository."""

import argparse
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "https://github.com/Python-Nath/note-editor.git"
PACKAGE_FILES = ("__init__.py", "format.py", "render.py")
ASSET_FILES = ("editor.js", "editor.css", "syntax.css", "embed.html")
REVIEWED_REF = re.compile(r"(?:v[0-9]+\.[0-9]+\.[0-9]+|[0-9a-f]{40})\Z")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref", required=True, help="A reviewed upstream tag or full commit SHA")
    args = parser.parse_args()
    if not REVIEWED_REF.fullmatch(args.ref):
        parser.error("--ref must be a version tag (vX.Y.Z) or a full 40-character commit SHA")
    with tempfile.TemporaryDirectory(prefix="note-editor-") as temporary:
        checkout = Path(temporary) / "upstream"
        subprocess.run(["git", "clone", "--filter=blob:none", REPOSITORY, str(checkout)], check=True)
        subprocess.run(["git", "-C", str(checkout), "checkout", "--detach", args.ref], check=True)
        revision = subprocess.run(["git", "-C", str(checkout), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        source = checkout / "note_editor"
        package = ROOT / "internal" / "note_editor"
        assets = package / "assets"
        assets.mkdir(parents=True, exist_ok=True)
        for name in PACKAGE_FILES:
            shutil.copy2(source / name, package / name)
        for name in ASSET_FILES:
            shutil.copy2(source / "assets" / name, assets / name)
            if name in {"editor.css", "syntax.css"}:
                static_name = "editor.css" if name == "editor.css" else name
                shutil.copy2(source / "assets" / name, ROOT / "static" / static_name)
            elif name == "editor.js":
                shutil.copy2(source / "assets" / name, ROOT / "static" / "note_editor_vendor.js")
    print(f"Updated vendored Note Editor from {args.ref} ({revision}). Review and commit the package and static assets together.")


if __name__ == "__main__":
    main()
