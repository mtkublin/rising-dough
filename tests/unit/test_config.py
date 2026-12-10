from __future__ import annotations

import warnings

import pytest

from budget_planner import config as config_module
from budget_planner.config import Settings, get_settings
from budget_planner.web.templating import build_jinja_env


@pytest.fixture(autouse=True)
def _clear_cache() -> None:
    get_settings.cache_clear()


def test_defaults_match_requirements() -> None:
    # The root conftest pins ``BUDGET_ENV=test`` so the suite stays quiet;
    # assert against that shape here. Dev-specific behaviour has its own
    # test that overrides via ``monkeypatch``.
    s = Settings(_env_file=None)
    assert s.env == "test"
    assert s.base_currency == "PLN"
    assert s.display_timezone == "Europe/Warsaw"
    assert s.bind_host == "127.0.0.1"
    assert s.bind_port == 8000
    assert s.trusted_hosts == ()
    assert s.session_lifetime_days == 14
    assert s.session_absolute_lifetime_days == 30
    assert s.session_reauth_window_minutes == 10
    assert s.fx_api_url.startswith("https://")


def test_env_prefix_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BUDGET_BASE_CURRENCY", "eur")
    monkeypatch.setenv("BUDGET_DISPLAY_TIMEZONE", "UTC")
    monkeypatch.setenv("BUDGET_COOKIE_SECRET", "x")
    monkeypatch.setenv("BUDGET_WEBAUTHN_RP_ID", "budget.example.eu")
    monkeypatch.setenv("BUDGET_WEBAUTHN_ORIGIN", "https://budget.example.eu")
    s = Settings(_env_file=None)
    assert s.base_currency == "EUR"
    assert s.display_timezone == "UTC"


def test_rejects_public_bind(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BUDGET_BIND_HOST", "0.0.0.0")  # noqa: S104 — asserting rejection
    monkeypatch.setenv("BUDGET_COOKIE_SECRET", "x")
    monkeypatch.setenv("BUDGET_WEBAUTHN_RP_ID", "budget.example.eu")
    monkeypatch.setenv("BUDGET_WEBAUTHN_ORIGIN", "https://budget.example.eu")
    with pytest.raises(ValueError, match="loopback"):
        Settings(_env_file=None)


def test_rejects_bad_currency(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BUDGET_BASE_CURRENCY", "US1")
    monkeypatch.setenv("BUDGET_COOKIE_SECRET", "x")
    monkeypatch.setenv("BUDGET_WEBAUTHN_RP_ID", "budget.example.eu")
    monkeypatch.setenv("BUDGET_WEBAUTHN_ORIGIN", "https://budget.example.eu")
    with pytest.raises(ValueError, match="ISO 4217"):
        Settings(_env_file=None)


def test_rejects_unknown_timezone(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BUDGET_DISPLAY_TIMEZONE", "Mars/Olympus")
    monkeypatch.setenv("BUDGET_COOKIE_SECRET", "x")
    monkeypatch.setenv("BUDGET_WEBAUTHN_RP_ID", "budget.example.eu")
    monkeypatch.setenv("BUDGET_WEBAUTHN_ORIGIN", "https://budget.example.eu")
    with pytest.raises(ValueError, match="unknown timezone"):
        Settings(_env_file=None)


def test_get_settings_is_cached() -> None:
    assert get_settings() is get_settings()


def test_trusted_hosts_csv(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BUDGET_TRUSTED_HOSTS", "budget.example.com, api.example.com ,")
    monkeypatch.setenv("BUDGET_COOKIE_SECRET", "x")
    monkeypatch.setenv("BUDGET_WEBAUTHN_RP_ID", "budget.example.eu")
    monkeypatch.setenv("BUDGET_WEBAUTHN_ORIGIN", "https://budget.example.eu")
    s = Settings(_env_file=None)
    assert s.trusted_hosts == ("budget.example.com", "api.example.com")


def test_trusted_hosts_empty_default() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        s = Settings(_env_file=None)
    assert s.trusted_hosts == ()


def test_cookie_secret_required_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BUDGET_ENV", "production")
    with pytest.raises(ValueError, match="cookie_secret is required in production"):
        Settings(_env_file=None)


def test_cookie_secret_dev_fallback_warns(
    monkeypatch: pytest.MonkeyPatch,
    recwarn: pytest.WarningsRecorder,
) -> None:
    monkeypatch.setenv("BUDGET_ENV", "dev")
    s = Settings(_env_file=None)
    assert s.resolve().cookie_secret  # populated by the dev fallback
    assert any("cookie_secret" in str(w.message) for w in recwarn.list)


def test_cookie_secret_test_env_also_falls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BUDGET_ENV", "test")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        s = Settings(_env_file=None)
    assert s.env == "test"
    assert s.resolve().cookie_secret


def test_session_lifetime_bounds(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BUDGET_COOKIE_SECRET", "x")
    monkeypatch.setenv("BUDGET_WEBAUTHN_RP_ID", "budget.example.eu")
    monkeypatch.setenv("BUDGET_WEBAUTHN_ORIGIN", "https://budget.example.eu")
    monkeypatch.setenv("BUDGET_SESSION_LIFETIME_DAYS", "0")
    with pytest.raises(ValueError, match="greater than or equal to 1"):
        Settings(_env_file=None)
    monkeypatch.setenv("BUDGET_SESSION_LIFETIME_DAYS", "91")
    with pytest.raises(ValueError, match="less than or equal to 90"):
        Settings(_env_file=None)


def test_production_default_db_path(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("BUDGET_DATABASE_URL")  # T-Q231 session fixture sets it
    monkeypatch.setenv("BUDGET_ENV", "production")
    monkeypatch.setenv("BUDGET_COOKIE_SECRET", "x")
    monkeypatch.setenv("BUDGET_WEBAUTHN_RP_ID", "budget.example.eu")
    monkeypatch.setenv("BUDGET_WEBAUTHN_ORIGIN", "https://budget.example.eu")
    s = Settings(_env_file=None)
    assert s.resolve().database_url == "sqlite:////data/budget.db"


def test_production_db_override_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BUDGET_ENV", "production")
    monkeypatch.setenv("BUDGET_COOKIE_SECRET", "x")
    monkeypatch.setenv("BUDGET_WEBAUTHN_RP_ID", "budget.example.eu")
    monkeypatch.setenv("BUDGET_WEBAUTHN_ORIGIN", "https://budget.example.eu")
    monkeypatch.setenv("BUDGET_DATABASE_URL", "sqlite:////srv/custom.db")
    s = Settings(_env_file=None)
    assert s.resolve().database_url == "sqlite:////srv/custom.db"


def _prod_env(monkeypatch: pytest.MonkeyPatch, **extra: str) -> None:
    monkeypatch.setenv("BUDGET_ENV", "production")
    monkeypatch.setenv("BUDGET_COOKIE_SECRET", "x" * 32)
    for key, value in extra.items():
        monkeypatch.setenv(f"BUDGET_{key.upper()}", value)


def test_webauthn_localhost_rejected_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    _prod_env(monkeypatch)
    with pytest.raises(ValueError, match="webauthn_rp_id must not be 'localhost'"):
        Settings(_env_file=None)


def test_webauthn_origin_mismatch_rejected_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    _prod_env(monkeypatch, webauthn_rp_id="budget.example.eu")
    with pytest.raises(ValueError, match=r"webauthn_origin must be 'https://budget\.example\.eu'"):
        Settings(_env_file=None)


def test_webauthn_http_origin_rejected_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    _prod_env(
        monkeypatch,
        webauthn_rp_id="budget.example.eu",
        webauthn_origin="http://budget.example.eu",
    )
    with pytest.raises(ValueError, match="webauthn_origin must be"):
        Settings(_env_file=None)


def test_webauthn_valid_pair_accepted_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    _prod_env(
        monkeypatch,
        webauthn_rp_id="budget.example.eu",
        webauthn_origin="https://budget.example.eu",
    )
    s = Settings(_env_file=None)
    assert s.webauthn_rp_id == "budget.example.eu"


def test_webauthn_localhost_defaults_fine_outside_production() -> None:
    s = Settings(_env_file=None)
    assert s.webauthn_rp_id == "localhost"


def test_bcrypt_rounds_floor_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config_module, "PRODUCTION_MIN_BCRYPT_ROUNDS", 12)
    monkeypatch.setenv("BUDGET_ENV", "production")
    monkeypatch.setenv("BUDGET_COOKIE_SECRET", "x" * 32)
    monkeypatch.setenv("BUDGET_BCRYPT_ROUNDS", "4")
    with pytest.raises(ValueError, match="bcrypt_rounds must be >= 12"):
        Settings(_env_file=None)


def test_host_health_defaults_adr_0174() -> None:
    s = Settings(_env_file=None)
    assert s.host_health_enabled is None
    assert s.host_disk_path == "/data"
    assert (s.host_disk_warn_pct, s.host_disk_crit_pct) == (75.0, 90.0)
    assert (s.host_mem_avail_warn_pct, s.host_mem_avail_crit_pct) == (15.0, 5.0)
    assert (s.host_load_warn_ratio, s.host_load_crit_ratio) == (1.5, 3.0)


def test_host_health_active_derives_from_env_and_override() -> None:
    assert Settings(_env_file=None, env="test").host_health_active() is False
    prod = Settings(
        _env_file=None,
        env="production",
        cookie_secret="x" * 32,
        webauthn_rp_id="example.org",
        webauthn_origin="https://example.org",
    )
    assert prod.host_health_active() is True
    assert Settings(_env_file=None, env="test", host_health_enabled=True).host_health_active()
    assert not Settings(_env_file=None, env="test", host_health_enabled=False).host_health_active()


def test_host_health_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BUDGET_HOST_HEALTH_ENABLED", "true")
    monkeypatch.setenv("BUDGET_HOST_DISK_WARN_PCT", "70")
    monkeypatch.setenv("BUDGET_HOST_DISK_PATH", "/srv")
    s = Settings(_env_file=None)
    assert s.host_health_enabled is True
    assert s.host_disk_warn_pct == 70.0
    assert s.host_disk_path == "/srv"


@pytest.mark.parametrize(
    "bad",
    [
        {"host_disk_warn_pct": 90.0},
        {"host_disk_warn_pct": 95.0},
        {"host_mem_avail_warn_pct": 5.0},
        {"host_mem_avail_warn_pct": 2.0},
        {"host_load_warn_ratio": 3.0},
        {"host_load_warn_ratio": 4.0},
    ],
)
def test_host_health_warn_must_be_less_strict_than_crit(bad: dict[str, float]) -> None:
    with pytest.raises(ValueError, match="less strict"):
        Settings(_env_file=None, **bad)  # type: ignore[arg-type]  # test: float dict into typed kwargs


_MAIL_FULL: dict[str, object] = {
    "invite_email_enabled": True,
    "mail_tem_secret_key": "k",
    "mail_tem_project_id": "p",
    "mail_from": "noreply@rising-dough.eu",
}


def test_mail_settings_read_the_documented_env_names(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BUDGET_INVITE_EMAIL_ENABLED", "true")
    monkeypatch.setenv("BUDGET_MAIL_TEM_SECRET_KEY", "the-key")
    monkeypatch.setenv("BUDGET_MAIL_TEM_PROJECT_ID", "proj-9")
    monkeypatch.setenv("BUDGET_MAIL_FROM", "noreply@rising-dough.eu")
    s = Settings(_env_file=None)
    assert s.invite_email_enabled is True
    assert s.mail_tem_secret_key is not None
    assert s.mail_tem_secret_key.get_secret_value() == "the-key"
    assert s.mail_tem_project_id == "proj-9"
    assert s.mail_from == "noreply@rising-dough.eu"
    assert "the-key" not in repr(s)


def test_mail_settings_optional_when_switch_off() -> None:
    s = Settings(_env_file=None)
    assert s.invite_email_enabled is False
    assert s.mail_tem_secret_key is None


@pytest.mark.parametrize("missing", ["mail_tem_secret_key", "mail_tem_project_id", "mail_from"])
def test_invite_email_enabled_requires_every_mail_setting(missing: str) -> None:
    Settings(_env_file=None, **_MAIL_FULL)  # type: ignore[arg-type]  # test: dict into typed kwargs
    values = {**_MAIL_FULL, missing: ""}
    with pytest.raises(ValueError, match="is not set"):
        Settings(_env_file=None, **values)  # type: ignore[arg-type]  # test: dict into typed kwargs


def test_app_version_defaults_to_dev_and_reads_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("BUDGET_APP_VERSION", raising=False)
    tpl = '<meta name="app-version" content="{{ app_version }}">'
    assert Settings(_env_file=None).app_version == "dev"
    env = build_jinja_env(Settings(_env_file=None))
    assert env.from_string(tpl).render() == '<meta name="app-version" content="dev">'
    monkeypatch.setenv("BUDGET_APP_VERSION", "v9.9.9")
    env = build_jinja_env(Settings(_env_file=None))
    assert env.from_string(tpl).render() == '<meta name="app-version" content="v9.9.9">'
