"""Validate path segments, user text, and upload extensions before storing or serving documents."""

import re
import uuid
from pathlib import Path

from werkzeug.utils import secure_filename


# Source files are served as attachments or rendered as escaped text.
# HTML and SVG uploads are excluded.
EXTENSIONS_AUTORISEES = {
    ".pdf",
    ".txt",
    ".md",
    ".csv",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".doc",
    ".docx",
    ".ppt",
    ".pptx",
    ".xls",
    ".xlsx",
    ".odt",
    ".odp",
    ".ods",
    ".zip",
    ".py", ".pyw", ".rs", ".js", ".mjs", ".jsx", ".ts", ".tsx",
    ".c", ".h", ".cpp", ".hpp", ".cs", ".java", ".kt", ".go", ".swift",
    ".rb", ".php", ".lua", ".sh", ".bash", ".ps1", ".r", ".jl", ".sql",
    ".json", ".yaml", ".yml", ".toml", ".xml", ".css", ".scss",
    ".dart", ".ex", ".exs", ".erl", ".fs", ".hs", ".scala", ".zig",
    ".asm", ".s", ".tex", ".diff", ".patch", ".ini", ".log",
}

# Accept only alphanumeric course path segments with optional hyphens and underscores.
_SEGMENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$")


def segment_ok(name):
    """Check whether the name is a valid course path segment."""
    return isinstance(name, str) and _SEGMENT.fullmatch(name) is not None


def is_uuid(value):
    """Accept only a lowercase version 4 UUID in canonical form."""
    if not isinstance(value, str):
        return False
    try:
        parsed = uuid.UUID(value)
    except (ValueError, AttributeError, TypeError):
        return False
    return parsed.version == 4 and str(parsed) == value


def clean_text(value, max_length):
    """Clean a title or description and return None for invalid input."""
    if not isinstance(value, str):
        return None
    value = value.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not value or len(value) > max_length or "\x00" in value:
        return None
    return value


def extension_allowed(filename):
    """Check whether the file extension is allowed."""
    if not isinstance(filename, str):
        return False
    return Path(filename).suffix.lower() in EXTENSIONS_AUTORISEES


def valid_stored_name(file_id, stored_name):
    """Check a stored upload name against its ID and filename restrictions."""
    if not is_uuid(file_id) or not isinstance(stored_name, str):
        return False
    if stored_name != Path(stored_name).name:
        return False
    if "/" in stored_name or "\\" in stored_name or "\x00" in stored_name:
        return False
    # Reject any stored filename that secure_filename would change.
    if secure_filename(stored_name) != stored_name:
        return False
    if not stored_name.startswith(file_id + "_"):
        return False
    return extension_allowed(stored_name) or Path(stored_name).suffix.lower() == ".note"


def stored_name(file_id, original_filename):
    """Build the unique safe storage name or return None for an unsupported filename."""
    cleaned = secure_filename(original_filename or "")
    if not cleaned or not (extension_allowed(cleaned) or Path(cleaned).suffix.lower() == ".note"):
        return None
    suffix = Path(cleaned).suffix.lower()
    if len(cleaned) > 100:
        cleaned = cleaned[: 100 - len(suffix)] + suffix
    name = f"{file_id}_{cleaned}"
    if not valid_stored_name(file_id, name):
        return None
    return name


def valid_category(subject, school_class, speciality):
    """Return the course key if the category exists in the catalog."""
    from internal.database.model import Course, db

    category = (subject, school_class, speciality)
    if not all(segment_ok(part) for part in category):
        return None
    return category if db.session.get(Course, category) is not None else None
