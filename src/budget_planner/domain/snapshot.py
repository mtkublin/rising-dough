"""Server-side pass over a feedback page snapshot (T-FB13, ADR-0182, requirements section 17).

The browser strips and masks its copy, the server never trusts it: ``decode`` bounds gzip
decompression, ``sanitize`` removes scripts and secrets, ``mask`` applies the default-deny masking
rule (letters -> ``x``, digits -> ``0``). Pure: stdlib only, a regex tokenizer instead of an
``HTMLParser`` subclass (no classes beyond DTOs, ADR-0021).
"""

from __future__ import annotations

import re
import zlib
from collections.abc import Iterator
from dataclasses import dataclass
from html import escape, unescape
from typing import Literal

from budget_planner.domain.limits import FEEDBACK_SNAPSHOT_MAX_RAW

DecodeStatus = Literal["ok", "too_large", "invalid"]

VOID_TAGS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "source",
        "track",
        "wbr",
    }
)
DROPPED_TAGS = frozenset({"script", "noscript", "iframe", "object", "embed"})
MASKED_ATTRS = frozenset({"value", "placeholder", "title", "aria-label", "alt"})
KEEP_TAGS = frozenset({"header", "nav", "button", "label", "th", "h1", "h2", "h3"})
KEEP_CLASSES = frozenset({"rd-caption", "rd-tab", "rd-unit", "rd-bake__label"})
KEEP_ATTR = "data-snapshot-keep"
DIALOG_ID = "feedback"

_TOKEN = re.compile(
    r"(?P<comment><!--.*?(?:-->|\Z))"
    r"|(?P<raw><(?P<rawname>script|style)\b[^>]*>.*?(?:</(?P=rawname)\s*>|\Z))"
    r"|(?P<decl><![^>]*>|<\?[^>]*>)"
    r"|<(?P<close>/?)(?P<name>[a-zA-Z][^\s/>]*)(?P<attrs>(?:\"[^\"]*\"|'[^']*'|[^'\">])*)>"
    r"|(?P<text>[^<]+|<)",
    re.DOTALL | re.IGNORECASE,
)
_QUOTED = re.compile(r"[\"'](.*)[\"']", re.DOTALL)
_ATTR = re.compile(r"([^\s=/\"'>]+)(?:\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+))?")

Attrs = tuple[tuple[str, str | None], ...]


@dataclass(frozen=True)
class SnapshotDecode:
    """Outcome of ``decode``: ``text`` is set only when ``status`` is ``ok``."""

    status: DecodeStatus
    text: str = ""


@dataclass(frozen=True)
class Token:
    """One lexical piece of the markup: kind is open, close, text, raw, decl or comment."""

    kind: str
    name: str = ""
    text: str = ""
    attrs: Attrs = ()
    self_closing: bool = False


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


def _parse_attrs(chunk: str) -> Attrs:
    out: list[tuple[str, str | None]] = []
    for name, raw in _ATTR.findall(chunk):
        quoted = _QUOTED.fullmatch(raw)
        value = (quoted.group(1) if quoted else raw) if raw else None
        out.append((name.lower(), None if value is None else unescape(value)))
    return tuple(out)


def _open_tag(tag: str, attrs: Attrs) -> str:
    parts = [tag]
    for name, value in attrs:
        parts.append(name if value is None else f'{name}="{escape(value, quote=True)}"')
    return "<" + " ".join(parts) + ">"


def _match_token(m: re.Match[str]) -> Token:
    if m.group("comment") is not None:
        return Token("comment", text=m.group(0))
    if m.group("raw") is not None:
        return Token("raw", name=m.group("rawname").lower(), text=m.group(0))
    if m.group("decl") is not None:
        return Token("decl", text=m.group(0))
    if m.group("name") is None:
        return Token("text", text=m.group("text"))
    name = m.group("name").lower()
    if m.group("close"):
        return Token("close", name=name)
    chunk = m.group("attrs")
    return Token("open", name, attrs=_parse_attrs(chunk), self_closing=chunk.rstrip().endswith("/"))


def _tokens(html: str) -> Iterator[Token]:
    return (_match_token(m) for m in _TOKEN.finditer(html))


def _attr(attrs: Attrs, key: str) -> str | None:
    return next((v if v is not None else "" for k, v in attrs if k == key), None)


def _must_drop(name: str, attrs: Attrs) -> bool:
    if name in DROPPED_TAGS or _attr(attrs, "id") == DIALOG_ID:
        return True
    return name == "meta" and "csrf" in (_attr(attrs, "name") or "").lower()


def _clean_attrs(name: str, attrs: Attrs) -> Attrs:
    kind = (_attr(attrs, "type") or "").strip().lower()
    secret = name == "input" and kind in {"hidden", "password"}
    out: list[tuple[str, str | None]] = []
    for key, value in attrs:
        if key.startswith("on") or key == "nonce" or (secret and key == "value"):
            continue
        if value is not None and re.sub(r"[\x00-\x20]", "", value).lower().startswith(
            "javascript:"
        ):
            continue
        out.append((key, value))
    return tuple(out)


def _drop_depth(tok: Token, drop_name: str, depth: int) -> int:
    """Nesting depth left inside a dropped element after ``tok`` (0 once it is closed)."""
    if tok.name != drop_name or tok.kind not in {"open", "close"}:
        return depth
    if tok.kind == "close":
        return depth - 1
    return depth if tok.self_closing else depth + 1


def _sanitized(tok: Token) -> str:
    if tok.kind == "open":
        return _open_tag(tok.name, _clean_attrs(tok.name, tok.attrs))
    if tok.kind == "close":
        return "" if tok.name in DROPPED_TAGS else f"</{tok.name}>"
    if tok.kind in {"comment", "raw"} and tok.name != "style":
        return ""
    return tok.text


def sanitize(html: str) -> str:
    """Remove scripts, frames, handlers, nonces, CSRF tokens, secret values, the feedback dialog."""
    out: list[str] = []
    drop_name = ""
    depth = 0
    for tok in _tokens(html):
        if depth:
            depth = _drop_depth(tok, drop_name, depth)
        elif tok.kind == "open" and _must_drop(tok.name, tok.attrs):
            drop_name = tok.name
            depth = 0 if tok.name in VOID_TAGS or tok.self_closing else 1
        else:
            out.append(_sanitized(tok))
    return "".join(out)


def _mask_text(text: str, *, digits_only: bool) -> str:
    def one(ch: str) -> str:
        if ch.isdigit():
            return "0"
        return "x" if ch.isalpha() and not digits_only else ch

    return "".join(one(c) for c in text)


def _is_keep(name: str, attrs: Attrs) -> bool:
    classes = (_attr(attrs, "class") or "").split()
    return (
        name in KEEP_TAGS
        or bool(KEEP_CLASSES.intersection(classes))
        or _attr(attrs, KEEP_ATTR) is not None
    )


def _mask_attrs(attrs: Attrs, *, digits_only: bool) -> Attrs:
    return tuple(
        (k, _mask_text(v, digits_only=digits_only) if v is not None and _masked_attr(k) else v)
        for k, v in attrs
    )


def _masked_attr(key: str) -> bool:
    return key in MASKED_ATTRS or key.startswith("data-")


def _close_in(stack: tuple[tuple[str, bool], ...], name: str) -> tuple[tuple[str, bool], ...]:
    """Drop the innermost open ``name`` and everything inside it (unchanged when not open)."""
    for index in range(len(stack) - 1, -1, -1):
        if stack[index][0] == name:
            return stack[:index]
    return stack


def mask(html: str) -> str:
    """Default-deny masking: letters -> x, digits -> 0; inside the keep list only digits."""
    out: list[str] = []
    stack: tuple[tuple[str, bool], ...] = ()  # (tag, keep) of open elements
    for tok in _tokens(html):
        keep = bool(stack) and stack[-1][1]
        if tok.kind == "open":
            keep = keep or _is_keep(tok.name, tok.attrs)
            out.append(_open_tag(tok.name, _mask_attrs(tok.attrs, digits_only=keep)))
            if tok.name not in VOID_TAGS and not tok.self_closing:
                stack = (*stack, (tok.name, keep))
        elif tok.kind == "close":
            stack = _close_in(stack, tok.name)
            out.append(f"</{tok.name}>")
        elif tok.kind == "text":
            out.append(escape(_mask_text(unescape(tok.text), digits_only=keep), quote=False))
        else:
            out.append(tok.text)
    return "".join(out)
