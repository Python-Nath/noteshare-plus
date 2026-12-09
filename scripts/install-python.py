"""Install the site in a local virtual environment on Linux, Windows, or macOS."""

import argparse
import os
import subprocess
import sys
import venv
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init-owner", action="store_true", help="Prompt for the first owner account.")
    parser.add_argument("--owner-stdin", action="store_true", help="Read first-owner credentials from the installer.")
    parser.add_argument("--start", action="store_true", help="Start the site after installation.")
    parser.add_argument("--start-only", action="store_true", help="Start a previously installed environment.")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if sys.version_info < (3, 13):
        parser.error("Use Python 3.13 or later.")
    environment = ROOT / ".venv"
    python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if args.start_only:
        if not python.is_file():
            parser.error("Install the virtual environment before starting the site.")
    else:
        venv.EnvBuilder(with_pip=True).create(environment)
        subprocess.run(
            [python, "-m", "pip", "install", "-r", "requirements.txt", "waitress"],
            cwd=ROOT, stdin=subprocess.DEVNULL if args.owner_stdin else None, check=True,
        )

    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT)
    launcher = [python, str(ROOT / "packaging/launcher.py")]
    if args.init_owner or args.owner_stdin:
        command = [*launcher, "ensure-owner"]
        if args.owner_stdin:
            command.append("--credentials-stdin")
        subprocess.run(command, cwd=ROOT, env=env, check=True)
    if args.start or args.start_only:
        subprocess.run([*launcher, "--port", str(args.port)], cwd=ROOT, env=env, check=True)
    else:
        print(f"Installed in {environment}. Run this installer with --start to launch the site.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from None
    except KeyboardInterrupt:
        raise SystemExit(130) from None
