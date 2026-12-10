"""Sheets without an owner: staff list them and assign each one to an account."""

from flask import jsonify, render_template, request, url_for

from internal.database.model import Sheet, User, db
from internal.utils.files import location_cache
from internal.utils.security import is_uuid


def orphan_page(prefix):
    """Render the sheets without an owner and the accounts that can receive them."""
    sheets = Sheet.query.filter(Sheet.owner_id.is_(None)).order_by(
        Sheet.updated_at.desc(), Sheet.id
    ).paginate(per_page=25, error_out=False)
    accounts = User.query.filter(User.is_ban.is_(False)).order_by(User.surname, User.name, User.username).all()
    return render_template("orphan_sheets.html", sheets=sheets, accounts=accounts, prefix=prefix)


def assign_sheet(prefix, file_id):
    """Give a sheet without an owner to an active account. An owned sheet is never reassigned."""
    sheet = db.session.get(Sheet, file_id) if is_uuid(file_id) else None
    if sheet is None:
        return jsonify(error="Fiche introuvable"), 404
    user_id = request.form.get("user_id", "")
    account = db.session.get(User, user_id) if is_uuid(user_id) else None
    if account is None or account.is_ban:
        return jsonify(error="Compte introuvable"), 404
    metadata = {**sheet.metadata_json, "author": account.username}
    # The condition keeps a concurrent assignment from being overwritten.
    changed = Sheet.query.filter(Sheet.id == file_id, Sheet.owner_id.is_(None)).update(
        {Sheet.owner_id: account.id, Sheet.metadata_json: metadata}, synchronize_session=False,
    )
    if not changed:
        db.session.rollback()
        return jsonify(error="Cette fiche a déjà un propriétaire."), 409
    account.uploaded_files = [*(account.uploaded_files or []), file_id]
    account.uploaded_metadatas = {**(account.uploaded_metadatas or {}), file_id: location_cache(metadata)}
    db.session.commit()
    return jsonify(message="Fiche attribuée", redirect=url_for(f"{prefix.strip('/')}.fiches_sans_proprietaire"))
