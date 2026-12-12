"""Snapshot decode, sanitize and mask (T-FB13).

The output of ``sanitize``/``mask`` is the subject here (it is committed as the snapshot file), so
the tests compare whole strings. The adversarial inputs are the security review's.
"""

from __future__ import annotations

import gzip
import time
from collections.abc import Callable
from pathlib import Path

import pytest
from jinja2 import Environment, FileSystemLoader

from budget_planner import web
from budget_planner.domain.snapshot import decode, mask, sanitize

FIXTURES = Path(__file__).parents[2] / "fixtures" / "snapshots"
FIXTURE = FIXTURES / "ledger.html"
# Linearity compares a quarter payload with the full one: linear work reads 4x, quadratic 16x, so
# the limit (10x) sits between them with 2.5x headroom each way. A loaded CI shard that read 3.3x
# against an expected 2x (T-MT66 attempt) stays far below it. CPU time, best of up to 5.
PART = 4
LINEAR_RATIO_LIMIT = 10.0
LINEAR_SLACK_S = 0.2
ATTEMPTS = 5


def _is_linear(
    render: Callable[[str], object],
    payload: str,
    clock: Callable[[], float] = time.process_time,
) -> bool:
    part = payload[: len(payload) // PART]
    t_part = t_full = float("inf")
    for _ in range(ATTEMPTS):
        start = clock()
        render(part)
        t_part = min(t_part, clock() - start)
        start = clock()
        render(payload)
        t_full = min(t_full, clock() - start)
        if t_full < LINEAR_RATIO_LIMIT * t_part + LINEAR_SLACK_S:
            return True
    return False


class _WorkClock:
    """Deterministic stand-in for CPU time: the clock reads the work units counted so far.

    The self-test of ``_is_linear`` must not depend on real CPU time. A loaded shard inflates a
    noisy ``t_part`` and let the 16x quadratic reference pass the 10x limit (T-MT73, issue 622).
    Counting operations gives the exact 4x (linear) and 16x (quadratic) ratios on every run.
    """

    def __init__(self) -> None:
        self.work = 0

    def __call__(self) -> float:
        return float(self.work)


def test_linearity_check_rejects_quadratic_work() -> None:
    payload = "a" * 60_000
    clock = _WorkClock()

    def quadratic(text: str) -> None:  # rescans the whole prefix at every character
        clock.work += sum(i for i in range(len(text)))

    def linear(text: str) -> None:
        clock.work += len(text)

    # Work units are 1e6x the slack scale so the 0.2 s slack cannot mask the quadratic case.
    assert not _is_linear(quadratic, payload, clock)
    assert _is_linear(linear, payload, clock)


def test_decode_roundtrip() -> None:
    result = decode(gzip.compress("héllo".encode()))
    assert (result.status, result.text) == ("ok", "héllo")


def test_decode_exact_limit_ok_and_over_is_too_large() -> None:
    assert decode(gzip.compress(b"a" * 100), max_raw=100).status == "ok"
    assert decode(gzip.compress(b"a" * 101), max_raw=100).status == "too_large"


def test_decode_bomb_is_too_large() -> None:
    bomb = gzip.compress(b"\0" * (50 * 1024 * 1024))
    assert len(bomb) < 100 * 1024
    assert decode(bomb).status == "too_large"


def test_decode_invalid() -> None:
    assert decode(b"not gzip").status == "invalid"
    assert decode(gzip.compress(b"abcdef" * 50)[:-10]).status == "invalid"
    assert decode(gzip.compress(b"\xff\xfe")).status == "invalid"


def test_sanitize_removes_secrets_and_scripts() -> None:
    out = sanitize(FIXTURE.read_text())
    for gone in (
        "CSRFSECRET123",
        "NONCEVAL9",
        "hunter2pass",
        "HIDDENTOKEN",
        "alert(1)",
        "steal()",
        "javascript:",
        "<script",
        "<style",
        "<iframe",
        "evil.example",
        "Secret draft",
        "inner",
        "<dialog",
        "hx-get",
        "q=Takeaway",
        "--cat",
    ):
        assert gone not in out
    assert '<link rel="stylesheet" href="/static/app.css">' in out
    assert "<p>after</p>" in out
    assert "5,014.55" in out


def test_mask_ledger_fragment() -> None:
    out = mask(sanitize(FIXTURE.read_text()))
    assert "<td>0,000.00</td>" in out
    assert "<td>xxxxxxxx</td>" in out
    assert '<td title="xxxx x0">xxxxxx xxxx</td>' in out
    assert '<div class="rd-tab">actual 000</div>' in out
    assert "<th>xxxxxx</th>" in out
    assert '<h1 data-snapshot-keep="">Ledger 0000</h1>' in out
    assert 'data-view="xxxxxx.xxxxxx"' in out
    assert "<p>xxxxx</p>" in out
    assert 'rel="stylesheet"' in out


def test_mask_ledger_keeps_classes_and_structure() -> None:
    """Visual fidelity: every class, the svg sprite icon and the element tree survive."""
    out = mask(sanitize(FIXTURE.read_text()))
    assert out == (FIXTURES / "ledger.masked.html").read_text()
    assert mask(FIXTURE.read_text()) == out  # mask alone applies the same allow-list


def test_mask_entities_and_drops_style() -> None:
    assert mask("<p>a &amp; b 7</p><style>.a{color:red}</style>") == "<p>x &amp; x 0</p>"


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param("<a" * 1_000_000, id="lt-a"),
        pytest.param("<a " * 700_000, id="lt-a-space"),
        pytest.param('<a x="' * 500_000, id="open-quote"),
        pytest.param("<" * 2_000_000, id="lt-run"),
        pytest.param("<span>" * 200_000 + "</div>" * 100_000, id="deep-unmatched-close"),
        pytest.param(FIXTURE.read_text() * 2_000, id="real-page-1.5mb"),
    ],
)
def test_sanitize_and_mask_are_linear(payload: str) -> None:
    assert _is_linear(sanitize, payload)
    assert _is_linear(mask, payload)


def test_unterminated_tag_becomes_escaped_text() -> None:
    # "<a<p>" is one (unknown, unwrapped) tag named "a<p", as in a browser; the last "<a" never ends
    assert sanitize("<p>ok</p><a" * 3) == "<p>ok</p>okok&lt;a"
    assert mask('<p>5</p><a x="Takeaway') == '<p>0</p>&lt;x x="xxxxxxxx'


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        ("<svg><style><img src=x onerror=alert(1)></style></svg>", "<svg></svg>"),
        ("<math><mtext><table><mglyph><style><img src=x onerror=alert(1)>", ""),
        ("<img src=x onerror=alert(1) '>", "<img>"),
        ('<img src=x onerror=alert(1) "><p class=a>z</p>', '<img><p class="a">z</p>'),
        ("<scr<script>ipt>alert(1)</script>", "ipt&gt;alert(1)"),
        ("<SCRIPT>alert(1)</SCRIPT>after", "after"),
        ("<script>a</script >b<script/x>c</script>d", "bd"),
        ('<noscript><p title="</noscript><img src=x onerror=alert(1)>"></noscript>', '<img>"&gt;'),
        ("<!-- a --!> <img src=x onerror=alert(1)> -->", " <img> --&gt;"),
        ("<!--><img src=x onerror=alert(1)>", "<img>"),
        ('<iframe srcdoc="<script>alert(1)</script>"></iframe>', ""),
        ('<div srcdoc="&lt;script&gt;alert(1)&lt;/script&gt;"></div>', "<div></div>"),
        ("<svg onload=alert(1)>", "<svg>"),
        ('<frameset onload=alert(1)><frame src="javascript:alert(1)">', ""),
        ("<object data=x>Takeaway<p>z", ""),
        ("<embed src=x><p>after</p>", "<p>after</p>"),
    ],
)
def test_sanitize_script_vectors(payload: str, expected: str) -> None:
    assert sanitize(payload) == expected


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        ('<base href="https://evil.example/">', ""),
        ('<meta http-equiv="refresh" content="0;url=https://evil.example">', ""),
        (
            '<form action="https://evil.example"><button formaction="//x">Go</button></form>',
            "<form><button>Go</button></form>",
        ),
        ('<link rel=import href="https://evil.example">', ""),
        ('<link rel="stylesheet" href="//evil.example/x.css">', ""),
        ('<link rel="stylesheet" href="/\\evil.example/x.css">', ""),
        (
            "<style>@import url(https://evil.example/x.css);"
            " .a{background:url(https://evil.example/p)}</style>",
            "",
        ),
        ('<a href="data:text/html,<script>alert(1)</script>">x</a>', "<a>x</a>"),
        ('<a href="vbscript:msgbox">x</a>', "<a>x</a>"),
        ('<a href=" javascript:alert(1)">x</a>', "<a>x</a>"),
        ('<a href="jav&#x09;ascript:alert(1)">x</a>', "<a>x</a>"),
        ('<a href="https://evil.example/">x</a>', "<a>x</a>"),
        (
            '<svg><a><animate attributeName="href" values="x;javascript:alert(1)"/>'
            "<text>click</text></a></svg>",
            "<svg><a><text>click</text></a></svg>",
        ),
        (
            '<svg><set attributeName="href" to="javascript:alert(1)"/>'
            '<use xlink:href="data:x" href="//e/#a"/></svg>',
            "<svg><use></use></svg>",
        ),
        (
            '<img src="/static/rd/logo.svg?v=1" srcset="https://e/x 1x">',
            '<img src="/static/rd/logo.svg">',
        ),
        ('<img src="/ledger/export.csv">', "<img>"),
    ],
)
def test_sanitize_drops_active_and_navigating_markup(payload: str, expected: str) -> None:
    assert sanitize(payload) == expected


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        ("<svg><![CDATA[ Takeaway 5014.55 ]]></svg>", "<svg></svg>"),
        ("<?xml Takeaway 5014?><p>a</p>", "<p>x</p>"),
        ("<!DOCTYPE Takeaway 5014><p>a</p>", "<p>x</p>"),
        ("<!DOCTYPE html><p>a</p>", "<!doctype html><p>x</p>"),
        ("<!-- Takeaway 5014 --><p>a</p>", "<p>x</p>"),
        ('<style>.x::after{content:"Takeaway 5014"}</style>', ""),
        (
            '<a href="/ledger/export.csv?q=Takeaway&amp;format=csv#Takeaway" '
            'aria-valuetext="5014 PLN" '
            'aria-describedby="note-Takeaway" id="tx-Takeaway" name="Takeaway" '
            'hx-vals=\'{"amount":"5014"}\' hx-confirm="Delete Takeaway 5014?" '
            'content="Takeaway">x</a>',
            '<a href="/ledger/export.csv" id="xx-xxxxxxxx" name="xxxxxxxx">x</a>',
        ),
        (
            "<h2>one-time password · ann@example.com</h2>",
            "<h2>xxx-xxxx xxxxxxxx · xxx@xxxxxxx.xxx</h2>",
        ),
        ("<h1>Takeaway</h1>", "<h1>xxxxxxxx</h1>"),
        ("<h1 data-snapshot-keep>Ledger</h1>", '<h1 data-snapshot-keep="">Ledger</h1>'),
        ('<a href="/accounts/5014/x">a</a>', '<a href="/accounts/0000/x">x</a>'),
        (
            '<link rel=stylesheet href="/static/app-123.css">',
            '<link rel="stylesheet" href="/static/app-123.css">',
        ),
        (
            '<svg><use href="/static/icons-2.svg#i-5"/></svg>',
            '<svg><use href="/static/icons-2.svg#i-5"></use></svg>',
        ),
        ("<p>Ⓐ</p>", "<p>x</p>"),
        (
            '<header class="rd-dialog__band"><h2 class="rd-dialog__title">'
            "one-time password · ann@example.com</h2></header>",
            '<header class="rd-dialog__band"><h2 class="rd-dialog__title">'
            "xxx-xxxx xxxxxxxx · xxx@xxxxxxx.xxx</h2></header>",
        ),
        (
            '<header><p class="rd-dialog__hero-note">Groceries at Lidl</p></header>',
            '<header><p class="rd-dialog__hero-note">xxxxxxxxx xx xxxx</p></header>',
        ),
        ("<th>Groceries</th>", "<th>xxxxxxxxx</th>"),
        (
            '<p class="rd-caption">signed in as ann@example.com</p>',
            '<p class="rd-caption">xxxxxx xx xx xxx@xxxxxxx.xxx</p>',
        ),
        ("<nav><a>ledger</a></nav>", "<nav><a>ledger</a></nav>"),
        (
            '<nav><p>Ann</p><h2 class="x__title">Ann</h2></nav>',
            '<nav><p>xxx</p><h2 class="x__title">xxx</h2></nav>',
        ),
        (
            "<label data-snapshot-mask>Groceries</label>",
            '<label data-snapshot-mask="">xxxxxxxxx</label>',
        ),
        ('<a href="/static/../accounts/5014">a</a>', '<a href="/static/../accounts/0000">x</a>'),
        ("<p style=\"--note:'Takeaway 5014'\">a</p>", "<p>x</p>"),
        ('<meta name="description" content="Takeaway 5014">', ""),
        ("<p>¼ ½ ① Ⅻ \u0665 ² ą</p>", "<p>0 0 0 0 0 0 x</p>"),  # \u0665: Arabic-Indic five
        ("<th>¼ Ⅻ Total</th>", "<th>0 0 xxxxx</th>"),
        ("<p>&#53;&#48;14 T&#97;keaway &lt;b&gt;</p>", "<p>0000 xxxxxxxx &lt;x&gt;</p>"),
        (
            '<input value="5014" placeholder="Takeaway" data-amount="-12.50">',
            '<input value="0000" placeholder="xxxxxxxx" data-amount="-00.00">',
        ),
        (
            '<label for="cat-Takeaway">Category 7</label>',
            '<label for="xxx-xxxxxxxx">Category 0</label>',
        ),
        (
            '<div class="rd-tab"><span>actual 616</span></div>',
            '<div class="rd-tab"><span>actual 000</span></div>',
        ),
        (
            '<p class="Takeaway 5014">a</p><p class="a\'b">c</p>',
            '<p class="Takeaway 5014">x</p><p>x</p>',
        ),
        ('<td colspan="2;x" width="10%" fill="url(#a)">1</td>', '<td width="10%">0</td>'),
        ('<custom-el title="Takeaway">Card<b>Credit</b></custom-el>', "xxxx<b>xxxxxx</b>"),
    ],
)
def test_mask_default_deny(payload: str, expected: str) -> None:
    assert mask(payload) == expected


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        ("<input type=HIDDEN value=secret1>", '<input type="HIDDEN">'),
        ('<input type=" password" value=secret2>', "<input>"),
        ("<input type=hidden value=s3 type=text>", '<input type="hidden">'),
        ("<input value=s4 type=hidden>", '<input type="hidden">'),
        ("<meta name=CSRF-token content=tok><meta content=tok2 name=csrf_token>", ""),
        ("<div id=feedback><p>Secret</p></div><p>after</p>", "<p>after</p>"),
        ('<dialog id="FEEDBACK"><p>Secret</p></dialog>', ""),
        (
            '<dialog id="feedback"><dialog>inner</dialog><p>Secret2</p></dialog><p>after</p>',
            "<p>after</p>",
        ),
    ],
)
def test_sanitize_removes_secrets(payload: str, expected: str) -> None:
    assert sanitize(payload) == expected


def test_unclosed_cells_do_not_inherit_keep() -> None:
    """A kept ``<th>`` ends at the next cell; its letters must not leak into that cell."""
    assert mask("<tr><th data-snapshot-keep>Amount<td>Takeaway</tr>") == (
        '<tr><th data-snapshot-keep="">Amount</th><td>xxxxxxxx</td></tr>'
    )


def test_real_dialog_title_and_hero_note_are_masked() -> None:
    """The real dialog macro, rendered with sample user values: none survives the mask."""

    templates = Path(web.__file__).parent / "templates"
    env = Environment(loader=FileSystemLoader(templates), autoescape=True)
    src = (
        '{% from "fragments/dialogs/dialog.html" import dialog %}'
        '{% call dialog("dlg-otp", "one-time password · " ~ email, size="md", actions=[]) %}'
        "<p>x</p>{% endcall %}"
        '{% call dialog("acc", "edit account · " ~ acc, hero={"currency": "PLN", '
        '"amount_value": "12.00", "note": "Groceries at Lidl"}, actions=[]) %}<p>x</p>{% endcall %}'
    )
    out = mask(env.from_string(src).render(email="ann@example.com", acc="mBank Savings"))
    for leaked in ("ann", "example", "mBank", "Savings", "Groceries", "Lidl"):
        assert leaked not in out


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        (
            '<button data-snapshot-mask aria-label="Remove passkey Ann phone">remove</button>',
            '<button data-snapshot-mask="" aria-label="xxxxxx xxxxxxx xxx xxxxx">xxxxxx</button>',
        ),
        (
            "<button data-snapshot-mask>+ new category “<span>Rent</span>”</button>",
            '<button data-snapshot-mask="">+ xxx xxxxxxxx “<span>xxxx</span>”</button>',
        ),
        ("<button>save <span>Rent</span></button>", "<button>save <span>Rent</span></button>"),
    ],
)
def test_user_value_buttons_opt_out_of_keep(payload: str, expected: str) -> None:
    assert mask(payload) == expected


def test_kept_button_aria_label_is_masked_only_on_the_button_itself() -> None:
    """A kept button keeps its letters; ``data-snapshot-mask`` must sit on the button (a wrapper
    does not reach it), then its aria-label and text are masked."""
    kept = '<button aria-label="Sign out Ann iPhone">sign out</button>'
    assert mask(kept) == kept
    masked = '<button data-snapshot-mask aria-label="Sign out Ann iPhone">sign out</button>'
    assert mask(masked) == (
        '<button data-snapshot-mask="" aria-label="xxxx xxx xxx xxxxxx">xxxx xxx</button>'
    )


def test_real_session_row_masks_device_label() -> None:
    templates = Path(web.__file__).parent / "templates"
    env = Environment(loader=FileSystemLoader(templates), autoescape=True)
    row = {
        "title": "t",
        "device": "d",
        "ip_text": "ip",
        "is_current": False,
        "signed_in": "a",
        "last_seen": "b",
        "expires": "c",
        "handle": "h1",
        "button_label": "Sign out Ann iPhone",
    }
    out = mask(env.get_template("fragments/rows/session-row.html").render(row=row))
    assert "Ann" not in out
    assert "iPhone" not in out


def test_client_sent_stylesheet_links_are_kept_and_absolute_ones_dropped() -> None:
    head = (
        "<head><meta charset=utf-8>"
        '<link rel=stylesheet href="/static/rd/css/app.bundle.css">'
        '<link rel=stylesheet href="/static/rd/app/overrides.css">'
        '<link rel=stylesheet href="https://evil.example/static/rd/css/app.bundle.css?v=v3.6.3">'
        "</head>"
    )
    out = sanitize(f"<html>{head}<body><p>x</p></body></html>")
    assert out.count("<link") == 2
    assert '<link rel="stylesheet" href="/static/rd/css/app.bundle.css">' in out
    assert '<link rel="stylesheet" href="/static/rd/app/overrides.css">' in out
    assert "evil.example" not in out


def test_fidelity_attributes_survive_sanitize_and_mask() -> None:
    html = (
        '<body><div popover id="m1">'
        '<button aria-pressed="true" aria-checked="mixed">Go</button></div>'
        '<span class="rd-chip" data-color="coral">Groceries</span></body>'
    )
    for out in (sanitize(html), mask(html)):
        assert "<div popover" in out
        assert 'aria-pressed="true"' in out
        assert 'aria-checked="mixed"' in out
        assert 'data-color="coral"' in out
    assert "Groceries" in sanitize(html)
    assert "xxxxxxxxx" in mask(html)  # chip text is still masked
    assert 'id="m1"' in sanitize(html)
    assert 'id="x0"' in mask(html)


@pytest.mark.parametrize(
    "attr",
    [
        'data-color="evil\\""',
        'data-color="c-ff0000"',
        'data-color="Coral"',
        'aria-pressed="yes"',
        'aria-checked="javascript:1"',
    ],
)
def test_out_of_allowlist_values_are_dropped(attr: str) -> None:
    out = sanitize(f"<span {attr}>a</span>")
    assert out == "<span>a</span>"


def test_popover_value_is_not_emitted_only_the_flag() -> None:
    assert sanitize('<div popover="manual">a</div>') == "<div popover>a</div>"
