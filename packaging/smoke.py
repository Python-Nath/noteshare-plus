"""Run an executable against a new instance and check its bundled assets."""

import argparse
import json
import os
import signal
import socket
import sqlite3
import subprocess
import tempfile
import time
from contextlib import closing
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen
from uuid import uuid4

from PIL import Image


def stop_server(server):
    if server.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(server.pid)], capture_output=True)
    else:
        os.killpg(server.pid, signal.SIGTERM)
    try:
        server.wait(timeout=10)
    except subprocess.TimeoutExpired:
        server.kill()
        server.wait()


def request_page(port, path, status=200, *, binary=False):
    try:
        response = urlopen(f"http://127.0.0.1:{port}{path}", timeout=3)
    except HTTPError as error:
        response = error
    with response:
        if response.code != status:
            raise RuntimeError(f"{path} returned {response.code}, expected {status}")
        body = response.read()
        return body if binary else body.decode("utf-8")


def seed_previews(database):
    """Prepare public preview fixtures after the packaged server creates its schema."""
    pdf = BytesIO()
    Image.new("RGB", (30, 40), "navy").save(pdf, "PDF")
    note = json.dumps({"version": 1, "blocks": [
        {"type": "code", "text": "fn main() {}", "width": "full", "language": "rust"},
    ]}).encode()
    course = ("Mathematiques", "1ere", "specialite")
    ids = []
    with closing(sqlite3.connect(database)) as connection, connection:
        for filename, body in (("preview.note", note), ("preview.pdf", pdf.getvalue())):
            file_id = str(uuid4())
            metadata = dict(id=file_id, title=filename, original_filename=filename, author="", desc="",
                            matiere=course[0], classe=course[1], specialite=course[2])
            if filename.endswith(".note"):
                metadata["note_revision"] = str(uuid4())
            connection.execute(
                "INSERT INTO sheet(id, subject, school_class, speciality, metadata_json, size, body) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (file_id, *course, json.dumps(metadata), len(body), body),
            )
            ids.append(file_id)
    return ids


def smoke(binary):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        data = root / "instance"
        command = [str(binary), "--data-dir", str(data)]
        env = os.environ.copy()
        for key in ("DATABASE_URI", "JWT_SECRET_KEY", "JWT_COOKIE_SECURE"):
            env.pop(key, None)
        credentials = json.dumps({"username": "smoke-test", "password": "Temporary-Test-2026"})
        subprocess.run([*command, "ensure-owner", "--credentials-stdin"], input=credentials,
                       text=True, env=env, timeout=90, check=True)
        subprocess.run([*command, "ensure-owner"], stdin=subprocess.DEVNULL, env=env, timeout=90, check=True)
        note_id, pdf_id = seed_previews(data / "users.db")
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
        log_path = root / "server.log"
        with log_path.open("wb") as log:
            server = subprocess.Popen([*command, "--port", str(port)], env=env, stdout=log,
                                      stderr=subprocess.STDOUT, start_new_session=os.name != "nt")
            try:
                deadline = time.monotonic() + 90
                while True:
                    try:
                        home = request_page(port, "/accueil")
                        break
                    except (URLError, TimeoutError):
                        if server.poll() is not None or time.monotonic() >= deadline:
                            raise RuntimeError("The bundled server did not start.")
                        time.sleep(0.5)
                for path, marker in (
                    ("/accueil", "NotesShare+"),
                    ("/auth/login-page", "Connexion"),
                    ("/auth/static/login.js", "form-login"),
                    ("/auth/static/change-password.js", "form-mot-de-passe"),
                    ("/static/home.js", "/info/top-sheets"),
                    ("/static/note_editor.js", "documentData"),
                    ("/static/note_editor_vendor.js", "window.NoteEditor"),
                    ("/static/documents.css", "note-workspace"),
                    ("/static/editor.css", "note-workspace"),
                    (f"/fiches/{note_id}/lire", '<span class="k">fn</span>'),
                ):
                    page = home if path == "/accueil" else request_page(port, path)
                    if marker not in page:
                        raise RuntimeError(f"Expected bundled content is missing from {path}")
                pdf_page = request_page(port, f"/fiches/{pdf_id}/apercu-image", binary=True)
                if not pdf_page.startswith(b"\x89PNG\r\n\x1a\n"):
                    raise RuntimeError("The bundled PDFium library did not render a page.")
                for theme in ("papier", "azur", "nuit"):
                    with urlopen(f"http://127.0.0.1:{port}/static/themes/{theme}.jpg", timeout=3) as preview:
                        if preview.headers.get_content_type() != "image/jpeg" or preview.read(3) != b"\xff\xd8\xff":
                            raise RuntimeError(f"The bundled {theme} theme preview is missing.")
                request_page(port, "/missing-smoke-page", status=404)
                if (data / "users.db").stat().st_size == 0:
                    raise RuntimeError("The bundled server did not initialize SQLite.")
            except Exception:
                print(log_path.read_text(encoding="utf-8", errors="replace"))
                raise
            finally:
                stop_server(server)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    args = parser.parse_args()
    smoke(args.binary.resolve(strict=True))
    print("Executable startup and bundled assets verified.")


if __name__ == "__main__":
    main()
