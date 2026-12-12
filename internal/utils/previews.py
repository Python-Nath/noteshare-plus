"""Render bounded, passive previews of sheets stored in SQLite."""

import csv
import json
import re
from contextlib import closing
from io import BytesIO, StringIO
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit
from zipfile import BadZipFile, ZipFile

import pypdfium2 as pdfium
from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException
from markdown_it import MarkdownIt
from markupsafe import Markup
from PIL import Image, ImageOps
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name, get_lexer_for_filename
from pygments.lexers.special import TextLexer
from pygments.util import ClassNotFound
from xml.etree.ElementTree import ParseError


RASTER = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
OFFICE = {".docx", ".pptx", ".xlsx", ".odt", ".odp", ".ods"}
MAX_PREVIEW = 24 * 1024 * 1024
MAX_TEXT = 200_000
# PDFium forbids overlapping calls, even when the documents differ.
_PDF_LOCK = Lock()
_FORMATTER = HtmlFormatter(cssclass="syntax-code")
_INLINE_FORMATTER = HtmlFormatter(nowrap=True)
_SHEET_ENTRY = re.compile(r"(?:xl/worksheets/sheet|ppt/slides/slide)([1-9][0-9]*)\.xml")


def colored_code(text, language="", filename="", *, fenced=False):
    """Generate escaped code with Pygments classes or fall back to plain text."""
    try:
        lexer = get_lexer_by_name(language) if language else get_lexer_for_filename(filename)
    except ClassNotFound:
        lexer = TextLexer()
    if fenced:
        return '<pre class="syntax-code"><code>' + highlight(text, lexer, _INLINE_FORMATTER) + "</code></pre>"
    return Markup(highlight(text, lexer, _FORMATTER))


def safe_link(url):
    """Only permit explicit external links and same-document anchors."""
    try:
        return bool(url.startswith("#") or urlsplit(url).scheme.lower() in {"http", "https", "mailto"})
    except ValueError:
        return False


def markdown(text, *, breaks=False):
    """Render without raw HTML or remote image requests."""
    parser = MarkdownIt("js-default", {
        "breaks": breaks, "highlight": lambda code, lang, _: colored_code(code, language=lang, fenced=True),
    })
    parser.disable("table")
    parser.validateLink = safe_link

    def color_rule(state, silent):
        source = state.src[state.pos:]
        opening = re.match(r"\[\[(color|background|size|align)=(#[0-9a-fA-F]{6}|(?:12|14|16|18|20|24|28|32)px|center|right|justify)\]\]", source)
        if not opening:
            return False
        tag_pattern = re.compile(r"\[\[(color|background|size|align)=([^\]]+)\]\]|\[\[/(color|background|size|align)\]\]")
        stack = [opening.group(1)]
        cursor = opening.end()
        inner_end = end = None
        while tag := tag_pattern.search(source, cursor):
            if tag.group(1):
                kind, value = tag.group(1), tag.group(2).lower()
                valid = kind in {"color", "background"} and re.fullmatch(r"#[0-9a-f]{6}", value)
                valid = valid or kind == "size" and re.fullmatch(r"(?:12|14|16|18|20|24|28|32)px", value)
                valid = valid or kind == "align" and value in {"center", "right", "justify"}
                if valid:
                    if len(stack) >= 8:
                        return False
                    stack.append(kind)
            else:
                if tag.group(3) != stack[-1]:
                    return False
                stack.pop()
                if not stack:
                    inner_end, end = tag.start(), tag.end()
                    break
            cursor = tag.end()
        if end is None:
            return False
        if not silent:
            kind, value = opening.group(1), opening.group(2).lower()
            attribute = {"color": "color", "background": "background-color", "size": "font-size", "align": "text-align"}[kind]
            display = "display:block;" if kind == "align" else ""
            token = state.push("html_inline", "", 0)
            inner = source[opening.end():inner_end]
            token.content = '<span style="' + display + attribute + ":" + value + '">' + parser.renderInline(inner) + "</span>"
        state.pos += end
        return True

    def format_marker_rule(state, silent):
        marker = re.match(r"\[\[/(?:color|background|size|align)\]\]|\[\[(?:color|background|size|align)=[^\]\n]*\]\]", state.src[state.pos:])
        if not marker:
            return False
        state.pos += len(marker[0])
        return True

    parser.inline.ruler.before("emphasis", "note_color", color_rule)
    parser.inline.ruler.before("emphasis", "note_format_marker", format_marker_rule)

    def image(tokens, index, options, env):
        alt = parser.renderer.renderInlineAsText(tokens[index].children or [], options, env)
        return str(Markup.escape(alt))

    parser.renderer.rules["image"] = image
    return Markup(parser.render(text))


def note_blocks(body):
    """Prepare a validated stored note for the shared preview template."""
    blocks = json.loads(body)["blocks"]
    for block in blocks:
        if block["type"] in ("text", "callout"):
            block["html"] = markdown(block["text"], breaks=True)
        elif block["type"] == "code":
            block["html"] = colored_code(block["text"], block["language"])
    return blocks


def pdf_preview(body, page_number=None):
    """Count pages or render one PDF page to a bounded PNG."""
    with _PDF_LOCK, pdfium.PdfDocument(body) as document:
        if page_number is None:
            return len(document)
        if not 1 <= page_number <= len(document):
            raise ValueError
        with closing(document[page_number - 1]) as page:
            edge = max(page.get_size())
            if edge <= 0:
                raise ValueError
            with closing(page.render(scale=min(3, 1800 / edge))) as bitmap:
                output = BytesIO()
                bitmap.to_pil().save(output, "PNG")
                output.seek(0)
                return output


def image_preview(body):
    """Render a still raster preview, with EXIF rotation and a fixed pixel budget."""
    with Image.open(BytesIO(body), formats=["PNG", "JPEG", "GIF", "WEBP"]) as image:
        if image.width * image.height > 16_000_000:
            raise ValueError
        image.thumbnail((2048, 2048))
        result = ImageOps.exif_transpose(image).convert("RGBA")
        output = BytesIO()
        result.save(output, "WEBP", quality=88)
        output.seek(0)
        return output


def _xml(archive, name):
    info = archive.getinfo(name)
    if info.file_size > 2_000_000:
        raise ValueError
    return fromstring(archive.read(info), forbid_dtd=True)


def _paragraphs(root):
    paragraphs = []
    for element in root.iter():
        if element.tag.rsplit("}", 1)[-1] in ("p", "h"):
            text = "".join(element.itertext()).strip()
            if text:
                paragraphs.append(text[:4000])
        if len(paragraphs) == 200:
            break
    return paragraphs


def _spreadsheet_rows(root, shared):
    rows = []
    for row in root.findall(".//{*}row")[:80]:
        cells = []
        for cell in row.findall("{*}c")[:30]:
            value = cell.findtext("{*}v", "")
            if cell.get("t") == "s" and value.isdecimal() and len(value) < 8 and int(value) < len(shared):
                value = shared[int(value)]
            elif cell.get("t") == "inlineStr":
                value = "".join(cell.find("{*}is").itertext()) if cell.find("{*}is") is not None else ""
            cells.append(value[:300])
        rows.append(cells)
    return rows


def office_preview(archive, extension, names):
    """Extract basic office content without opening macros or external relationships."""
    if extension == ".docx":
        return [{"paragraphs": _paragraphs(_xml(archive, "word/document.xml"))}]
    if extension in {".odt", ".odp", ".ods"}:
        root = _xml(archive, "content.xml")
        if extension != ".ods":
            return [{"paragraphs": _paragraphs(root)}]
        tables = root.findall(".//{*}table")[:8]
        return [{"rows": [["".join(cell.itertext()).strip()[:300] for cell in list(row)[:30]]
                           for row in table.findall(".//{*}table-row")[:80]]} for table in tables]

    matches = [(int(match[1]), name) for name in names if (match := _SHEET_ENTRY.fullmatch(name))
               and len(match[1]) <= 6 and name.startswith("ppt/" if extension == ".pptx" else "xl/")]
    shared = []
    if extension == ".xlsx" and "xl/sharedStrings.xml" in names:
        shared = ["".join(item.itertext())[:300] for item in _xml(archive, "xl/sharedStrings.xml")]
    return [dict(number=number, **({"paragraphs": _paragraphs(_xml(archive, name))} if extension == ".pptx"
            else {"rows": _spreadsheet_rows(_xml(archive, name), shared)})) for number, name in sorted(matches)[:8]]


def preview_content(sheet, extension):
    """Return template data with a download fallback for unsupported documents."""
    if sheet.size > MAX_PREVIEW:
        return {"kind": "too-large"}
    body = sheet.body
    try:
        if extension == ".note" and sheet.metadata_json.get("note_revision"):
            return {"kind": "note", "blocks": note_blocks(body)}
        if extension == ".pdf":
            pages = pdf_preview(body)
            return {"kind": "pdf", "pages": pages} if pages else {"kind": "unsupported"}
        if extension in RASTER:
            return {"kind": "image"}
        if extension in OFFICE or extension == ".zip":
            with ZipFile(BytesIO(body)) as archive:
                names = archive.namelist()
                if extension == ".zip":
                    return {"kind": "archive", "names": names[:200], "truncated": len(names) > 200}
                sections = office_preview(archive, extension, names)
                return {"kind": "office", "sections": sections} if sections else {"kind": "unsupported"}
        if extension in {".doc", ".ppt", ".xls", ".note"}:
            return {"kind": "unsupported"}
        text = body[:MAX_TEXT + 4].decode("utf-8-sig", errors="replace")
        if "\x00" in text:
            return {"kind": "unsupported"}
        text, truncated = text[:MAX_TEXT], len(body) > MAX_TEXT
        if extension == ".md":
            return {"kind": "text", "html": markdown(text), "truncated": truncated}
        if extension == ".csv":
            reader = csv.reader(StringIO(text))
            rows = [row[:30] for _, row in zip(range(100), reader)]
            return {"kind": "csv", "rows": rows, "truncated": truncated or next(reader, None) is not None}
        return {"kind": "text", "html": colored_code(text, filename=sheet.metadata_json["original_filename"]),
                "truncated": truncated}
    except (ValueError, KeyError, TypeError, OSError, BadZipFile, ParseError, DefusedXmlException,
            pdfium.PdfiumError, csv.Error, RuntimeError, NotImplementedError):
        return {"kind": "unsupported"}


def sheet_extension(sheet):
    """Determine the display format without consulting the browser-supplied MIME type."""
    return Path(sheet.metadata_json.get("original_filename", "")).suffix.lower()
