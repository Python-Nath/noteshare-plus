"""Read and render portable version-one .note documents."""

import json
from importlib.resources import files

from .format import MAX_NOTE_BYTES, validate_note
from .render import highlight_input, render_document, syntax_css


def read_note(data: bytes) -> bytes:
    """Parse UTF-8 bytes and return a canonical, validated document."""
    if len(data) > MAX_NOTE_BYTES:
        raise ValueError("The note exceeds 12 MiB.")
    try:
        return validate_note(json.loads(data.decode("utf-8")))
    except (UnicodeError, RecursionError) as error:
        raise ValueError("Invalid .note document.") from error


def asset(name: str) -> bytes:
    """Read an allowlisted browser asset from the installed package."""
    if name not in {"editor.js", "editor.css", "syntax.css", "embed.html"}:
        raise FileNotFoundError(name)
    if name == "syntax.css":
        return syntax_css().encode("utf-8")
    return files(__package__).joinpath("assets", name).read_bytes()
