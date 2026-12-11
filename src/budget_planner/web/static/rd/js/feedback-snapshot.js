/*
 * Feedback page snapshot, browser side (T-FB22, ADR-0182, requirements 17, spec docs/design/specs/feedback.md
 * "Reference · masking"). On send, with "attach this page" ticked, the page under the dialog is cloned,
 * stripped and masked, then gzipped (CompressionStream) and base64-encoded into the hidden `snapshot`
 * field. Unticked, the field is disabled, so the request carries no `snapshot` at all.
 *
 * The mask mirrors src/budget_planner/domain/snapshot.py (the server stays the authority and masks again):
 *   - dropped with their content: the #feedback dialog, script, style, iframe, template, object, ...
 *     (DROPPED_TAGS), comments; unknown tags lose their attributes (the server unwraps them);
 *   - attributes: an allow-list (VERBATIM_ATTRS with the same value rules, href/src same-origin paths,
 *     boolean attributes); value, placeholder, title, aria-label, alt, id, for, name and data-* are masked;
 *     everything else (on*, hx-*, style, nonce, content, ...) is removed; hidden and password inputs lose
 *     their value; only <meta charset> and <link rel=stylesheet href=/...> stay in the head;
 *   - text: letters (and letter-like symbols) -> x, numerics -> 0; readable only inside the keep list
 *     (nav, button, label, .rd-tab, .rd-unit, .rd-bake__label, [data-snapshot-keep]); h1-h6, p and
 *     classes ending in __title / __note never inherit keep; [data-snapshot-mask] masks a kept subtree;
 *     numerics are masked everywhere, ids/for/name in full.
 *
 * Exports `maskDocument` (a Document -> masked HTML string) and `prepare` (fill the context fields and
 * the snapshot of a feedback form; false when the page is too big). feedback.js calls `prepare` on send.
 */

export const MAX_RAW = 2 * 1024 * 1024; // domain.limits.FEEDBACK_SNAPSHOT_MAX_RAW
export const TOO_BIG = 'This page is too big to attach. Untick it to send.';

const DIALOG_ID = 'feedback';
const RAWTEXT_TAGS = ['script', 'style', 'xmp', 'iframe', 'noembed', 'noframes', 'noscript'];
const DROPPED_TAGS = new Set([
  ...RAWTEXT_TAGS,
  'object', 'embed', 'template', 'math', 'foreignobject', 'animate', 'animatemotion',
  'animatetransform', 'set', 'base', 'frame', 'frameset', 'plaintext', 'applet', 'portal',
  'fencedframe', 'handler', 'listener',
]);
const SVG_ONLY_TAGS = [
  'svg', 'g', 'path', 'rect', 'circle', 'line', 'polyline', 'polygon', 'text', 'tspan', 'desc',
  'defs', 'use',
];
const HTML_TAGS = [
  'html', 'head', 'body', 'header', 'nav', 'main', 'section', 'article', 'aside', 'footer',
  'div', 'span', 'p', 'a', 'ul', 'ol', 'li', 'dl', 'dt', 'dd',
  'table', 'thead', 'tbody', 'tfoot', 'tr', 'th', 'td', 'caption',
  'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'title', 'meta', 'link',
  'button', 'label', 'input', 'select', 'option', 'textarea', 'form', 'fieldset', 'legend',
  'dialog', 'details', 'summary', 'img', 'small', 'strong', 'em', 'b', 'i', 'code', 'pre',
  'br', 'hr', 'kbd', 'output', 'figure', 'figcaption', 'datalist',
];
const ALLOWED_TAGS = new Set([...HTML_TAGS, ...SVG_ONLY_TAGS]);
const KEEP_TAGS = new Set(['nav', 'button', 'label']);
const NO_INHERIT_TAGS = new Set(['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p']);
const NO_INHERIT_SUFFIXES = ['__title', '__note'];
const KEEP_CLASSES = new Set(['rd-tab', 'rd-unit', 'rd-bake__label']);
const KEEP_ATTR = 'data-snapshot-keep';
const MASK_ATTR = 'data-snapshot-mask';
const BOOLEAN_ATTRS = new Set(['hidden', 'disabled', 'checked', 'selected', 'open', 'popover']);
const MASKED_ATTRS = new Set(['value', 'placeholder', 'title', 'aria-label', 'alt', 'id', 'for', 'name']);
const ID_ATTRS = new Set(['id', 'for', 'name']);
const SECRET_INPUT_TYPES = new Set(['hidden', 'password']);

// Category chip colour names (category-colors.css); mirrors CHIP_COLORS in domain/snapshot.py.
const CHIP_COLORS = [
  'aqua', 'blue', 'chartreuse', 'coral', 'cyan', 'emerald', 'gold', 'green', 'grey', 'indigo', 'jade',
  'leaf', 'lime', 'magenta', 'mint', 'orange', 'orchid', 'peach', 'periwinkle', 'pink', 'purple', 'red',
  'rose', 'seafoam', 'silver', 'sky', 'tangerine', 'teal', 'violet', 'yellow',
];
const full = (source) => new RegExp(`^(?:${source})$`);
const TOKEN_VALUE = full('[A-Za-z][A-Za-z0-9 \\-]{0,63}');
const NUMBER = full('[0-9.+\\-eE% ]{1,32}');
const COORDS = full('[0-9.,+\\-eE\\t\\n\\r ]*');
const VERBATIM_ATTRS = new Map([
  ['class', full('[A-Za-z0-9_\\-\\t\\n\\r ]*')],
  ...['role', 'type', 'rel', 'lang', 'dir', 'stroke-linecap', 'stroke-linejoin', 'fill-rule'].map(
    (key) => [key, TOKEN_VALUE],
  ),
  ...['colspan', 'rowspan', 'width', 'height', 'tabindex', 'x', 'y', 'cx', 'cy', 'r', 'rx', 'ry',
    'stroke-width', 'x1', 'y1', 'x2', 'y2'].map((key) => [key, NUMBER]),
  ['viewbox', COORDS],
  ['points', COORDS],
  ['d', full('[0-9.,+\\-eEMmLlHhVvCcSsQqTtAaZz\\t\\n\\r ]*')],
  ['transform', full('(?:(?:matrix|translate|scale|rotate|skewX|skewY)\\([0-9.,+\\-eE\\t\\n\\r ]*\\)[,\\t\\n\\r ]*)*')],
  ['fill', full('none|currentColor|transparent|#[0-9A-Fa-f]{3,8}|var\\(--[a-z0-9\\-]{1,40}\\)')],
  ['stroke', full('none|currentColor|transparent|#[0-9A-Fa-f]{3,8}|var\\(--[a-z0-9\\-]{1,40}\\)')],
  ...['aria-hidden', 'aria-expanded', 'aria-selected'].map((key) => [key, full('true|false')]),
  ['aria-current', full('page|step|location|date|time|true|false')],
  ...['aria-pressed', 'aria-checked'].map((key) => [key, full('true|false|mixed')]),
  ['data-theme', full('[a-z\\-]{1,20}')],
  ['data-color', full(CHIP_COLORS.join('|'))],
]);
const DATA_ATTR = full('data-[a-z0-9_.\\-]{1,64}');
const SAME_ORIGIN_PATH = full('/(?!/)[A-Za-z0-9/._~%\\-]*');
const FRAGMENT = full('[A-Za-z0-9_\\-]{1,64}');
const CHARSET = full('[A-Za-z0-9\\-]{1,20}');

// Python's str.isnumeric() also holds for these Han numerals (category Lo), and the server masks
// letter-like symbols (category So, "LETTER" in the name: circled, parenthesized, squared, regional
// indicator letters) as letters. Both lists generated from unicodedata 15.0 (Python 3.12).
const HAN_NUMERALS =
  '\\u{3405}\\u{3483}\\u{382A}\\u{3B4D}\\u{4E00}\\u{4E03}\\u{4E07}\\u{4E09}\\u{4E5D}\\u{4E8C}\\u{4E94}' +
  '\\u{4E96}\\u{4EBF}-\\u{4EC0}\\u{4EDF}\\u{4EE8}\\u{4F0D}\\u{4F70}\\u{5104}\\u{5146}\\u{5169}\\u{516B}' +
  '\\u{516D}\\u{5341}\\u{5343}-\\u{5345}\\u{534C}\\u{53C1}-\\u{53C4}\\u{56DB}\\u{58F1}\\u{58F9}\\u{5E7A}' +
  '\\u{5EFE}-\\u{5EFF}\\u{5F0C}-\\u{5F0E}\\u{5F10}\\u{62FE}\\u{634C}\\u{67D2}\\u{6F06}\\u{7396}\\u{767E}' +
  '\\u{8086}\\u{842C}\\u{8CAE}\\u{8CB3}\\u{8D30}\\u{9621}\\u{9646}\\u{964C}\\u{9678}\\u{96F6}\\u{F96B}' +
  '\\u{F973}\\u{F978}\\u{F9B2}\\u{F9D1}\\u{F9D3}\\u{F9FD}\\u{20001}\\u{20064}\\u{200E2}\\u{20121}' +
  '\\u{2092A}\\u{20983}\\u{2098C}\\u{2099C}\\u{20AEA}\\u{20AFD}\\u{20B19}\\u{22390}\\u{22998}\\u{23B1B}' +
  '\\u{2626D}\\u{2F890}';
const LETTERLIKE_SYMBOLS =
  '\\u{2129}\\u{249C}-\\u{24E9}\\u{1F110}-\\u{1F12C}\\u{1F130}-\\u{1F149}\\u{1F150}-\\u{1F169}' +
  '\\u{1F170}-\\u{1F18A}\\u{1F1A5}\\u{1F1E6}-\\u{1F1FF}\\u{1F48C}\\u{1F520}-\\u{1F521}\\u{1F524}';
const MASK_CHARS = new RegExp(`([\\p{N}${HAN_NUMERALS}])|([\\p{L}${LETTERLIKE_SYMBOLS}])`, 'gu');
const NUMERIC_CHARS = new RegExp(`[\\p{N}${HAN_NUMERALS}]`, 'gu');

/** Letters -> x, numerics -> 0 (only numerics when `keep`); everything else kept. */
export function maskText(text, keep) {
  if (keep) return text.replace(NUMERIC_CHARS, '0');
  return text.replace(MASK_CHARS, (_, numeric) => (numeric ? '0' : 'x'));
}

/** A same-origin absolute URL as path + query + fragment; anything else unchanged. */
function sameOriginRelative(url) {
  if (!/^[A-Za-z][A-Za-z0-9+.-]*:\/\//.test(url)) return url;
  try {
    const parsed = new URL(url, location.href);
    return parsed.origin === location.origin ? parsed.pathname + parsed.search + parsed.hash : url;
  } catch {
    return url;
  }
}

/** The path of a relative same-origin URL (query and fragment dropped); null otherwise. */
function relativePath(rawUrl) {
  const url = sameOriginRelative(rawUrl);
  const path = url.split(/[?#]/, 1)[0];
  return SAME_ORIGIN_PATH.test(path) ? path : null;
}

/** Digits in a path are ids; only /static/ asset paths (no `..`) stay intact. */
function maskPath(path) {
  if (path.startsWith('/static/') && !path.split('/').includes('..')) return path;
  return path.replace(/[0-9]/g, '0');
}

function useHref(rawUrl) {
  const url = sameOriginRelative(rawUrl);
  const hash = url.indexOf('#');
  const path = hash === -1 ? url : url.slice(0, hash);
  const fragment = hash === -1 ? '' : url.slice(hash + 1);
  if (!FRAGMENT.test(fragment)) return null;
  if (path && !(path.startsWith('/static/') && SAME_ORIGIN_PATH.test(path))) return null;
  return `${path}#${fragment}`;
}

function urlValue(tag, key, value) {
  if (tag === 'use' && key === 'href') return useHref(value);
  const path = relativePath(value);
  if (path === null) return null;
  if (tag === 'img' && key === 'src') return path.startsWith('/static/') ? path : null;
  return tag === 'a' && key === 'href' ? maskPath(path) : null;
}

/** The value to keep for one attribute, or null to remove it (default deny). */
function attrValue(tag, key, value, keep) {
  if (key === 'href' || key === 'src') return urlValue(tag, key, value);
  const rule = VERBATIM_ATTRS.get(key);
  if (rule) return rule.test(value) ? value : null;
  if (MASKED_ATTRS.has(key) || DATA_ATTR.test(key)) return maskText(value, keep && !ID_ATTRS.has(key));
  return null;
}

function classesOf(el) {
  return (el.getAttribute('class') || '').split(/\s+/).filter(Boolean);
}

function isKeep(el, tag) {
  if (el.hasAttribute(MASK_ATTR)) return false;
  return KEEP_TAGS.has(tag) || classesOf(el).some((c) => KEEP_CLASSES.has(c)) || el.hasAttribute(KEEP_ATTR);
}

function ownKeepOnly(el, tag) {
  return NO_INHERIT_TAGS.has(tag) || classesOf(el).some((c) => NO_INHERIT_SUFFIXES.some((s) => c.endsWith(s)));
}

function keeps(el, tag, parentKeep) {
  if (el.hasAttribute(MASK_ATTR)) return false;
  return (parentKeep && !ownKeepOnly(el, tag)) || isKeep(el, tag);
}

function headTag(el, tag) {
  if (tag === 'meta') {
    const charset = el.getAttribute('charset');
    if (charset === null || !CHARSET.test(charset)) return false;
    for (const attr of [...el.attributes]) if (attr.name !== 'charset') el.removeAttributeNode(attr);
    return true;
  }
  const raw = relativePath(el.getAttribute('href') || '');
  const stylesheet = (el.getAttribute('rel') || '').trim().toLowerCase() === 'stylesheet';
  if (raw === null || !stylesheet) return false;
  for (const attr of [...el.attributes]) el.removeAttributeNode(attr);
  el.setAttribute('rel', 'stylesheet');
  el.setAttribute('href', maskPath(raw));
  return true;
}

function scrubAttributes(el, tag, keep) {
  const kind = (el.getAttribute('type') || '').trim().toLowerCase();
  const secret = tag === 'input' && SECRET_INPUT_TYPES.has(kind);
  for (const attr of [...el.attributes]) {
    const key = attr.name.toLowerCase();
    const out = BOOLEAN_ATTRS.has(key) ? '' : attrValue(tag, key, attr.value, keep);
    if (out === null || (secret && key === 'value')) el.removeAttributeNode(attr);
    else attr.value = out;
  }
}

function dropped(el, tag) {
  return DROPPED_TAGS.has(tag) || (el.getAttribute('id') || '').trim().toLowerCase() === DIALOG_ID;
}

/** Strip and mask `el` in place (it is part of a detached clone); false when it must go. */
function scrubElement(el, parentKeep) {
  const tag = el.localName.toLowerCase();
  if (dropped(el, tag)) return false;
  let keep = parentKeep;
  if (!ALLOWED_TAGS.has(tag)) {
    for (const attr of [...el.attributes]) el.removeAttributeNode(attr);
  } else if (tag === 'meta' || tag === 'link') {
    return headTag(el, tag);
  } else {
    keep = keeps(el, tag, parentKeep);
    scrubAttributes(el, tag, keep);
  }
  for (const child of [...el.childNodes]) {
    if (child.nodeType === Node.TEXT_NODE) child.data = maskText(child.data, keep);
    else if (child.nodeType !== Node.ELEMENT_NODE || !scrubElement(child, keep)) child.remove();
  }
  return true;
}

/** The masked HTML of `doc` (a clone is taken; `doc` is not touched). */
export function maskDocument(doc) {
  const root = doc.documentElement.cloneNode(true);
  scrubElement(root, false);
  return `<!doctype html>${root.outerHTML}`;
}

async function gzipBase64(bytes) {
  const stream = new Blob([bytes]).stream().pipeThrough(new CompressionStream('gzip'));
  const gz = new Uint8Array(await new Response(stream).arrayBuffer());
  let binary = '';
  for (let i = 0; i < gz.length; i += 0x8000) {
    binary += String.fromCharCode(...gz.subarray(i, i + 0x8000));
  }
  return btoa(binary);
}

/** `{ok, b64}`: the gzip + base64 of the masked page, or ok=false when over MAX_RAW before gzip. */
export async function captureSnapshot(doc = document) {
  const bytes = new TextEncoder().encode(maskDocument(doc));
  if (bytes.length > MAX_RAW) return { ok: false, b64: '' };
  return { ok: true, b64: await gzipBase64(bytes) };
}

function resolvedTheme() {
  const set = document.documentElement.dataset.theme;
  if (set === 'light' || set === 'dark') return set;
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

function setField(form, name, value) {
  const field = form.elements.namedItem(name);
  if (field instanceof HTMLInputElement) field.value = value;
}

/** Fill the hidden context fields (spec "What a report holds"). */
export function fillContext(form) {
  setField(form, 'path', window.location.pathname); // never the query or hash: a search can name a payee
  setField(form, 'theme', resolvedTheme());
  setField(form, 'viewport', `${window.innerWidth}x${window.innerHeight}@${window.devicePixelRatio}`);
  setField(form, 'browser', navigator.userAgent);
  setField(form, 'locale', navigator.language || '');
  setField(form, 'time_zone', Intl.DateTimeFormat().resolvedOptions().timeZone || '');
}

function tooBigLine(form, attach, show) {
  let line = form.querySelector('#fb-attach-err');
  if (!line && show) {
    line = document.createElement('p');
    line.className = 'rd-fb-hint rd-fb-hint--error';
    line.id = 'fb-attach-err';
    line.textContent = TOO_BIG;
    attach.closest('.rd-fb-attach')?.append(line);
    const described = (attach.getAttribute('aria-describedby') || '').split(/\s+/).filter(Boolean);
    attach.setAttribute('aria-describedby', [...described, line.id].join(' '));
  }
  if (line) line.hidden = !show;
}

/**
 * Ready `form` for send: context fields, and the snapshot only when "attach this page" is ticked.
 * Resolves false (nothing to send) when the page is over MAX_RAW; the too-big line shows under the tick.
 */
export async function prepare(form) {
  fillContext(form);
  const attach = form.querySelector('#fb-attach');
  const field = form.elements.namedItem('snapshot');
  if (!(field instanceof HTMLInputElement)) return true;
  field.value = '';
  field.disabled = true;
  if (!(attach instanceof HTMLInputElement) || !attach.checked) {
    if (attach) tooBigLine(form, attach, false);
    return true;
  }
  const snap = await captureSnapshot(document);
  tooBigLine(form, attach, !snap.ok);
  if (!snap.ok) return false;
  field.value = snap.b64;
  field.disabled = false;
  return true;
}

function wire(form) {
  const field = form.elements.namedItem('snapshot');
  if (field instanceof HTMLInputElement) field.disabled = true; // unticked: no snapshot field sent
  const attach = form.querySelector('#fb-attach');
  attach?.addEventListener('change', () => {
    if (!attach.checked) tooBigLine(form, attach, false);
  });
}

const dialog = document.getElementById(DIALOG_ID);
const fbForm = dialog?.querySelector('form');
if (fbForm) wire(fbForm);
