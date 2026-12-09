"""A desktop installer for NotesShare+ that runs the same bootstrap as the terminal."""

import argparse
import ctypes
import json
import os
import platform
import queue
import signal
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, build_opener
import webbrowser


ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
GUIDE = "https://github.com/Python-Nath/noteshare-plus/blob/main/README.md#graphical-installer"
METHODS = {
    "PyInstaller": ("pyinstaller", "Exécutable autonome. Python n’est pas requis."),
    "Python": ("python", "Installation depuis le code source. Python 3.13 ou plus récent."),
    "Docker": ("docker", "Serveur en arrière-plan avec Docker Compose."),
    "Nuitka": ("nuitka", "Exécutable autonome compilé. Python n’est pas requis."),
}
HTTPS_MODES = {
    "HTTP local": ("no", "Accès sur cet ordinateur, sans certificat."),
    "Certificat auto-signé": ("self-signed", "Pour localhost, un nom interne ou une IP privée. Docker requis."),
    "Let’s Encrypt": ("letsencrypt", "Domaine ou IP publique. Ports 80 et 443 accessibles et Docker requis."),
}
PALETTE = {"ink": "#142b29", "muted": "#46615d", "bg": "#edf4f2", "card": "#ffffff", "green": "#126b59"}
READY = "NOTESHARE_PLUS_READY "


def installer_command(env):
    """Select the native launcher and expose bundled scripts without command interpolation."""
    if os.name == "nt":
        env["NOTESHARE_PLUS_BOOTSTRAP"] = str(ROOT / "scripts/install.ps1")
        command = (
            "& ([scriptblock]::Create([IO.File]::ReadAllText($env:NOTESHARE_PLUS_BOOTSTRAP))) "
            "-Mode $env:NOTESHARE_PLUS_MODE"
        )
        return ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command]
    return ["bash", str(ROOT / "scripts/install.sh"), env["NOTESHARE_PLUS_MODE"]]


def start_process(env, log):
    """Start an independent server process with stdout and stderr directed to a private log."""
    command = installer_command(env)
    if os.name == "nt":
        # The frozen application's DLL directory must not leak into system executables.
        bundled = getattr(sys, "_MEIPASS", None)
        if bundled:
            ctypes.windll.kernel32.SetDllDirectoryW(None)
        try:
            return subprocess.Popen(
                command, env=env, stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        finally:
            if bundled:
                ctypes.windll.kernel32.SetDllDirectoryW(bundled)
    for name in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH"):
        previous = env.get(name + "_ORIG")
        if getattr(sys, "frozen", False):
            if previous is None:
                env.pop(name, None)
            else:
                env[name] = previous
    env["PATH"] = os.pathsep.join((env.get("PATH", os.defpath), "/opt/homebrew/bin", "/usr/local/bin"))
    return subprocess.Popen(
        command, env=env, stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT,
        start_new_session=True,
    )


class Installer:
    """Expose the install settings, live progress and support links in one window."""

    def __init__(self, window):
        self.window = window
        self.window.title("NotesShare+ · Installation")
        self.window.geometry("1040x760")
        self.window.minsize(860, 720)
        self.window.configure(bg=PALETTE["bg"])
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.window.bind("<F1>", lambda _event: self.help())
        self.method = tk.StringVar(value="PyInstaller")
        if platform.system() != "Darwin" and platform.machine().lower() not in ("amd64", "x86_64"):
            self.method.set("Python")
        self.https = tk.StringVar(value="HTTP local")
        self.folder = tk.StringVar(value=str(Path.home() / "noteshare-plus"))
        self.address = tk.StringVar()
        self.email = tk.StringVar()
        self.username = tk.StringVar(value="owner")
        self.password = tk.StringVar()
        self.trust = tk.BooleanVar()
        self.agree = tk.BooleanVar()
        self.status = tk.StringVar(value="Prêt à installer")
        self.events = queue.Queue()
        self.process = None
        self.running = False
        self.ready = False
        self.url = None
        self.log_dir = None

        style = ttk.Style(window)
        style.theme_use("clam")
        style.configure("TFrame", background=PALETTE["bg"])
        style.configure("TEntry", padding=(8, 5), bordercolor="#a4beb7", fieldbackground="#f7faf9", foreground=PALETTE["ink"])
        style.configure("TCombobox", padding=(8, 5), bordercolor="#a4beb7", arrowsize=13, foreground=PALETTE["ink"])
        style.map("TCombobox", fieldbackground=[("readonly", "#f7faf9")], selectbackground=[("readonly", "#f7faf9")],
                  selectforeground=[("readonly", PALETTE["ink"])])
        style.configure("Horizontal.TProgressbar", background=PALETTE["green"], troughcolor="#e8f2ef",
                        bordercolor="#d3e2dd", lightcolor=PALETTE["green"], darkcolor=PALETTE["green"])
        style.configure("Card.TFrame", background=PALETTE["card"])
        style.configure("Card.TLabel", background=PALETTE["card"], foreground=PALETTE["ink"])
        style.configure("Muted.TLabel", background=PALETTE["card"], foreground=PALETTE["muted"])
        style.configure("Heading.TLabel", background=PALETTE["card"], foreground=PALETTE["ink"], font=("TkDefaultFont", 15, "bold"))
        style.configure("Card.TCheckbutton", background=PALETTE["card"], foreground=PALETTE["ink"])
        style.configure("Accent.TButton", background=PALETTE["green"], foreground="white", padding=(15, 9))
        style.map("Accent.TButton", background=[("active", "#0c594a"), ("disabled", "#adbfba")])
        style.configure("TButton", padding=(10, 7), background="#f7faf9", foreground=PALETTE["ink"], bordercolor="#adc4bd")
        style.map("TButton", background=[("active", "#e0f0eb")], foreground=[("disabled", "#7d928e")])

        header = tk.Frame(window, bg=PALETTE["ink"], padx=26, pady=20)
        header.pack(fill="x")
        tk.Label(header, text="NotesShare+", bg=PALETTE["ink"], fg="white", font=("TkDefaultFont", 25, "bold")).pack(anchor="w")
        tk.Label(header, text="Installer et configurer le serveur de fiches", bg=PALETTE["ink"], fg="#b5e5d7").pack(anchor="w")
        content = ttk.Frame(window, padding=16)
        content.pack(fill="both", expand=True)
        content.columnconfigure(0, weight=3, uniform="panels")
        content.columnconfigure(1, weight=2, uniform="panels")
        content.rowconfigure(0, weight=1)
        fields = ttk.Frame(content, padding=16, style="Card.TFrame")
        fields.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        fields.columnconfigure(0, weight=1)
        ttk.Label(fields, text="Configuration", style="Heading.TLabel").pack(anchor="w", pady=(0, 10))
        self.select(fields, "Méthode d’installation", self.method, METHODS)
        self.method_help = ttk.Label(fields, style="Muted.TLabel", wraplength=430)
        self.method_help.pack(anchor="w", pady=(2, 9))
        self.select(fields, "Connexion", self.https, HTTPS_MODES)
        self.https_help = ttk.Label(fields, style="Muted.TLabel", wraplength=430)
        self.https_help.pack(anchor="w", pady=(2, 5))
        self.tls_fields = ttk.Frame(fields, style="Card.TFrame")
        self.entry(self.tls_fields, "Nom de domaine ou adresse IP", self.address)
        self.public_fields = ttk.Frame(self.tls_fields, style="Card.TFrame")
        self.entry(self.public_fields, "Adresse e-mail de contact", self.email)
        ttk.Checkbutton(self.public_fields, text="J’accepte les conditions de Let’s Encrypt", variable=self.agree, style="Card.TCheckbutton").pack(anchor="w")
        self.trust_field = ttk.Checkbutton(self.tls_fields, text="Ajouter l’autorité aux certificats de confiance", variable=self.trust, style="Card.TCheckbutton")
        self.tls_fields.pack(fill="x")
        ttk.Label(fields, text="Dossier d’installation", style="Card.TLabel").pack(anchor="w", pady=(5, 2))
        path_row = ttk.Frame(fields, style="Card.TFrame")
        path_row.pack(fill="x", pady=(0, 5))
        ttk.Entry(path_row, textvariable=self.folder).pack(side="left", fill="x", expand=True)
        ttk.Button(path_row, text="Parcourir…", command=self.browse).pack(side="left", padx=(6, 0))

        account = ttk.Frame(fields, style="Card.TFrame")
        account.pack(fill="x")
        for label, variable, mask in (("Identifiant propriétaire", self.username, ""), ("Mot de passe provisoire", self.password, "●")):
            group = ttk.Frame(account, style="Card.TFrame")
            group.pack(side="left", fill="x", expand=True, padx=(0, 6))
            self.entry(group, label, variable, mask)
        ttk.Label(fields, text="10 caractères minimum. Un compte existant est conservé.", style="Muted.TLabel", wraplength=430).pack(anchor="w")

        progress = ttk.Frame(content, padding=16, style="Card.TFrame")
        progress.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        ttk.Label(progress, text="Suivi de l’installation", style="Heading.TLabel").pack(anchor="w")
        ttk.Label(progress, textvariable=self.status, style="Muted.TLabel", wraplength=285).pack(anchor="w", pady=(5, 12))
        self.bar = ttk.Progressbar(progress, mode="indeterminate")
        self.bar.pack(fill="x", pady=(0, 12))
        console = ttk.Frame(progress, style="Card.TFrame")
        console.pack(fill="both", expand=True)
        self.console = tk.Text(console, bg="#102522", fg="#d4ebe4", font="TkFixedFont", state="disabled", wrap="word", padx=12, pady=10, width=28, height=8, relief="flat")
        scrollbar = ttk.Scrollbar(console, orient="vertical", command=self.console.yview)
        self.console.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.console.pack(side="left", fill="both", expand=True)
        self.write("Les étapes et les erreurs apparaîtront ici.\n")

        actions = ttk.Frame(window, padding=(16, 0, 16, 15))
        actions.pack(fill="x")
        ttk.Button(actions, text="Aide · F1", command=self.help).pack(side="left")
        ttk.Button(actions, text="Guide en ligne", command=lambda: webbrowser.open(GUIDE)).pack(side="left", padx=8)
        self.install_button = ttk.Button(actions, text="Installer", command=self.start, style="Accent.TButton")
        self.install_button.pack(side="right")
        self.open_button = ttk.Button(actions, text="Ouvrir le site", command=self.open_site, state="disabled")
        self.open_button.pack(side="right", padx=8)
        self.method.trace_add("write", self.refresh)
        self.https.trace_add("write", self.refresh)
        self.refresh()
        self.window.after(100, self.poll)

    def select(self, parent, label, variable, choices):
        ttk.Label(parent, text=label, style="Card.TLabel").pack(anchor="w", pady=(3, 2))
        ttk.Combobox(parent, textvariable=variable, values=list(choices), state="readonly").pack(fill="x")

    def entry(self, parent, label, variable, mask=""):
        ttk.Label(parent, text=label, style="Card.TLabel").pack(anchor="w", pady=(4, 2))
        ttk.Entry(parent, textvariable=variable, show=mask).pack(fill="x", pady=(0, 4))

    def refresh(self, *_):
        self.method_help.configure(text=METHODS[self.method.get()][1])
        mode, description = HTTPS_MODES[self.https.get()]
        self.https_help.configure(text=description)
        if mode == "no":
            self.tls_fields.pack_forget()
            return
        self.tls_fields.pack(fill="x", after=self.https_help)
        self.public_fields.pack_forget()
        self.trust_field.pack_forget()
        if mode == "self-signed":
            self.trust_field.pack(anchor="w")
        else:
            self.public_fields.pack(fill="x")

    def browse(self):
        chosen = filedialog.askdirectory(parent=self.window)
        if chosen:
            self.folder.set(chosen)

    def help(self):
        messagebox.showinfo(
            "Aide à l’installation",
            "• PyInstaller et Nuitka utilisent les exécutables de GitHub Releases.\n"
            "• Python installe le projet dans un environnement virtuel.\n"
            "• Docker et les deux modes HTTPS nécessitent Docker Compose. Sur Windows et macOS, "
            "activez le réseau hôte dans Docker Desktop pour le HTTPS.\n\n"
            "Le journal indique les dépendances manquantes et les autorisations demandées. "
            "Si une opération exige un mot de passe administrateur, préparez-la dans un terminal puis relancez. "
            "Le guide en ligne détaille les certificats et l’accès depuis un autre appareil.\n\n"
            "Une fois le serveur prêt, ouvrez le site et connectez-vous pour terminer la configuration.",
            parent=self.window,
        )

    def start(self):
        method = METHODS[self.method.get()][0]
        tls = HTTPS_MODES[self.https.get()][0]
        host = self.address.get().strip() if tls != "no" else ""
        email = self.email.get().strip() if tls == "letsencrypt" else ""
        username, password = self.username.get().strip(), self.password.get()
        folder = self.folder.get().strip()
        if not folder or not 1 <= len(username) <= 80 or not 10 <= len(password) <= 200 or username.casefold() == password.casefold():
            messagebox.showerror("Configuration incomplète", "Indiquez un dossier, un identifiant et un mot de passe provisoire de 10 à 200 caractères, différent de l’identifiant.", parent=self.window)
            return
        if tls == "letsencrypt" and (not host or "@" not in email or not self.agree.get()):
            messagebox.showerror("Configuration HTTPS", "Indiquez une adresse publique et un e-mail, puis acceptez les conditions de Let’s Encrypt.", parent=self.window)
            return
        if method in ("pyinstaller", "nuitka") and platform.system() != "Darwin" and platform.machine().lower() not in ("amd64", "x86_64"):
            messagebox.showerror("Architecture", "Choisissez Python ou Docker sur cette architecture.", parent=self.window)
            return
        env = dict(os.environ, NOTESHARE_PLUS_GUI="yes", NOTESHARE_PLUS_MODE=method, NOTESHARE_PLUS_HOME=str(Path(folder).expanduser().absolute()),
                   NOTESHARE_PLUS_HTTPS=tls, NOTESHARE_PLUS_HOST=host, NOTESHARE_PLUS_EMAIL=email,
                   NOTESHARE_PLUS_TRUST_CA="yes" if tls == "self-signed" and self.trust.get() else "no",
                   NO_COLOR="1", PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8")
        credentials = (json.dumps({"username": username, "password": password}, ensure_ascii=True) + "\n").encode("ascii")
        self.password.set("")
        self.status.set("Installation en cours…")
        self.running = True
        self.ready = False
        self.log_dir = Path(tempfile.mkdtemp(prefix="noteshare-installer-"))
        self.install_button.configure(state="disabled")
        self.bar.start()
        self.write("\n— Installation de NotesShare+ —\n")
        threading.Thread(target=self.worker, args=(env, credentials, self.log_dir / "installation.log"), daemon=True).start()

    def worker(self, env, credentials, log_path):
        try:
            with log_path.open("wb") as target, log_path.open("rb") as reader:
                self.process = start_process(env, target)
                try:
                    with self.process.stdin as pipe:
                        pipe.write(credentials)
                except BrokenPipeError:
                    # The installer may have already written its diagnostic to the log.
                    pass
                del credentials
                while True:
                    line = reader.readline()
                    if line and not line.endswith(b"\n") and self.process.poll() is None:
                        reader.seek(-len(line), 1)
                    elif line:
                        text = line.decode("utf-8", errors="replace")
                        if text.startswith(READY):
                            port, _, url = text.removeprefix(READY).strip().partition(" ")
                            parsed = urlsplit(url)
                            if url and (parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.path != "/accueil"):
                                raise ValueError("Unexpected site URL from the terminal installer.")
                            if not port.isdecimal() or not 1 <= int(port) <= 65535:
                                raise ValueError("Unexpected site port from the terminal installer.")
                            kind = "ready" if self.wait_for_site(int(port)) else "waiting"
                            self.events.put((kind, url))
                        else:
                            self.events.put(("log", text))
                        continue
                    elif self.process.poll() is not None:
                        self.events.put(("exit", self.process.returncode))
                        return
                    time.sleep(0.1)
        except (OSError, ValueError) as error:
            self.events.put(("log", f"\n{error}\n"))
            self.events.put(("exit", 1))

    def wait_for_site(self, port):
        local = build_opener(ProxyHandler({}))
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            try:
                with local.open(f"http://127.0.0.1:{port}/accueil", timeout=1.5) as response:
                    if b"NotesShare+" in response.read(256 * 1024):
                        return True
            except (URLError, OSError):
                pass
            if self.process.poll() not in (None, 0):
                break
            time.sleep(0.25)
        return False

    def poll(self):
        for _ in range(120):
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "log":
                self.write(value)
            elif kind in ("ready", "waiting"):
                self.url = value
                self.ready = True
                if kind == "waiting":
                    self.status.set("Le serveur ne répond pas encore. Consultez le journal.")
                elif value:
                    self.status.set("Le serveur est prêt.")
                else:
                    self.status.set("Installation terminée. Consultez le journal.")
                if value:
                    self.open_button.configure(state="normal")
                    if kind == "ready" and os.environ.get("NOTESHARE_PLUS_OPEN_BROWSER") != "no":
                        self.open_site()
                self.bar.stop()
            else:
                self.running = False
                self.bar.stop()
                if value:
                    self.status.set("Installation interrompue. Consultez le journal.")
                    self.install_button.configure(state="normal")
                    self.open_button.configure(state="disabled")
                    self.url = None
                elif not self.url:
                    self.status.set("Installation terminée. Consultez l’adresse dans le journal.")
                    self.install_button.configure(state="normal")
        self.window.after(100, self.poll)

    def write(self, text):
        self.console.configure(state="normal")
        self.console.insert("end", text)
        self.console.see("end")
        self.console.configure(state="disabled")

    def open_site(self):
        if self.url:
            webbrowser.open(self.url)

    def close(self):
        if self.running and not self.ready:
            if not messagebox.askokcancel("Installation en cours", "Arrêter l’installation et fermer la fenêtre ?", parent=self.window):
                return
            if self.process is not None and self.process.poll() is None:
                if os.name == "nt":
                    subprocess.Popen(["taskkill.exe", "/T", "/F", "/PID", str(self.process.pid)],
                                     creationflags=subprocess.CREATE_NO_WINDOW)
                else:
                    try:
                        os.killpg(self.process.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
        if self.running and self.ready and not messagebox.askokcancel(
            "Fermer le programme d’installation", "Le serveur restera en cours d’exécution.", parent=self.window,
        ):
            return
        self.window.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    window = tk.Tk()
    installer = Installer(window)
    if args.self_test:
        window.update()
        for choice in HTTPS_MODES:
            installer.https.set(choice)
            window.update()
        command = installer_command({"NOTESHARE_PLUS_MODE": "python"})
        assert command and (ROOT / "scripts/install.sh").is_file() and (ROOT / "scripts/install.ps1").is_file()
        args.self_test.write_text("NotesShare+ installer OK\n", encoding="utf-8")
        window.destroy()
        return
    window.mainloop()


if __name__ == "__main__":
    main()
