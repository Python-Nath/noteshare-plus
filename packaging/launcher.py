"""Standalone entry point for packaged executables."""

import argparse
import errno
import os
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="NotesShare+ server")
    parser.add_argument("--data-dir", type=Path, default=Path(os.environ.get("SITE_DATA_DIR", "instance")))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    os.environ["SITE_DATA_DIR"] = str(args.data_dir.resolve())
    from app import app

    if args.command:
        from flask.cli import ScriptInfo
        app.cli.main(args.command, obj=ScriptInfo(create_app=lambda: app), prog_name=parser.prog)
        return
    from waitress import serve
    try:
        serve(app, host=args.host, port=args.port, max_request_body_size=app.config["MAX_CONTENT_LENGTH"])
    except OSError as error:
        if error.errno != errno.EADDRINUSE and getattr(error, "winerror", None) != 10048:
            raise
        raise SystemExit(f"Port {args.port} at {args.host} is in use. Stop the existing service or choose another port.") from None


if __name__ == "__main__":
    main()
