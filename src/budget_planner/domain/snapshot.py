"""Server-side pass over a feedback page snapshot (T-FB13, ADR-0182, requirements section 17).

The browser strips and masks its copy, the server never trusts it: ``decode`` bounds gzip
decompression, ``sanitize`` rebuilds the page from an allow-list (default deny) and ``mask`` does
the same and applies the masking rule (letters -> ``x``, numerics -> ``0``).

The output is re-emitted from tokens, never passed through: only allow-listed tags, only
allow-listed attributes with validated values, every text and attribute value escaped. So the
result is safe however the input was parsed (it goes to a public branch, maintainers open it).
The tokenizer is a linear hand-written scanner (no backtracking regex over the markup): an
unterminated tag turns the rest of the input into escaped text. Pure, stdlib only, no
``HTMLParser`` subclass (no classes beyond DTOs, ADR-0021).
"""

from __future__ import annotations

import re
import unicodedata
import zlib
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from html import escape, unescape
from types import MappingProxyType
from typing import Literal

from budget_planner.domain.limits import FEEDBACK_SNAPSHOT_MAX_RAW

DecodeStatus = Literal["ok", "too_large", "invalid"]

SVG_ONLY_TAGS = frozenset(
    {
        "svg",
        "g",
        "path",
        "rect",
        "circle",
        "line",
        "polyline",
        "polygon",
        "text",
        "tspan",
        "desc",
        "defs",
        "use",
    }
)
# kbd, output, figure, figcaption and datalist are used by the app's templates (layout fidelity).
HTML_TAGS = frozenset(
    {
        *("html", "head", "body", "header", "nav", "main", "section", "article", "aside", "footer"),
        *("div", "span", "p", "a", "ul", "ol", "li", "dl", "dt", "dd"),
        *("table", "thead", "tbody", "tfoot", "tr", "th", "td", "caption"),
        *("h1", "h2", "h3", "h4", "h5", "h6", "title", "meta", "link"),
        *("button", "label", "input", "select", "option", "textarea", "form", "fieldset", "legend"),
        *("dialog", "details", "summary", "img", "small", "strong", "em", "b", "i", "code", "pre"),
        *("br", "hr", "kbd", "output", "figure", "figcaption", "datalist"),
    }
)
ALLOWED_TAGS = HTML_TAGS | SVG_ONLY_TAGS
VOID_TAGS = frozenset(
    {"area", "base", "br", "col", "embed", "frame", "hr", "img", "input", "link", "meta", "param"}
    | {"source", "track", "wbr"}
)
# Raw-text elements: their content is consumed unparsed up to the matching end tag, then dropped.
RAWTEXT_TAGS = frozenset({"script", "style", "xmp", "iframe", "noembed", "noframes", "noscript"})
DROPPED_TAGS = RAWTEXT_TAGS | frozenset(
    {"object", "embed", "template", "math", "foreignobject", "animate", "animatemotion"}
    | {"animatetransform", "set", "base", "frame", "frameset", "plaintext", "applet", "portal"}
    | {"fencedframe", "handler", "listener"}
)
# Default deny: only nav and controls (fixed copy) stay readable. Headings, ``p``, ``header``,
# ``th`` and ``.rd-caption`` are masked unless they carry ``data-snapshot-keep`` themselves.
KEEP_TAGS = frozenset({"nav", "button", "label"})
NO_INHERIT_TAGS = frozenset({"h1", "h2", "h3", "h4", "h5", "h6", "p"})
NO_INHERIT_SUFFIXES = ("__title", "__note")
KEEP_CLASSES = frozenset({"rd-tab", "rd-unit", "rd-bake__label"})
KEEP_ATTR = "data-snapshot-keep"
MASK_ATTR = "data-snapshot-mask"  # opts a keep-list element out (it renders user data)
DIALOG_ID = "feedback"
# ``popover`` is kept as a bare flag: the UA then keeps row menus closed.
BOOLEAN_ATTRS = frozenset({"hidden", "disabled", "checked", "selected", "open", "popover"})
# Data-carrying attributes: kept by sanitize, masked by mask. Every other attribute not in
# VERBATIM_ATTRS is dropped (on*, hx-*, style, nonce, srcdoc, action, formaction, content, ...).
MASKED_ATTRS = frozenset(
    {"value", "placeholder", "title", "aria-label", "alt", "id", "for", "name"}
)
# Identifiers are masked in full even on the keep list, so ``label[for]`` still matches its ``id``.
ID_ATTRS = frozenset({"id", "for", "name"})
SECRET_INPUT_TYPES = frozenset({"hidden", "password"})

_TOKEN_VALUE = re.compile(r"[A-Za-z][A-Za-z0-9 \-]{0,63}")
_NUMBER = re.compile(r"[0-9.+\-eE% ]{1,32}")
_COORDS = re.compile(r"[0-9.,+\-eE\t\n\r ]*")
_PATH_DATA = re.compile(r"[0-9.,+\-eEMmLlHhVvCcSsQqTtAaZz\t\n\r ]*")
_TRANSFORM = re.compile(
    r"(?:(?:matrix|translate|scale|rotate|skewX|skewY)\([0-9.,+\-eE\t\n\r ]*\)[,\t\n\r ]*)*"
)
_PAINT = re.compile(r"none|currentColor|transparent|#[0-9A-Fa-f]{3,8}|var\(--[a-z0-9\-]{1,40}\)")
_CLASS = re.compile(r"[A-Za-z0-9_\-\t\n\r ]*")
_TRUE_FALSE = re.compile(r"true|false")
_PRESSED = re.compile(r"true|false|mixed")
# The category chip colour names the app ships (``category-colors.css``); anything else is dropped.
CHIP_COLORS = frozenset(
    {*("aqua", "blue", "chartreuse", "coral", "cyan", "emerald", "gold", "green", "grey")}
    | {*("indigo", "jade", "leaf", "lime", "magenta", "mint", "orange", "orchid", "peach")}
    | {*("periwinkle", "pink", "purple", "red", "rose", "seafoam", "silver", "sky")}
    | {"tangerine", "teal", "violet", "yellow"}
)
_CHIP_COLOR = re.compile("|".join(sorted(CHIP_COLORS)))
VERBATIM_ATTRS: MappingProxyType[str, re.Pattern[str]] = MappingProxyType(
    {
        "class": _CLASS,
        **dict.fromkeys(("role", "type", "rel", "lang", "dir"), _TOKEN_VALUE),
        **dict.fromkeys(("stroke-linecap", "stroke-linejoin", "fill-rule"), _TOKEN_VALUE),
        **dict.fromkeys(("colspan", "rowspan", "width", "height", "tabindex"), _NUMBER),
        **dict.fromkeys(("x", "y", "cx", "cy", "r", "rx", "ry", "stroke-width"), _NUMBER),
        **dict.fromkeys(("x1", "y1", "x2", "y2"), _NUMBER),
        **dict.fromkeys(("viewbox", "points"), _COORDS),
        "d": _PATH_DATA,
        "transform": _TRANSFORM,
        **dict.fromkeys(("fill", "stroke"), _PAINT),
        **dict.fromkeys(("aria-hidden", "aria-expanded", "aria-selected"), _TRUE_FALSE),
        "aria-current": re.compile(r"page|step|location|date|time|true|false"),
        **dict.fromkeys(("aria-pressed", "aria-checked"), _PRESSED),
        "data-theme": re.compile(r"[a-z\-]{1,20}"),
        "data-color": _CHIP_COLOR,
    }
)
_DATA_ATTR = re.compile(r"data-[a-z0-9_.\-]{1,64}")
_SAME_ORIGIN_PATH = re.compile(r"/(?!/)[A-Za-z0-9/._~%\-]*")
_FRAGMENT = re.compile(r"[A-Za-z0-9_\-]{1,64}")
_URL_SPLIT = re.compile(r"[?#]")
_CHARSET = re.compile(r"[A-Za-z0-9\-]{1,20}")
_DOCTYPE = re.compile(r"doctype[\t\n\f\r ]+html[\t\n\f\r ]*", re.IGNORECASE)
# Implied end tags: opening the key closes an open sibling on top of the stack.
_IMPLIED_CLOSE: MappingProxyType[str, frozenset[str]] = MappingProxyType(
    {
        "li": frozenset({"li"}),
        "td": frozenset({"td", "th"}),
        "th": frozenset({"td", "th"}),
        "tr": frozenset({"tr", "td", "th"}),
        "option": frozenset({"option"}),
        "dt": frozenset({"dt", "dd"}),
        "dd": frozenset({"dt", "dd"}),
        "p": frozenset({"p"}),
    }
)

# Scanner pieces: single character classes, no nested quantifiers, so every match is linear.
_SEPARATOR = re.compile(r"[\t\n\f\r /]*")
_SPACE = re.compile(r"[\t\n\f\r ]*")
_TAG_NAME = re.compile(r"[^\t\n\f\r />]*")
_ATTR_NAME = re.compile(r"=?[^\t\n\f\r />=]*")
_UNQUOTED = re.compile(r"[^\t\n\f\r >]*")
_COMMENT_END = re.compile(r"--!?>")
_MARKUP_START = re.compile(r"<[!?/A-Za-z]")  # any other "<" is text
_RAW_END: MappingProxyType[str, re.Pattern[str]] = MappingProxyType(
    {name: re.compile(rf"</{name}(?=[\t\n\f\r />])", re.IGNORECASE) for name in RAWTEXT_TAGS}
)

Attrs = tuple[tuple[str, str | None], ...]


@dataclass(frozen=True)
class SnapshotDecode:
    """Outcome of ``decode``: ``text`` is set only when ``status`` is ``ok``."""

    status: DecodeStatus
    text: str = ""


@dataclass(frozen=True)
class Token:
    """One lexical piece of the markup: kind is open, close, text, doctype or raw (dropped)."""

    kind: str
    name: str = ""
    text: str = ""
    attrs: Attrs = ()
    self_closing: bool = False


@dataclass(frozen=True)
class ScannedTag:
    """A complete tag: lower-case name, first occurrence of each attribute, index after ``>``."""

    name: str
    attrs: Attrs
    self_closing: bool
    end: int


@dataclass(frozen=True)
class Frame:
    """An open allow-listed element; ``keep`` means its text keeps letters (keep list)."""

    name: str
    keep: bool


@dataclass(frozen=True)
class Skip:
    """Inside a dropped element: its name and the nesting depth left (0 = not skipping)."""

    name: str = ""
    depth: int = 0


@dataclass(frozen=True)
class Step:
    """What one token does to the output: close ``pops`` elements, emit, maybe open one."""

    pops: int = 0
    emit: str = ""
    push: Frame | None = None
    skip: Skip = Skip()


def decode(gz_bytes: bytes, max_raw: int = FEEDBACK_SNAPSHOT_MAX_RAW) -> SnapshotDecode:
    """Gunzip and UTF-8 decode, reading at most ``max_raw + 1`` bytes (no zip bomb)."""
    inflater = zlib.decompressobj(wbits=31)
    try:
        raw = inflater.decompress(gz_bytes, max_raw + 1)
    except zlib.error:
        return SnapshotDecode("invalid")
    if len(raw) > max_raw:
        return SnapshotDecode("too_large")
    if not inflater.eof:
        return SnapshotDecode("invalid")
    try:
        return SnapshotDecode("ok", raw.decode())
    except UnicodeDecodeError:
        return SnapshotDecode("invalid")


# --- tokenizer -------------------------------------------------------------------------------


def _match_end(pattern: re.Pattern[str], html: str, i: int) -> int:
    """End of ``pattern`` matched at ``i`` (the scanner patterns all accept the empty string)."""
    match = pattern.match(html, i)
    return match.end() if match else i


def _scan_value(html: str, i: int) -> tuple[str, int] | None:
    """Attribute value starting at ``i`` (after ``=`` and spaces); None when it runs to EOF."""
    if i >= len(html):
        return None
    quote = html[i]
    if quote in "\"'":
        close = html.find(quote, i + 1)
        return None if close == -1 else (html[i + 1 : close], close + 1)
    end = _match_end(_UNQUOTED, html, i)
    return html[i:end], end


def _scan_attr(html: str, i: int) -> tuple[str, str | None, int] | None:
    """One ``name[=value]`` starting at ``i``; None when the tag runs to EOF."""
    end = _match_end(_ATTR_NAME, html, i)
    name = html[i:end].lower()
    j = _match_end(_SPACE, html, end)
    if j >= len(html) or html[j] != "=":
        return name, None, end
    value = _scan_value(html, _match_end(_SPACE, html, j + 1))
    return None if value is None else (name, unescape(value[0]), value[1])


def _scan_tag(html: str, i: int) -> ScannedTag | None:
    """Tag name and attributes from ``i`` (just after ``<`` or ``</``); None if never closed."""
    start, i = i, _match_end(_TAG_NAME, html, i)
    name = html[start:i].lower()
    attrs: list[tuple[str, str | None]] = []
    seen: set[str] = set()
    while True:
        start, i = i, _match_end(_SEPARATOR, html, i)
        if i >= len(html):
            return None
        if html[i] == ">":
            return ScannedTag(name, tuple(attrs), i > start and html[i - 1] == "/", i + 1)
        attr = _scan_attr(html, i)
        if attr is None:
            return None
        if attr[0] not in seen:
            seen.add(attr[0])
            attrs.append((attr[0], attr[1]))
        i = attr[2]


def _rest(html: str, i: int) -> tuple[Token | None, int]:
    """An unterminated tag: the rest of the input is text (escaped on output)."""
    return Token("text", text=html[i:]), len(html)


def _html_comment_end(html: str, lt: int) -> int:
    for empty in ("<!-->", "<!--->"):
        if html.startswith(empty, lt):
            return lt + len(empty)
    match = _COMMENT_END.search(html, lt + 4)
    return match.end() if match else len(html)


def _declaration(html: str, lt: int) -> tuple[Token | None, int]:
    """``<!...>``, ``<?...>`` and CDATA are dropped; only ``<!doctype html>`` is kept."""
    if html.startswith("<![CDATA[", lt):
        close = html.find("]]>", lt + 9)
        return None, len(html) if close == -1 else close + 3
    close = html.find(">", lt + 2)
    if close == -1:
        return None, len(html)
    is_doctype = html[lt + 1] == "!" and _DOCTYPE.fullmatch(html, lt + 2, close) is not None
    return (Token("doctype") if is_doctype else None), close + 1


def _end_tag(html: str, lt: int) -> tuple[Token | None, int]:
    first = html[lt + 2 : lt + 3]
    if first.isascii() and first.isalpha():
        tag = _scan_tag(html, lt + 2)
        return _rest(html, lt) if tag is None else (Token("close", tag.name), tag.end)
    if first in {"", ">"}:
        return (None, lt + 3) if first else _rest(html, lt)
    close = html.find(">", lt + 2)
    return None, len(html) if close == -1 else close + 1


def _raw_end(html: str, name: str, start: int) -> int:
    """Index after the end tag of the raw-text element ``name`` (EOF when it is never closed)."""
    pattern = _RAW_END.get(name)
    match = pattern.search(html, start) if pattern else None
    tag = _scan_tag(html, match.start() + 2) if match else None
    return tag.end if tag else len(html)


def _start_tag(html: str, lt: int) -> tuple[Token | None, int]:
    tag = _scan_tag(html, lt + 1)
    if tag is None:
        return _rest(html, lt)
    if tag.name == "plaintext":
        return Token("raw", tag.name), len(html)
    if tag.name in RAWTEXT_TAGS:
        return Token("raw", tag.name), _raw_end(html, tag.name, tag.end)
    return Token("open", tag.name, attrs=tag.attrs, self_closing=tag.self_closing), tag.end


def _markup(html: str, lt: int) -> tuple[Token | None, int]:
    """The token starting at the ``<`` at ``lt`` (a markup start) and the index after it."""
    after = html[lt + 1]
    if html.startswith("<!--", lt):
        return None, _html_comment_end(html, lt)
    if after in {"!", "?"}:
        return _declaration(html, lt)
    if after == "/":
        return _end_tag(html, lt)
    return _start_tag(html, lt)


def _tokens(html: str) -> Iterator[Token]:
    """Linear scan: text up to the next markup start, then one tag, comment or declaration."""
    i = 0
    while i < len(html):
        start = _MARKUP_START.search(html, i)
        end = start.start() if start else len(html)
        if end > i:
            yield Token("text", text=html[i:end])
        if start is None:
            return
        token, i = _markup(html, end)
        if token is not None:
            yield token


# --- attributes ------------------------------------------------------------------------------


def _is_letterlike(ch: str) -> bool:
    """A letter, or a symbol drawn as one (circled and squared letters are not ``isalpha``)."""
    return ch.isalpha() or (
        unicodedata.category(ch) == "So" and "LETTER" in unicodedata.name(ch, "")
    )


def _mask_char(ch: str, keep: bool) -> str:
    if ch.isnumeric():
        return "0"
    return "x" if _is_letterlike(ch) and not keep else ch


def _mask_text(text: str, *, keep: bool) -> str:
    """Letters -> x, numerics -> 0 (only numerics when ``keep``); everything else kept."""
    return "".join([_mask_char(ch, keep) for ch in text])


def _first(attrs: Attrs, key: str) -> str | None:
    return next((v if v is not None else "" for k, v in attrs if k == key), None)


def _relative_path(url: str) -> str | None:
    """The path of a relative same-origin URL (query and fragment dropped); None otherwise."""
    path = _URL_SPLIT.split(url, maxsplit=1)[0]
    return path if _SAME_ORIGIN_PATH.fullmatch(path) else None


def _mask_path(path: str, *, masking: bool) -> str:
    """Digits in a path are ids (``/accounts/5014``); only ``/static/`` asset paths stay intact."""
    if not masking or (path.startswith("/static/") and ".." not in path.split("/")):
        return path
    return "".join(["0" if ch.isnumeric() else ch for ch in path])


def _use_href(url: str) -> str | None:
    """An SVG ``<use>`` reference: ``#id`` or a ``/static/`` sprite with its ``#id``."""
    path, _, fragment = url.partition("#")
    if not _FRAGMENT.fullmatch(fragment):
        return None
    if path and not (path.startswith("/static/") and _SAME_ORIGIN_PATH.fullmatch(path)):
        return None
    return f"{path}#{fragment}"


def _url_value(tag: str, key: str, value: str, *, masking: bool) -> str | None:
    if tag == "use" and key == "href":
        return _use_href(value)
    path = _relative_path(value)
    if path is None:
        return None
    if tag == "img" and key == "src":
        return path if path.startswith("/static/") else None
    return _mask_path(path, masking=masking) if tag == "a" and key == "href" else None


def _attr_value(tag: str, key: str, value: str, *, masking: bool, keep: bool) -> str | None:
    """The value to emit for one attribute, or None to drop it (default deny)."""
    if key in {"href", "src"}:
        return _url_value(tag, key, value, masking=masking)
    rule = VERBATIM_ATTRS.get(key)
    if rule is not None:
        return value if rule.fullmatch(value) else None
    if key in MASKED_ATTRS or _DATA_ATTR.fullmatch(key):
        return _mask_text(value, keep=keep and key not in ID_ATTRS) if masking else value
    return None


def _attr_html(tag: str, key: str, value: str | None, *, masking: bool, keep: bool) -> str:
    if key in BOOLEAN_ATTRS:
        return key
    out = _attr_value(tag, key, value or "", masking=masking, keep=keep)
    return "" if out is None else f'{key}="{escape(out, quote=True)}"'


def _head_tag(tag: str, attrs: Attrs, *, masking: bool) -> str:
    """``<meta charset>`` and ``<link rel=stylesheet>`` with a same-origin href, else nothing."""
    if tag == "meta":
        charset = _first(attrs, "charset")
        ok = charset is not None and _CHARSET.fullmatch(charset)
        return f'<meta charset="{charset}">' if ok else ""
    raw_href = _relative_path(_first(attrs, "href") or "")
    href = None if raw_href is None else _mask_path(raw_href, masking=masking)
    stylesheet = (_first(attrs, "rel") or "").strip().lower() == "stylesheet"
    return f'<link rel="stylesheet" href="{escape(href)}">' if stylesheet and href else ""


def _open_tag(tag: str, attrs: Attrs, *, masking: bool, keep: bool) -> str:
    if tag in {"meta", "link"}:
        return _head_tag(tag, attrs, masking=masking)
    kind = (_first(attrs, "type") or "").strip().lower()
    secret = tag == "input" and kind in SECRET_INPUT_TYPES
    parts = [
        _attr_html(tag, key, value, masking=masking, keep=keep)
        for key, value in attrs
        if not (secret and key == "value")
    ]
    return "<" + " ".join([tag, *(part for part in parts if part)]) + ">"


# --- re-emitter ------------------------------------------------------------------------------


def _is_keep(tag: str, attrs: Attrs) -> bool:
    classes = (_first(attrs, "class") or "").split()
    if _first(attrs, MASK_ATTR) is not None:
        return False
    return (
        tag in KEEP_TAGS
        or bool(KEEP_CLASSES.intersection(classes))
        or _first(attrs, KEEP_ATTR) is not None
    )


def _own_keep_only(token: Token) -> bool:
    """Headings, paragraphs and ``__title`` / ``__note`` elements never inherit keep."""
    classes = (_first(token.attrs, "class") or "").split()
    return token.name in NO_INHERIT_TAGS or any(c.endswith(NO_INHERIT_SUFFIXES) for c in classes)


def _keeps(token: Token, parent: Frame | None) -> bool:
    """Whether text under this element keeps its letters: own mark, or inherited from the parent."""
    if _first(token.attrs, MASK_ATTR) is not None:
        return False
    inherited = parent is not None and parent.keep and not _own_keep_only(token)
    return inherited or _is_keep(token.name, token.attrs)


def _drops(token: Token) -> bool:
    return token.name in DROPPED_TAGS or (_first(token.attrs, "id") or "").strip().lower() == (
        DIALOG_ID
    )


def _skip_after(skip: Skip, token: Token) -> Skip:
    """Nesting left inside a dropped element after ``token`` (depth 0 once it is closed)."""
    if token.name != skip.name or token.kind not in {"open", "close"}:
        return skip
    if token.kind == "close":
        return Skip(skip.name, skip.depth - 1)
    return skip if token.self_closing else Skip(skip.name, skip.depth + 1)


def _implied_pops(stack: list[Frame], tag: str) -> int:
    closes = _IMPLIED_CLOSE.get(tag, frozenset())
    pops = 0
    while pops < len(stack) and stack[-1 - pops].name in closes:
        pops += 1
    return pops


def _close_pops(stack: list[Frame], open_names: Counter[str], tag: str) -> int:
    """How many open elements an end tag closes (0 when ``tag`` is not open)."""
    if open_names[tag] == 0:
        return 0
    return next(n for n, frame in enumerate(reversed(stack), 1) if frame.name == tag)


def _open_step(token: Token, stack: list[Frame], *, masking: bool) -> Step:
    if _drops(token):
        void = token.self_closing or token.name in VOID_TAGS
        return Step(skip=Skip(token.name, 0 if void else 1))
    if token.name not in ALLOWED_TAGS:
        return Step()  # unwrapped: the children are still emitted
    pops = _implied_pops(stack, token.name)
    keep = _keeps(token, stack[-1 - pops] if len(stack) > pops else None)
    emit = _open_tag(token.name, token.attrs, masking=masking, keep=keep)
    if token.name in VOID_TAGS:
        return Step(pops, emit)
    if token.self_closing and token.name in SVG_ONLY_TAGS:
        return Step(pops, f"{emit}</{token.name}>")
    return Step(pops, emit, Frame(token.name, keep))


def _escaped_text(text: str, *, masking: bool, keep: bool) -> str:
    plain = unescape(text)
    return escape(_mask_text(plain, keep=keep) if masking else plain, quote=False)


def _step(token: Token, stack: list[Frame], open_names: Counter[str], *, masking: bool) -> Step:
    if token.kind == "text":
        keep = bool(stack) and stack[-1].keep
        return Step(emit=_escaped_text(token.text, masking=masking, keep=keep))
    if token.kind == "doctype":
        return Step(emit="<!doctype html>")
    if token.kind == "close":
        return Step(pops=_close_pops(stack, open_names, token.name))
    if token.kind == "open":
        return _open_step(token, stack, masking=masking)
    return Step()


def _re_emit(html: str, *, masking: bool) -> str:
    out: list[str] = []
    stack: list[Frame] = []
    open_names: Counter[str] = Counter()
    skip = Skip()
    for token in _tokens(html):
        if skip.depth:
            skip = _skip_after(skip, token)
            continue
        step = _step(token, stack, open_names, masking=masking)
        for _ in range(step.pops):
            frame = stack.pop()
            open_names[frame.name] -= 1
            out.append(f"</{frame.name}>")
        out.append(step.emit)
        if step.push is not None:
            stack.append(step.push)
            open_names[step.push.name] += 1
        skip = step.skip
    return "".join(out)


def sanitize(html: str) -> str:
    """Rebuild ``html`` from the allow-list: scripts, styles, frames, handlers, secrets, the
    feedback dialog and every non-listed tag or attribute are gone; text is escaped."""
    return _re_emit(html, masking=False)


def mask(html: str) -> str:
    """``sanitize`` plus default-deny masking: letters -> x, numerics -> 0 in text and data
    attributes; inside the keep list only numerics."""
    return _re_emit(html, masking=True)
