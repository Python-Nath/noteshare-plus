"""Validate the portable NotesShare+ document format and sanitize embedded images."""

import base64
import binascii
import json
import re
from io import BytesIO

from PIL import Image


MAX_NOTE_BYTES = 12 * 1024 * 1024
MAX_BLOCKS = 80
MAX_IMAGE_BYTES = 2 * 1024 * 1024
TEXT_LENGTHS = {"heading": 200, "text": 20_000, "callout": 10_000, "code": 20_000, "image": 300}
IMAGE_DATA = re.compile(r"data:image/(?:png|jpeg|webp);base64,([A-Za-z0-9+/=]+)")
LANGUAGE = re.compile(r"[a-zA-Z0-9_+#.-]{0,40}")


def clean_image(value):
    """Decode a bounded raster image and re-encode pixels without metadata."""
    if not isinstance(value, str) or len(value) > (MAX_IMAGE_BYTES * 4 // 3) + 32:
        raise ValueError("Image invalide ou trop volumineuse.")
    match = IMAGE_DATA.fullmatch(value)
    if not match:
        raise ValueError("Image invalide ou trop volumineuse.")
    try:
        raw = base64.b64decode(match[1], validate=True)
        if len(raw) > MAX_IMAGE_BYTES:
            raise ValueError
        with Image.open(BytesIO(raw), formats=["PNG", "JPEG", "WEBP"]) as image:
            if max(image.size) > 1600 or getattr(image, "n_frames", 1) != 1:
                raise ValueError
            pixels = image.convert("RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB")
            output = BytesIO()
            pixels.save(output, "WEBP", lossless=True, method=0)
        if output.tell() > MAX_IMAGE_BYTES:
            raise ValueError
    except (binascii.Error, ValueError, OSError, Image.DecompressionBombError) as error:
        raise ValueError("Image invalide ou trop volumineuse.") from error
    return "data:image/webp;base64," + base64.b64encode(output.getvalue()).decode("ascii")


def validate_note(document):
    """Return canonical version-one JSON, accepting only known fields and block types."""
    if not isinstance(document, dict) or type(document.get("version")) is not int or document["version"] != 1:
        raise ValueError("Format de fiche .note invalide.")
    blocks = document.get("blocks")
    if not isinstance(blocks, list) or not 1 <= len(blocks) <= MAX_BLOCKS:
        raise ValueError("Ajoute entre 1 et 80 blocs.")
    cleaned = []
    images = 0
    total_text = 0
    for block in blocks:
        if not isinstance(block, dict):
            raise ValueError("Format de fiche .note invalide.")
        kind, text, width = block.get("type"), block.get("text", ""), block.get("width", "full")
        if (not isinstance(kind, str) or kind not in TEXT_LENGTHS or not isinstance(text, str)
                or len(text) > TEXT_LENGTHS[kind] or "\x00" in text or width not in ("full", "half")):
            raise ValueError("Format de fiche .note invalide.")
        total_text += len(text)
        result = {"type": kind, "text": text, "width": width}
        if kind == "code":
            language = block.get("language", "")
            if not isinstance(language, str) or not LANGUAGE.fullmatch(language):
                raise ValueError("Langage de programmation invalide.")
            result["language"] = language.lower()
        if kind == "image":
            images += 1
            if images > 12:
                raise ValueError("Ajoute au maximum 12 images.")
            result["image"] = clean_image(block.get("image"))
        cleaned.append(result)
    if total_text > 120_000:
        raise ValueError("Le texte de la fiche est trop long.")
    if not any(block["text"].strip() or block["type"] == "image" for block in cleaned):
        raise ValueError("La fiche est vide.")
    try:
        body = json.dumps({"version": 1, "blocks": cleaned}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError("Format de fiche .note invalide.") from error
    if len(body) > MAX_NOTE_BYTES:
        raise ValueError("La fiche dépasse 12 Mo.")
    return body
