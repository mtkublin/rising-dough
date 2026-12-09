# ADR-0174: A Host Resource Health Path for the External Monitor

- **Status**: Accepted (monitors added 2026-12-07, #399)
- **Date**: 2026-12-03
- **Relates to**: ADR-0032, ADR-0033 §5, ADR-0111, ADR-0118, ADR-0119, ADR-0146
- **Task**: T-PR10

## Context

The v3.3.0 release (2026-11-28) first rolled back because the prod root filesystem was at 95%: old app images had piled up and nobody was told (the post-v3.3.0 handoff, "What went wrong"). The operator wants monitoring of disk, memory and CPU with alerts at thresholds.

The only alerting today is UptimeRobot (free plan) on public paths: `/health`, `/health/replication` (ADR-0119) and `/health/fx` (ADR-0146). It sees only a non-2xx status.

Facts used for the decision (checked 2026-12-03 in the Scaleway docs repo `scaleway/docs-content` and the `scaleway-vmagent` 1.1.1 source from the Scaleway Launchpad PPA):

- Scaleway Cockpit has CPU Instance metrics for free ("CPU Instances: metrics integrated"; Scaleway data is free within 31 days of retention).
- Memory in Cockpit needs `scaleway-vmagent` running in the guest. The agent's varlink interface has `Memory()` (memory and swap) and GPU calls only. **It reports no filesystem usage.** The hypervisor cannot see how full the guest filesystem is.
- Disk usage in Cockpit therefore needs node_exporter plus an agent (Alloy) pushing custom metrics. The ingestion cost is negligible, but it is one more resident agent on a 1 GB `STARDUST1-S` (ADR-0118), and a second alerting stack beside UptimeRobot.
- In the app container, `/data` is a bind mount of the host's `/data`, which sits on the 10 GB root filesystem (`l_ssd`, ADR-0118). Docker images live on the same filesystem. `statvfs("/data")` therefore measures the filesystem that filled up.
- Docker does not namespace `/proc/loadavg` or `/proc/meminfo` (no lxcfs on the host), and the app has no `cpuset`. Inside the container they show host-wide values, and `os.cpu_count()` shows the host vCPUs. To be confirmed on a drill (Consequences).

## Decision

1. **Same pattern as ADR-0119 and ADR-0146.** Two new public paths, `GET`/`HEAD`, no auth (added to the auth and must-change-password exempt sets), no DB access:
   - `/health/host` answers 503 when any check is at or past its **critical** threshold.
   - `/health/host/warning` answers 503 when any check is at or past its **warning** threshold.
   Two UptimeRobot monitors (5 min, "up" = HTTP 2xx, same alert contact as `/health`) give the two alert levels.
2. **Checks and default thresholds** (settings, env-overridable):

   | Check | Measure | Warning | Critical | Settings |
   |---|---|---|---|---|
   | `disk` | used share of `statvfs(BUDGET_HOST_DISK_PATH)` (default `/data`), `1 - f_bavail / f_blocks` | 80% | 90% | `host_disk_warn_pct`, `host_disk_crit_pct` |
   | `memory` | `MemAvailable / MemTotal` from `/proc/meminfo` | below 15% | below 5% | `host_mem_avail_warn_pct`, `host_mem_avail_crit_pct` |
   | `load` | 15-minute load average (`/proc/loadavg` field 3) divided by `os.cpu_count()` | above 1.5 | above 3.0 | `host_load_warn_ratio`, `host_load_crit_ratio` |

   The 15-minute load is used instead of CPU percent: a 5-minute poll of instantaneous CPU flaps, and a sustained load says the box is saturated. Settings validate `warn < crit` (or `warn > crit` for memory) and sane ranges.
3. **Code shape.** Reading the host is an effect, so it lives in an adapter, `adapters/host_stats.py` (`read_host_stats(disk_path) -> HostStats`, a frozen dataclass of raw numbers). The decision is a pure function in `services/host_health.py` (`evaluate(stats, thresholds, level) -> HostHealth`), unit-tested with fixed numbers. The router in `web/routers/health.py` only wires them. Any read error (missing `/proc` file, unparsable line, `statvfs` failure) is fail closed: 503 with status `unreadable`, logged.
4. **Body.** `{"status": "ok" | "degraded" | "unreadable" | "disabled", "level": "warning" | "critical", "failed": ["disk", ...], "checked_at": "<UTC ISO>"}`. **No measured values, sizes or thresholds** in the body: the path is public, and the status code plus the failing check names are enough for the alert. Values go to the log line (`host_health_degraded`) on 503.
5. **Enabled switch.** `BUDGET_HOST_HEALTH_ENABLED`, default on when `Settings.env == "production"`, off otherwise. Off answers 200 `disabled`, so dev, test and CI never alert. The drill runs with `env=production`, so the drill exercises the path.
6. **Wiring.** No Terraform change is needed for the defaults (the `/data` mount exists). No new container, no new host unit, no change to the host agent.
7. **Operator step (not done by an agent).** Add the two UptimeRobot monitors after the release that ships the path: `https://budget.rising-dough.eu/health/host` and `https://budget.rising-dough.eu/health/host/warning`, plain HTTP(s) status-code monitors, HEAD, 5 min.

## Consequences

- A filling disk alerts at 80% and 90%, instead of being found by a failed release. On the 10 GB disk that is 2 GB and 1 GB free. ADR item A2 (the agent refuses to pull under ~1.5 GB) sits between the two levels on purpose: the warning comes before a release can fail.
- No history or graphs. If the operator later wants them, Cockpit's free CPU metrics and `scaleway-vmagent` memory metrics can be added without changing this path. Disk graphs would still need custom metrics.
- Memory can briefly dip under 5% during a release (image pull, two app containers). UptimeRobot's free plan alerts after one failed check, so a dip that coincides with a poll can alert once. Accepted; revisit (for example a 2-sample rule in the app) if it happens.
- Checks reach the host-wide values only while Docker leaves `/proc/meminfo` and `/proc/loadavg` un-namespaced and the app has no `cpuset`. **Verified on the first drill**: the drill compares the path's logged values with `free`, `uptime` and `df` on the host (host diagnostics, handoff item A5) or with the probe log. If a future host adds lxcfs or CPU limits, the memory and load checks then measure the container; this ADR must be amended.
- The two new paths add two unauthenticated routes. They do no DB access and read three small files, so they are as cheap as `/health/replication`.

## Alternatives rejected

- **Scaleway Cockpit only.** No disk usage without a custom-metrics agent (Context). Splits alerting across two systems.
- **node_exporter + Alloy pushing to Cockpit.** Full metrics and graphs, but one more resident agent on a 1 GB box and a second alerting stack. Revisit if graphs become a need.
- **One path with `?level=`**: two paths give two clearly named UptimeRobot monitors and need no query parsing on a public route.
- **Measured values in the body**: leaks host sizing on a public route for no alerting gain.

## Amendment 2026-12-09 (T-MT49, #544): disk numbers corrected, warning 75%

The Consequences above assume a 10 GB disk. The prod root volume is 8.0 GB usable (`/data` is on it). At the old 80% warning that leaves about 1.6 GB free, barely above the 1.5 GiB the agent needs before it pulls an image (`MIN_FREE_BYTES_BEFORE_PULL` in `bp_agent.py`), so a release could fail right after the first alert. The default `host_disk_warn_pct` is now **75** (about 2.0 GB free); `host_disk_crit_pct` stays 90. The host agent also caps the journal at 50 MB and runs `apt-get clean` and `apt-get autoremove --purge` (T-MT35, T-MT49). Resize trigger: `reference/runbooks/scaling.md`. The measured after-release numbers are tracked in #545.
