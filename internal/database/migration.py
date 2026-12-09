"""Seed the course catalog and explicitly migrate a legacy installation."""

import json
from datetime import datetime, timezone
from pathlib import Path

import click
from sqlalchemy.dialects.sqlite import insert
from werkzeug.utils import secure_filename

from internal.database.model import Course, IssueReport, Sheet, SiteSetting, User, db
from internal.utils.security import is_uuid, segment_ok, valid_stored_name


def owner_username(value):
    """Normalize and validate a first-owner username before asking for a password."""
    username = value.strip()
    if not 0 < len(username) <= 80:
        raise click.BadParameter("Saisis un identifiant de 1 à 80 caractères.")
    if User.query.filter_by(username=username).first():
        raise click.BadParameter("Cet identifiant existe déjà.")
    return username


def owner_password(username, value):
    """Validate the temporary owner password without echoing it."""
    if not 10 <= len(value) <= 200:
        raise click.BadParameter("Le mot de passe provisoire doit contenir entre 10 et 200 caractères.")
    if username.casefold() == value.casefold():
        raise click.BadParameter("Choisis un mot de passe différent de l’identifiant.")
    return value


def seed_courses():
    catalog = Path(__file__).with_name("courses.json")
    rows = [
        dict(subject=subject, school_class=school_class, speciality=speciality)
        for subject, school_class, speciality in json.loads(catalog.read_text(encoding="utf-8"))
    ]
    db.session.execute(insert(Course).values(rows).on_conflict_do_nothing())


def _inside(path, parent):
    return not path.is_symlink() and path.resolve() == parent / path.relative_to(parent)


def import_legacy(root):
    """Import legacy documents in one transaction while leaving original files intact."""
    root = root.resolve()
    courses = root / "matiere"
    uploads = root / "uploads"
    if not courses.is_dir() or not uploads.is_dir():
        raise ValueError("Le dossier source doit contenir matiere/ et uploads/.")
    seen = set()
    count = 0
    users = {user.username: user.id for user in User.query}
    for path in sorted(courses.glob("*/*/*")):
        if path.is_dir() and _inside(path, root):
            subject, school_class, speciality = path.relative_to(courses).parts
            if all(segment_ok(part) for part in (subject, school_class, speciality)):
                db.session.execute(insert(Course).values(
                    subject=subject, school_class=school_class, speciality=speciality,
                ).on_conflict_do_nothing())
    for path in sorted(courses.rglob("*.json")):
        parts = path.relative_to(courses).parts
        if len(parts) != 4 or not _inside(path, root):
            raise ValueError(f"Chemin de fiche invalide : {path.relative_to(root)}")
        subject, school_class, speciality, _ = parts
        meta = json.loads(path.read_text(encoding="utf-8"))
        file_id = path.stem
        if (
            not isinstance(meta, dict) or not is_uuid(file_id) or file_id != meta.get("id")
            or file_id in seen or not valid_stored_name(file_id, meta.get("filename"))
            or (subject, school_class, speciality) != tuple(meta.get(key) for key in ("matiere", "classe", "specialite"))
            or db.session.get(Course, (subject, school_class, speciality)) is None
            or not isinstance(meta.get("author"), str)
        ):
            raise ValueError(f"Métadonnées invalides ou en double : {path.relative_to(root)}")
        seen.add(file_id)
        if db.session.get(Sheet, file_id) is not None:
            continue
        file_path = uploads / meta["filename"]
        if not file_path.is_file() or not _inside(file_path, root):
            raise ValueError(f"Document manquant ou invalide : {file_path.relative_to(root)}")
        body = file_path.read_bytes()
        meta["original_filename"] = secure_filename(str(meta.get("original_filename") or "fiche")) or "fiche"
        db.session.add(Sheet(
            id=file_id, owner_id=users.get(meta["author"]), subject=subject, school_class=school_class,
            speciality=speciality, metadata_json=meta, body=body, size=len(body),
            updated_at=datetime.fromtimestamp(file_path.stat().st_mtime, timezone.utc).replace(tzinfo=None),
        ))
        db.session.flush()
        count += 1

    state = root / "instance/site_status.json"
    if state.is_file() and _inside(state, root) and db.session.get(SiteSetting, "suspension") is None:
        value = json.loads(state.read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            raise ValueError("État historique du site invalide.")
        db.session.add(SiteSetting(key="suspension", value=value))

    for path in sorted((root / "contact_message").glob("priority_*/*.txt")):
        if not _inside(path, root):
            raise ValueError(f"Chemin de signalement invalide : {path.relative_to(root)}")
        from uuid import NAMESPACE_URL, uuid5

        report_id = str(uuid5(NAMESPACE_URL, str(path.relative_to(root))))
        if db.session.get(IssueReport, report_id) is not None:
            continue
        first, _, message = path.read_text(encoding="utf-8").partition("\nMessage: \n")
        priority = int(path.parent.name.removeprefix("priority_"))
        if priority not in range(1, 6):
            raise ValueError(f"Priorité historique invalide : {path.relative_to(root)}")
        db.session.add(IssueReport(
            id=report_id, author_id="", title=first.splitlines()[0].removeprefix("Title: "),
            message=message, priority=priority,
        ))
    db.session.commit()
    return count


def register_storage_commands(app):
    @app.cli.command("importer-ancien-site")
    @click.argument("source", type=click.Path(path_type=Path, exists=True, file_okay=False))
    def migrate_command(source):
        """Import legacy documents into a database already restored from backup."""
        try:
            count = import_legacy(source)
        except (OSError, ValueError, UnicodeError) as error:
            db.session.rollback()
            raise click.ClickException(str(error)) from error
        click.echo(f"{count} fiche(s) importée(s).")

    @app.cli.command("creer-proprietaire")
    @click.option("--identifiant")
    @click.option("--mot-de-passe")
    def create_owner(identifiant, mot_de_passe):
        """Create the first owner using a temporary password chosen on the server."""
        from werkzeug.security import generate_password_hash

        if User.query.filter_by(role="owner").first():
            raise click.ClickException("Le propriétaire existe déjà.")
        username = owner_username(identifiant) if identifiant is not None else click.prompt("Owner username", value_proc=owner_username)

        def validate_password(value):
            return owner_password(username, value)

        password = validate_password(mot_de_passe) if mot_de_passe is not None else click.prompt(
            "Temporary password", hide_input=True, confirmation_prompt=True, value_proc=validate_password,
        )
        db.session.add(User(
            username=username, name="Propriétaire", surname="Site", role="owner",
            password=generate_password_hash(password), must_change_password=True,
        ))
        db.session.merge(SiteSetting(key="initial_setup", value=True))
        db.session.commit()
        click.echo("Propriétaire créé. Connecte-toi au site pour choisir le mot de passe définitif et terminer la configuration.")

    @app.cli.command("ensure-owner")
    @click.option("--credentials-stdin", is_flag=True, help="Read one JSON line from the installer.")
    @click.pass_context
    def ensure_owner(ctx, credentials_stdin):
        """Prompt for a first owner only if none is configured."""
        if User.query.filter_by(role="owner").first():
            click.echo("NotesShare+ already has an owner.")
            return
        if credentials_stdin:
            try:
                credentials = json.loads(click.get_text_stream("stdin").readline(4096))
                username, password = credentials["username"], credentials["password"]
                if not isinstance(username, str) or not isinstance(password, str):
                    raise ValueError
            except (ValueError, KeyError, TypeError):
                raise click.ClickException("Invalid owner input from the installer.") from None
        else:
            username = password = None
        ctx.invoke(create_owner, identifiant=username, mot_de_passe=password)
