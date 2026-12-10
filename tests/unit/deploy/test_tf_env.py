"""T-D133: `scripts/ci/tf_env.py` is the one source of the TF_VAR_* mapping. No network."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("tf_env", ROOT / "scripts/ci/tf_env.py")
assert _spec is not None and _spec.loader is not None
tf_env = importlib.util.module_from_spec(_spec)
sys.modules["tf_env"] = tf_env
_spec.loader.exec_module(tf_env)

SECRETS = {
    "SCW_DEFAULT_PROJECT_ID": "proj",
    "OPERATOR_SSH_PUBKEY": "ssh-ed25519 AAAA op",
    "PROD_REPLICA_RO_ACCESS_KEY": "ro-id",
    "PROD_REPLICA_RO_SECRET_KEY": "ro-secret",  # pragma: allowlist secret
    "RESTORE_READER_APPLICATION_ID": "reader",
    "BUCKET_ADMIN_PRINCIPALS": '["a"]',
    "LITESTREAM_AGE_IDENTITY": "line1\nline2",
    "LITESTREAM_AGE_RECIPIENT": "age1recipient",
}
VARS = {"CI_SSH_PUBKEY": "ssh-ed25519 AAAA ci", "TAILNET_DNS_NAME": "tail1.ts.net"}


def _build(env: str, *, restore_source: bool = False) -> dict[str, str]:
    out: dict[str, str] = tf_env.build_env(
        env, SECRETS, VARS, owner="owner", run_id="99", restore_source=restore_source
    )
    return out


def test_drill_gets_drill_only_inputs() -> None:
    out = _build("drill")

    assert out["TF_VAR_env"] == "drill"
    assert out["TF_VAR_github_owner"] == "owner"
    assert out["TF_VAR_ci_ssh_pubkey"] == "ssh-ed25519 AAAA ci"  # T-D137
    assert out["TF_VAR_tailnet_dns_name"] == "tail1.ts.net"
    assert out["TF_VAR_drill_run_id"] == "99"  # T-D139
    assert out["TF_VAR_restore_reader_application_id"] == ""


def test_prod_replica_read_key_only_with_restore_source() -> None:
    """ADR-0132 / H4-03: an explore drill gets no prod read key; the restore drill apply does."""
    explore = _build("drill")
    restore = _build("drill", restore_source=True)

    assert explore["TF_VAR_scw_access_key_restore"] == ""
    assert explore["TF_VAR_scw_secret_key_restore"] == ""
    assert restore["TF_VAR_scw_access_key_restore"] == "ro-id"
    assert restore["TF_VAR_scw_secret_key_restore"] == SECRETS["PROD_REPLICA_RO_SECRET_KEY"]
    assert _build("prod", restore_source=True)["TF_VAR_scw_access_key_restore"] == ""


def test_drill_reads_no_age_secret_unless_restore_source() -> None:
    """ADR-0135: the drill generates its own key pair; no age value reaches an explore drill."""
    explore = _build("drill")
    restore = _build("drill", restore_source=True)

    for out in (explore, restore):
        assert out["TF_VAR_litestream_age_identity"] == ""
        assert out["TF_VAR_litestream_age_recipient"] == ""
    assert explore["TF_VAR_restore_source_age_identity"] == ""
    assert restore["TF_VAR_restore_source_age_identity"] == "line1\nline2"


def test_prod_keeps_its_own_age_pair_and_no_restore_source() -> None:
    out = _build("prod")
    restore_flag = _build("prod", restore_source=True)

    assert out["TF_VAR_litestream_age_identity"] == "line1\nline2"
    assert out["TF_VAR_litestream_age_recipient"] == "age1recipient"
    assert out["TF_VAR_restore_source_age_identity"] == ""
    assert restore_flag["TF_VAR_restore_source_age_identity"] == ""


def test_prod_never_gets_drill_only_inputs() -> None:
    out = _build("prod")

    assert out["TF_VAR_env"] == "prod"
    for name in (
        "ci_ssh_pubkey",
        "tailnet_dns_name",
        "drill_run_id",
        "scw_access_key_restore",
        "scw_secret_key_restore",
    ):
        assert out[f"TF_VAR_{name}"] == "", name
    assert out["TF_VAR_restore_reader_application_id"] == "reader"


def test_optional_inputs_fall_back_to_defaults() -> None:
    out = _build("prod")

    assert out["TF_VAR_managed_dns_zone"] == "false"
    assert out["TF_VAR_bucket_readonly_principals"] == "[]"
    assert out["TF_VAR_bucket_admin_principals"] == '["a"]'


def test_managed_dns_zone_is_read_from_variables_not_secrets() -> None:
    """T-D159: a secret `true` masks every `true` in CI logs and drops job outputs."""
    from_var = tf_env.build_env(
        "prod", SECRETS, {**VARS, "MANAGED_DNS_ZONE": "true"}, owner="o", run_id="1"
    )
    from_secret = tf_env.build_env(
        "prod", {**SECRETS, "MANAGED_DNS_ZONE": "true"}, VARS, owner="o", run_id="1"
    )

    assert from_var["TF_VAR_managed_dns_zone"] == "true"
    assert from_secret["TF_VAR_managed_dns_zone"] == "false"
    assert _build("drill")["TF_VAR_managed_dns_zone"] == "false"


def test_boolean_inputs_are_never_secrets() -> None:
    """T-D159 / ADR-0093 amendment: common tokens as secret values break CI output."""
    offenders = [
        e.name for e in tf_env.ENTRIES if e.default in ("true", "false") and e.source == "secret"
    ]

    assert offenders == []


def test_unknown_env_is_refused() -> None:
    with pytest.raises(tf_env.EnvError, match="drill or prod"):
        tf_env.build_env("staging", {}, {}, owner="o", run_id="1")


def test_github_env_uses_heredoc_for_multiline_values() -> None:
    text = tf_env.format_github_env({"TF_VAR_a": "x", "TF_VAR_b": "l1\nl2"})
    lines = text.splitlines()

    assert lines[0] == "TF_VAR_a=x"
    delimiter = lines[1].split("<<")[1]
    assert lines[2:5] == ["l1", "l2", delimiter]


def test_main_appends_to_github_env(tmp_path: Path) -> None:
    target = tmp_path / "env"
    environ = {
        "SECRETS_JSON": json.dumps(SECRETS),
        "VARS_JSON": json.dumps(VARS),
        "GITHUB_REPOSITORY_OWNER": "owner",
        "GITHUB_RUN_ID": "99",
        "GITHUB_ENV": str(target),
    }

    assert tf_env.main(["--env", "drill"], environ) == 0
    written = target.read_text()
    assert "TF_VAR_drill_run_id=99\n" in written
    assert "TF_VAR_litestream_age_identity=\n" in written  # drill: no age secret (ADR-0135)


def test_main_rejects_bad_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    environ = {"SECRETS_JSON": "[]", "GITHUB_ENV": str(tmp_path / "env")}

    assert tf_env.main(["--env", "prod"], environ) == 1
    assert "JSON object" in capsys.readouterr().err


def test_terraform_jobs_export_inputs_through_the_action_before_use() -> None:
    apply_wf = yaml.safe_load((ROOT / ".github/workflows/terraform.yml").read_text())
    pr_wf = yaml.safe_load((ROOT / ".github/workflows/terraform-pr.yml").read_text())
    for job_id, wf in (("plan", pr_wf), ("apply", apply_wf)):
        steps = wf["jobs"][job_id]["steps"]
        names = [s.get("uses", "") for s in steps]
        action = names.index("./.github/actions/terraform-env")
        check = next(i for i, s in enumerate(steps) if "check_tf_vars.py" in s.get("run", ""))
        assert names.index("actions/checkout@" + names[0].split("@")[1]) < action < check
        assert steps[action]["with"]["secrets-json"] == "${{ toJSON(secrets) }}"
        assert not any(
            k.startswith("TF_VAR_") and k != "TF_VAR_app_image_ref"
            for k in wf["jobs"][job_id]["env"]
            # Workflow inputs, not secrets (T-D90; ADR-0127 §7 rehearsal knobs).
            if not k.endswith(("_expires_at", "_upload", "_root_volume_type", "_allow_empty_db"))
        )


def _build_prod(*, plan_only: bool, secrets: dict[str, str] | None = None) -> dict[str, str]:
    out: dict[str, str] = tf_env.build_env(
        "prod", secrets or SECRETS, VARS, owner="o", run_id="1", plan_only=plan_only
    )
    return out


def test_prod_plan_only_uses_placeholder_tailscale_credentials() -> None:
    """T-Q309: `prod-plan` holds no OAuth client; the plan still gets non-empty inputs."""
    out = _build_prod(plan_only=True)

    assert out["TF_VAR_tailscale_oauth_client_id"] == tf_env.PLAN_ONLY
    assert out["TF_VAR_tailscale_oauth_client_secret"] == tf_env.PLAN_ONLY


def test_plan_only_never_replaces_a_real_credential_outside_a_prod_plan() -> None:
    """Apply (no flag) and drill keep the value; an absent one stays empty so apply fails fast."""
    given = {**SECRETS, "TS_OAUTH_CLIENT_ID": "id-1", "TS_OAUTH_SECRET": "value-2"}
    key = "TF_VAR_tailscale_oauth_client_secret"

    apply_prod = _build_prod(plan_only=False, secrets=given)
    plan_drill = tf_env.build_env("drill", given, VARS, owner="o", run_id="1", plan_only=True)

    assert apply_prod["TF_VAR_tailscale_oauth_client_id"] == "id-1"
    assert plan_drill[key] != tf_env.PLAN_ONLY
    assert _build_prod(plan_only=False)[key] == ""


def test_only_the_prod_plan_passes_plan_only_and_skips_refresh() -> None:
    wf = yaml.safe_load((ROOT / ".github/workflows/terraform.yml").read_text())
    pr = yaml.safe_load((ROOT / ".github/workflows/terraform-pr.yml").read_text())
    plan_steps = pr["jobs"]["plan"]["steps"]
    env_step = next(s for s in plan_steps if s.get("uses") == "./.github/actions/terraform-env")
    plan_run = next(s for s in plan_steps if s.get("id") == "plan")["run"]
    apply_steps = wf["jobs"]["apply"]["steps"]
    apply_env = next(s for s in apply_steps if s.get("uses") == "./.github/actions/terraform-env")

    assert env_step["with"]["plan-only"] == "${{ matrix.env == 'prod' }}"
    assert "plan-only" not in apply_env["with"]
    assert '-refresh="${refresh}"' in plan_run
    assert "refresh=false" in plan_run


def test_mail_secret_key_is_prod_only_and_empty_in_a_prod_plan_without_it() -> None:
    """T-IE03 / ADR-0171: MAIL_SCW_SECRET_KEY reaches prod only; absent it stays empty."""
    tem = "tem-key"  # pragma: allowlist secret
    given = {**SECRETS, "MAIL_SCW_SECRET_KEY": tem}
    key = "TF_VAR_mail_secret_key"

    assert _build_prod(plan_only=False, secrets=given)[key] == tem
    assert _build_prod(plan_only=True)[key] == ""
    assert tf_env.build_env("drill", given, VARS, owner="o", run_id="1")[key] == ""


def test_feedback_secrets_are_prod_only_and_empty_in_a_prod_plan_without_them() -> None:
    """T-FB07: the PAT and marker key reach prod only; absent they stay empty."""
    given = {
        **SECRETS,
        "FEEDBACK_GITHUB_TOKEN": "pat",
        "FEEDBACK_MARKER_KEY": "mk",
    }  # pragma: allowlist secret

    prod = _build_prod(plan_only=False, secrets=given)
    drill = tf_env.build_env("drill", given, VARS, owner="o", run_id="1")
    plan = _build_prod(plan_only=True)

    assert (prod["TF_VAR_feedback_github_token"], prod["TF_VAR_feedback_marker_key"]) == (
        "pat",
        "mk",
    )
    assert (drill["TF_VAR_feedback_github_token"], drill["TF_VAR_feedback_marker_key"]) == ("", "")
    assert (plan["TF_VAR_feedback_github_token"], plan["TF_VAR_feedback_marker_key"]) == ("", "")


HASH = (
    "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"  # pragma: allowlist secret
)


def test_drill_with_hash_has_no_bootstrap_admin_and_takes_the_hash() -> None:
    """T-UR22 / ADR-0134 section 9: hash present -> admin_email empty, hash passed."""
    secrets = {**SECRETS, "ADMIN_EMAIL": "ops@example.com", "SETUP_TOKEN_HASH": "f" * 64}
    out = tf_env.build_env("drill", secrets, VARS, owner="o", run_id="1", drill_setup_digest=HASH)

    assert out["TF_VAR_admin_email"] == ""
    assert out["TF_VAR_setup_token_hash"] == HASH


def test_drill_without_hash_keeps_bootstrap_admin_and_setup_closed() -> None:
    """Fallback until the workflow patch lands, and for gate drills (smoke logs in)."""
    secrets = {**SECRETS, "ADMIN_EMAIL": "ops@example.com", "SETUP_TOKEN_HASH": "f" * 64}
    out = tf_env.build_env("drill", secrets, VARS, owner="o", run_id="1")

    assert out["TF_VAR_admin_email"] == "ops@example.com"
    assert out["TF_VAR_setup_token_hash"] == ""


def test_prod_keeps_admin_email_and_its_own_setup_hash() -> None:
    secrets = {**SECRETS, "ADMIN_EMAIL": "ops@example.com", "SETUP_TOKEN_HASH": "e" * 64}
    out = tf_env.build_env("prod", secrets, VARS, owner="o", run_id="1", drill_setup_digest=HASH)

    assert out["TF_VAR_admin_email"] == "ops@example.com"
    assert out["TF_VAR_setup_token_hash"] == "e" * 64


def test_malformed_drill_setup_hash_is_refused() -> None:
    with pytest.raises(tf_env.EnvError, match="sha256"):
        tf_env.build_env("drill", SECRETS, VARS, owner="o", run_id="1", drill_setup_digest="TOKEN")


def test_main_reads_the_drill_hash_from_the_process_env(tmp_path: Path) -> None:
    target = tmp_path / "github_env"
    env = {"GITHUB_ENV": str(target), "DRILL_SETUP_TOKEN_HASH": HASH, "GITHUB_RUN_ID": "5"}

    assert tf_env.main(["--env", "drill"], env) == 0
    lines = target.read_text().splitlines()
    assert f"TF_VAR_setup_token_hash={HASH}" in lines
    assert "TF_VAR_admin_email=" in lines
