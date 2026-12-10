"""The invite-email preview writes the sample files (T-IE18); the browser check is the recipe."""

from __future__ import annotations

import importlib.util
import sys
from email import message_from_bytes, policy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("mail_preview", ROOT / "scripts/mail_preview.py")
assert _spec is not None and _spec.loader is not None
mail_preview = importlib.util.module_from_spec(_spec)
sys.modules["mail_preview"] = mail_preview
_spec.loader.exec_module(mail_preview)


def test_files_hold_the_fixed_sample(tmp_path: Path) -> None:
    files = mail_preview.write_files(tmp_path, mail_preview.render_sample())
    link = "https://rising-dough.example.test/invite/k3Td9xQ2mV7rLw8p"
    text = files["txt"].read_text(encoding="utf-8")
    html = files["html"].read_text(encoding="utf-8")
    assert link in text
    assert "owner@example.test invited you to join Rising Dough" in text
    assert "3 DEC 2026, 7 days" in text
    assert link in html
    assert "[ accept invite ]" in html


def test_eml_is_multipart_text_then_html(tmp_path: Path) -> None:
    files = mail_preview.write_files(tmp_path, mail_preview.render_sample())
    msg = message_from_bytes(files["eml"].read_bytes(), policy=policy.default)
    assert msg["Subject"] == "owner@example.test invited you to Rising Dough"
    assert msg["From"] == "Rising Dough <noreply@rising-dough.eu>"
    assert msg.get_content_type() == "multipart/alternative"
    parts = list(msg.iter_parts())
    assert [p.get_content_type() for p in parts] == ["text/plain", "text/html"]
    assert parts[0].get_content() == files["txt"].read_text(encoding="utf-8")
    assert parts[1].get_content() == files["html"].read_text(encoding="utf-8")


def test_no_style_variant_drops_style_blocks_only(tmp_path: Path) -> None:
    files = mail_preview.write_files(tmp_path, mail_preview.render_sample())
    full = files["html"].read_text(encoding="utf-8")
    bare = files["nostyle"].read_text(encoding="utf-8")
    assert "<style>" in full
    assert "<style" not in bare
    assert "[ accept invite ]" in bare
    assert 'style="margin:0' in bare


def test_default_output_directory() -> None:
    assert Path("build/mail-preview") == mail_preview.DEFAULT_OUT
