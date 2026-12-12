"""Passive HTML rendering shared by the desktop and web editors."""

import json
import re
from urllib.parse import urlsplit

from markdown_it import MarkdownIt
from markupsafe import Markup
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_all_lexers, get_lexer_by_name, get_lexer_for_filename
from pygments.lexers.special import TextLexer
from pygments.util import ClassNotFound

from .format import LANGUAGE, TEXT_LENGTHS

_FORMATTER = HtmlFormatter(cssclass="syntax-code")
_INLINE_FORMATTER = HtmlFormatter(nowrap=True)
CODE_LANGUAGES = sorted(
    {(name, aliases[0]) for name, aliases, _, _ in get_all_lexers(plugins=False) if aliases},
    key=lambda item: item[0].casefold(),
)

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



def highlight_input(text, language):
    """Return escaped syntax spans for a bounded code editor input."""
    if not isinstance(text, str) or len(text) > TEXT_LENGTHS["code"]:
        raise ValueError("Invalid code input.")
    if not isinstance(language, str) or not LANGUAGE.fullmatch(language):
        raise ValueError("Invalid programming language.")
    try:
        lexer = get_lexer_by_name(language, stripnl=False, ensurenl=False) if language else None
    except ClassNotFound:
        lexer = None
    if lexer is None:
        return str(Markup.escape(text))
    return highlight(text, lexer, _INLINE_FORMATTER)


def render_document(body):
    """Render a canonical note into a passive HTML article fragment."""
    markup = ['<div class="note-grid note-reading-grid">']
    for block in note_blocks(body):
        kind = block["type"]
        width = " note-half" if block["width"] == "half" else ""
        text = Markup.escape(block["text"])
        markup.append(f'<section class="note-reading-block note-{kind}{width}">')
        if kind == "heading":
            markup.append(f"<h2>{text}</h2>")
        elif kind == "image":
            image = Markup.escape(block["image"])
            caption = f"<figcaption>{text}</figcaption>" if text else ""
            markup.append(f'<figure><img src="{image}" alt="{text}">{caption}</figure>')
        elif kind == "code":
            language = Markup.escape(block["language"] or "Code")
            markup.append(f'<div class="note-code-frame"><div class="note-code-label">{language}</div>{block["html"]}</div>')
        else:
            markup.append(str(block["html"]))
        markup.append("</section>")
    markup.append("</div>")
    return "".join(markup)


def syntax_css():
    return _FORMATTER.get_style_defs([".syntax-code", ".note-code-overlay"])
