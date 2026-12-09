"""Init-stage ordering guards for the cloud-init template (T-D87, ADR-0094)."""

from __future__ import annotations

import re
from pathlib import Path

BOOTSTRAP = (
    Path(__file__).resolve().parents[3] / "terraform" / "cloud-init" / "bootstrap.yaml.tpl"
).read_text()

SYSTEM_GROUPS = frozenset(
    [
        "operator",
        "adm",
        "sudo",
        "users",
        "staff",
        "games",
        "man",
        "mail",
        "news",
        "proxy",
        "backup",
        "list",
        "irc",
        "src",
        "shadow",
        "utmp",
        "video",
        "audio",
        "plugdev",
        "netdev",
        "lxd",
        "docker",
    ]
)


def _section(name: str) -> str:
    match = re.search(rf"^{name}:\n(.*?)(?=^\S)", BOOTSTRAP, re.S | re.M)
    assert match, name
    return match.group(1)


def _entries(section: str) -> list[str]:
    return [e for e in re.split(r"(?m)^  - ", section) if e.strip()]


def test_non_root_owned_write_files_are_deferred() -> None:
    entries = [e for e in _entries(_section("write_files")) if e.startswith("path:")]
    assert entries
    for entry in entries:
        owner = re.search(r"(?m)^    owner: (\S+)", entry)
        if owner and set(owner.group(1).split(":")) != {"root"}:
            assert re.search(r"(?m)^    defer: true$", entry), entry.splitlines()[0]


def test_app_files_are_agent_managed_not_cloud_init() -> None:
    # ADR-0111: compose, Caddy, Litestream and secrets files come from bp-config.
    assert not any("/etc/budget-planner/" in e for e in _entries(_section("write_files")))


def test_users_named_like_system_groups_avoid_group_collision() -> None:
    entries = [e for e in _entries(_section("users")) if e.startswith("name:")]
    assert entries
    for entry in entries:
        match = re.match(r"name: (\S+)", entry)
        assert match
        if match.group(1) in SYSTEM_GROUPS:
            assert "no_user_group: true" in entry or "primary_group:" in entry, match.group(1)


def test_journald_cap_dropin_is_rendered_and_applied_before_the_agent() -> None:
    # T-MT35: same content as bp_agent.JOURNALD_DROPIN_CONTENT; applied, then apt cache cleaned.
    entries = [e for e in _entries(_section("write_files")) if e.startswith("path:")]
    dropin = [e for e in entries if "/etc/systemd/journald.conf.d/50-bp-cap.conf" in e]
    assert len(dropin) == 1
    assert "    content: |\n      [Journal]\n      SystemMaxUse=50M\n" in dropin[0]
    runcmd = BOOTSTRAP[BOOTSTRAP.index("\nruncmd:") :]  # template %{ } lines break _section
    restart = runcmd.index("systemctl restart systemd-journald")
    clean = runcmd.index("- apt-get clean")
    assert restart < runcmd.index("systemctl start bp-converge.service")
    assert runcmd.index("apt-get install -y tailscale") < clean
    assert 'APT::Periodic::AutocleanInterval "7";' in BOOTSTRAP


def test_first_boot_dist_upgrade_is_skipped_for_the_drill_only() -> None:
    """T-MT31: the drill VM (tailnet_only) skips the dist-upgrade; prod keeps it."""
    assert 'package_upgrade: ${tailnet_only ? "false" : "true"}' in BOOTSTRAP
