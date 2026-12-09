"""Run an executable against a new instance and check its bundled assets."""

import argparse
import json
import os
import signal
import socket
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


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


def request_page(port, path, status=200):
    try:
        response = urlopen(f"http://127.0.0.1:{port}{path}", timeout=3)
    except HTTPError as error:
        response = error
    with response:
        if response.code != status:
            raise RuntimeError(f"{path} returned {response.code}, expected {status}")
        return response.read().decode("utf-8")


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
                ):
                    page = home if path == "/accueil" else request_page(port, path)
                    if marker not in page:
                        raise RuntimeError(f"Expected bundled content is missing from {path}")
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
