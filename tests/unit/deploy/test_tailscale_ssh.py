"""Static assertions for T-D67 / ADR-0094: SSH only over Tailscale. No network."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
COMPUTE_MAIN = ROOT / "terraform" / "modules" / "compute" / "main.tf"
BOOTSTRAP = ROOT / "terraform" / "cloud-init" / "bootstrap.yaml.tpl"
ROOT_MAIN = ROOT / "terraform" / "main.tf"
WORKFLOWS = ROOT / ".github" / "workflows"
# ADR-0111: deploy and rollback no longer SSH into hosts; only the restore drill does.
SSH_WORKFLOWS = ("restore-drill.yml",)
TAILSCALE_ACTION = re.compile(r"uses:\s*tailscale/github-action@[0-9a-f]{40}\b")
# T-CS32a: the workflows join the tailnet through the drill-ssh composite, which wraps the
# one pinned tailscale step (tailnet-join).
DRILL_SSH_USE = re.compile(r"uses:\s*\./\.github/actions/drill-ssh\b")
ACTIONS = ROOT / ".github" / "actions"
SSH_CALL = re.compile(r"^\s*(?:result=\"\$\()?\s*ssh\s|\btimeout \d+ ssh\s", re.MULTILINE)


def _inbound_rules(tf: str) -> list[dict[str, str]]:
    rules: list[dict[str, str]] = []
    for block in re.findall(r"inbound_rule\s*\{(.*?)\n\s*\}", tf, flags=re.DOTALL):
        rules.append(dict(re.findall(r"(\w+)\s*=\s*\"?([\w.]+)\"?", block)))
    return rules


def test_security_group_has_no_port_22_rule() -> None:
    tf = COMPUTE_MAIN.read_text()

    # The only port-22 rule is the drill-only break-glass dynamic block (T-D81).
    assert len(re.findall(r"port\s*=\s*22\b", tf)) == 1
    assert "for_each = toset(var.break_glass_ssh_cidrs)" in tf
    assert all(rule.get("port") != "22" for rule in _inbound_rules(tf))


def test_security_group_keeps_web_ports_and_default_drop() -> None:
    tf = COMPUTE_MAIN.read_text()
    # ADR-0101: the web rules are a dynamic block (empty on the tailnet-only drill).
    rules = set(re.findall(r'\{ protocol = "(\w+)", port = (\d+) \}', tf))

    assert rules == {("TCP", "80"), ("TCP", "443"), ("UDP", "443")}
    assert 'inbound_default_policy  = "drop"' in tf


def test_cloud_init_joins_tailnet_with_tag_and_cleans_key() -> None:
    tpl = BOOTSTRAP.read_text()

    assert "pkgs.tailscale.com/stable/ubuntu/noble" in tpl
    assert "tailscale up" in tpl
    assert "--advertise-tags=${tailscale_tag}" in tpl
    assert "--hostname=${tailscale_hostname}" in tpl
    assert "--auth-key=file:/run/tailscale-authkey" in tpl
    assert "rm -f /run/tailscale-authkey" in tpl
    assert "--ssh" not in tpl  # no Tailscale SSH; normal sshd stays


def test_ufw_allows_ssh_only_on_tailscale_interface() -> None:
    tpl = BOOTSTRAP.read_text()

    rule = "ufw allow in on tailscale0 to any port 22 proto tcp"
    assert rule in tpl
    assert "ufw allow 22/tcp" not in tpl
    assert tpl.index(rule) < tpl.index("ufw --force enable")
    assert "ufw allow 80/tcp" in tpl
    assert "ufw allow 443/tcp" in tpl


def test_auth_key_is_single_use_tagged_and_drill_ephemeral() -> None:
    tf = ROOT_MAIN.read_text()
    block = re.search(r'resource "tailscale_tailnet_key" "vm" \{(.*?)\n\}', tf, flags=re.DOTALL)

    assert block is not None
    body = block.group(1)
    assert "reusable      = false" in body
    assert "preauthorized = true" in body
    assert 'ephemeral     = var.env == "drill"' in body
    assert "tags          = [local.tailscale_tag]" in body


@pytest.mark.parametrize("name", SSH_WORKFLOWS)
def test_workflow_joins_tailnet_before_first_ssh(name: str) -> None:
    text = (WORKFLOWS / name).read_text()
    action = DRILL_SSH_USE.search(text)
    first_ssh = SSH_CALL.search(text)

    assert action is not None, "drill-ssh step missing"
    assert first_ssh is not None
    assert action.start() < first_ssh.start()
    assert "secrets.TS_OAUTH_CLIENT_ID" in text
    assert "secrets.TS_OAUTH_SECRET" in text
    join = (ACTIONS / "tailnet-join" / "action.yml").read_text()
    assert TAILSCALE_ACTION.search(join) is not None, "pinned tailscale/github-action step missing"
    assert "tags: tag:ci" in join
    ssh_action = (ACTIONS / "drill-ssh" / "action.yml").read_text()
    assert "uses: ./.github/actions/tailnet-join" in ssh_action


def test_restore_drill_waits_for_tailnet_host_and_passes_oauth_vars() -> None:
    text = (WORKFLOWS / "restore-drill.yml").read_text()

    assert "DRILL_SSH_HOST: budget-planner-drill-${{ github.run_id }}" in text
    # T-D133: Terraform inputs (incl. the OAuth client) come from scripts/ci/tf_env.py.
    assert "uses: ./.github/workflows/terraform.yml" in text
    assert "tailscale_oauth_client_id" in (ROOT / "scripts/ci/tf_env.py").read_text()
    wait = text.index("- name: Join the tailnet and wait for operator SSH")
    assert wait < text.index("Trigger restore on drill host")
    ssh = (ACTIONS / "drill-ssh" / "action.yml").read_text()
    assert "never answered on port 22 over the tailnet" in ssh
    assert 'operator@"${DRILL_HOST}"' not in text  # SSH never targets the public name


def test_restore_drill_verifies_operator_ssh_login_before_restore() -> None:
    text = (WORKFLOWS / "restore-drill.yml").read_text()
    login = text.index("- name: Print SSH key fingerprints")
    restore = text.index("- name: Trigger restore on drill host")
    assert text.index("- name: Join the tailnet and wait for operator SSH") < login < restore
    assert "ssh-keygen -lf -" in text
    assert "ssh-add -l" in text


def test_restore_drill_failure_issue_creates_its_labels() -> None:
    text = (WORKFLOWS / "restore-drill.yml").read_text()
    for label in ("restore-drill", "incident"):
        create = text.index(f"gh label create {label} ")
        assert create < text.index("gh issue create")


def test_restore_waits_for_host_agent_status_before_restore() -> None:
    """Readiness review: no restore while the host agent may still be converging or in back-off."""
    text = (WORKFLOWS / "restore-drill.yml").read_text()
    wait = text.index("- name: Wait for host agent status ok")
    restore = text.index("- name: Trigger restore on drill host")

    assert text.index("- name: Print SSH key fingerprints") < wait < restore
    step = text[wait:restore]
    assert "uses: ./.github/actions/drill-ready" in step
    assert 'agent-timeout: "600"' in step
    ready = (ACTIONS / "drill-ready" / "action.yml").read_text()
    assert "scripts/ci/host_release.py wait" in ready
    assert "/.well-known/bp-deploy-status.json" in ready
    assert "needs.apply.outputs.host_config_generation" in step
    assert "needs.apply.outputs.host_image_ref" in step
    assert "timeout-minutes:" in step


def test_restore_drill_ready_check_matches_the_app_contract() -> None:
    """/ready answers {"status": "ready", "db": "ok"} (health.py), never status "ok"."""
    text = (WORKFLOWS / "restore-drill.yml").read_text()
    step = text[text.index("- name: Verify /ready") : text.index("- name: Verify PRAGMA")]

    assert 'test "${status}" = "ready"' in step
    assert 'test "${db}" = "ok"' in step
    assert 'test "${status}" = "ok"' not in step
    health = (ROOT / "src/budget_planner/web/routers/health.py").read_text()
    assert 'content={"status": "ready", "db": "ok"}' in health
