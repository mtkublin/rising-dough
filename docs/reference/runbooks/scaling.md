# Scaling runbook: resize, spikes, monitoring

Moved out of ADR-0151 §7-§9 (ADR-0156 §7: procedures and thresholds live in `reference/`). Decision and order of scaling: [ADR-0151](../../adr/0151-capacity-and-scaling-strategy-per-distribution-stage.md) §2.

## Scaling the box up and down

- On prod's local SSD ([ADR-0118](../../adr/historical/0118-local-ssd-root-volume.md)) a resize is most likely a new instance plus a Litestream restore: minutes of downtime per resize. The STARDUST1-S quota is one per organisation, so the bigger box comes from another family (PLAY2/PRO2); check that quota ahead of need.
- A runbook for scale-up and scale-down is rehearsed on a drill until it is routine (T-SC10). Evaluate moving the root volume to block storage (SBS) so a resize becomes stop, change type, start (T-SC11).

## Stage 3 spikes: pre-scale, keep the first hit static, queue only as a last resort

- **Marketing spikes are mostly predictable.** A campaign has a date: scale up before it and down once traffic settles (above). This is the primary answer.
- The landing and sign-up pages are served as static files by Caddy, so a spike hits static files, not Python.
- A **load-triggered registration queue** (existing sessions always served; new sign-ups above a latency or CPU threshold are captured and activated later) is a documented last resort, not planned work. The operator considers delaying registration a product cost to avoid.
- Autoscaling (stateless app nodes plus Postgres) is revisited only if stage 3 shows sustained growth rather than bursts.

## Monitoring additions

- **Host health heartbeat**: the host agent checks available memory (< ~15 %), disk use (> ~80 %), sustained CPU (> ~80 % for 10 min), CPU steal time and OOM kills, and pings an UptimeRobot heartbeat (push) monitor only while all are healthy. No new vendor; alerts land where the current three do. Sustained thresholds only: a single spike on one vCPU is normal. High steal with low usage means "move to a dedicated instance type", not "optimise the code".
- **Trends**: Scaleway Cockpit or node_exporter plus a free Grafana tier, for capacity planning (metrics carry no personal data).
- **Error tracking**: page 5xx and unhandled exceptions are alerted, since `/health` can be green while a page fails (Sentry or GlitchTip with PII scrubbing, or a log-based 5xx-rate alert; chosen in T-SC03).
- **Response-time alert** on the UptimeRobot `/health` monitor.
