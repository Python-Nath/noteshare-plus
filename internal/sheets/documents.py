"""Public sheet previews and owner-only editing for native .note documents."""

import pypdfium2 as pdfium
from flask import Blueprint, jsonify, render_template, request, send_file, url_for
from flask_jwt_extended import jwt_required
from PIL import Image
from pygments.lexers import get_all_lexers
from werkzeug.utils import secure_filename

from internal.database.model import Sheet, db
from internal.utils.access import optional_user, require_user
from internal.utils.files import public_metadata, store_sheet, update_file
from internal.utils.http import error_response
from internal.note_editor import MAX_NOTE_BYTES, validate_note
from internal.note_editor.render import highlight_input
from internal.utils.previews import (
    MAX_PREVIEW, RASTER, image_preview, note_blocks, pdf_preview, preview_content, sheet_extension,
)
from internal.utils.security import is_uuid


documents_bp = Blueprint("documents", __name__, url_prefix="/fiches")
CODE_LANGUAGES = sorted(
    {(name, aliases[0]) for name, aliases, _, _ in get_all_lexers(plugins=False) if aliases},
    key=lambda item: item[0].casefold(),
)


def _sheet(file_id):
    return db.session.get(Sheet, file_id) if is_uuid(file_id) else None


def _native_owner(file_id):
    user, error = require_user()
    if error:
        return None, None, error
    sheet = _sheet(file_id)
    if sheet is None or not sheet.metadata_json.get("note_revision"):
        return None, None, error_response("Fiche introuvable", 404)
    if sheet.owner_id != user.id:
        return None, None, error_response("Accès refusé", 403)
    return user, sheet, None


def _editor(sheet=None):
    """Do not embed document bytes before verifying ownership."""
    return render_template(
        "note_editor.html",
        metadata=public_metadata(sheet.metadata_json) if sheet else {},
        document={"version": 1, "blocks": note_blocks(sheet.body) if sheet else []},
        revision=sheet.metadata_json["note_revision"] if sheet else None,
        save_url=url_for("documents.edit_note", file_id=sheet.id) if sheet else url_for("documents.create_note"),
        languages=CODE_LANGUAGES,
        course={key: request.args.get(key, "") for key in ("matiere", "classe", "specialite")},
    )


def _read_document():
    request.max_content_length = MAX_NOTE_BYTES + 32 * 1024
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, None, (jsonify(error="Un objet JSON est requis"), 400)
    try:
        return data, validate_note(data.get("document")), None
    except ValueError as error:
        return None, None, (jsonify(error=str(error)), 400)


@documents_bp.errorhandler(413)
def oversized_document(_error):
    return jsonify(error="La fiche dépasse 12 Mo."), 413


@documents_bp.route("/creer", methods=["GET", "POST"])
@jwt_required()
def create_note():
    """Create and publish a new native sheet with the current account as author."""
    user, error = require_user()
    if error:
        return error
    if request.method == "GET":
        return _editor()
    data, body, error = _read_document()
    if error:
        return error
    category = tuple(data.get(key) for key in ("matiere", "classe", "specialite"))
    title = data.get("title")
    original = secure_filename(title[:120]) if isinstance(title, str) else ""
    return store_sheet(user, category, (original or "fiche") + ".note", body, title, data.get("desc"), native=True)


@documents_bp.route("/<file_id>/editeur", methods=["GET", "POST"])
@jwt_required()
def edit_note(file_id):
    """Load an owned note or apply an optimistic, revision-checked edit."""
    user, sheet, error = _native_owner(file_id)
    if error:
        return error
    if request.method == "GET":
        return _editor(sheet)
    data, body, error = _read_document()
    if error:
        return error
    return update_file(user, sheet.id, data, None, acteur=user, note_body=body, revision=data.get("revision"))


@documents_bp.post("/brouillon/apercu")
@jwt_required()
def draft_preview():
    """Use the same safe renderer for unpublished notes and the public reader."""
    _, error = require_user()
    if error:
        return error
    _, body, error = _read_document()
    if error:
        return error
    return jsonify(html=render_template("note_blocks.html", blocks=note_blocks(body)))


@documents_bp.post("/brouillon/surligner")
@jwt_required()
def highlight_draft_code():
    """Return escaped syntax spans for a bounded code editor input."""
    _, error = require_user()
    if error:
        return error
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="An object is required."), 400
    try:
        html = highlight_input(data.get("text", ""), data.get("language", ""))
    except ValueError as error:
        return jsonify(error=str(error)), 400
    return jsonify(html=html)


@documents_bp.get("/<file_id>/lire")
def view_sheet(file_id):
    """Read a sheet without recording a download in its counters or history."""
    sheet = _sheet(file_id)
    if sheet is None:
        return error_response("Fiche introuvable", 404)
    extension = sheet_extension(sheet)
    viewer = preview_content(sheet, extension)
    user = optional_user()
    edit_url = (url_for("documents.edit_note", file_id=sheet.id)
                if user and sheet.owner_id == user.id and sheet.metadata_json.get("note_revision") else None)
    if viewer["kind"] == "pdf":
        viewer["page"] = max(1, min(viewer["pages"], request.args.get("page", 1, type=int)))
    return render_template("sheet_viewer.html", sheet=public_metadata(sheet.metadata_json),
                           viewer=viewer, extension=extension, edit_url=edit_url)


@documents_bp.get("/<file_id>/apercu-image")
def raster_page(file_id):
    """Return sanitized raster pixels only, never the original upload."""
    sheet = _sheet(file_id)
    if sheet is None or sheet.size > MAX_PREVIEW:
        return error_response("Aperçu indisponible.", 404)
    extension = sheet_extension(sheet)
    try:
        if extension == ".pdf":
            page = request.args.get("page", 1, type=int)
            return send_file(pdf_preview(sheet.body, page), mimetype="image/png")
        if extension in RASTER:
            return send_file(image_preview(sheet.body), mimetype="image/webp")
    except (ValueError, OSError, Image.DecompressionBombError, pdfium.PdfiumError):
        pass
    return error_response("Aperçu indisponible.", 404)
