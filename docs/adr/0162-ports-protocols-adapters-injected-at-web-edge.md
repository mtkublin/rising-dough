# ADR-0162: Ports Are Protocols in domain/ports.py; Adapters Are Injected at the Web Edge

- **Status**: Accepted
- **Date**: 2026-12-03
- **Relates to**: [ADR-0021](0021-functional-style-no-oop.md), [ADR-0145](historical/0145-nbp-table-a-daily-fx-refresh-in-app-task.md)

Retrospective: records the structure as it stands on 2026-12-03.

## Context

- `src/budget_planner/domain/ports.py` declares four `Protocol`s: `TokenSource`, `PasswordHasher`, `RateSource`, `MailSender` (plus the `MailMessage` DTO and `MailSendError`).
- Adapters live in `src/budget_planner/adapters/`: `entropy.py`, `bcrypt_hasher.py`, `fx/nbp.py`, `mail/noop.py`. `adapters/export/` holds only an `__init__.py`.
- `src/budget_planner/web/deps.py:45-52` builds the adapters (`get_token_source`, `get_password_hasher`); `web/fx_refresh_task.py:25` takes a `RateSource` opener.
- Earlier ADRs decided the purity rule and individual ports; none stated which effects get a port.

## Decision

1. An effect gets a port when it is non-deterministic or leaves the process: entropy, password hashing, network FX rates, outbound mail. The clock is not a port; it is `budget_planner.clock`.
2. A port is a `typing.Protocol` in `domain/ports.py`. Domain and services import the Protocol only, never an adapter.
3. Adapters live in `adapters/<concern>/`, import the port, and hold the third-party import (bcrypt, HTTP). Mail has a no-op default adapter.
4. Adapters are constructed at the web edge (`web/deps.py`, background tasks) and passed down as arguments. Tests inject deterministic fakes.
5. Repositories are not ports. SQLite is the only store; a repository is a concrete module, not an abstraction over several backends.

## Consequences

- Pure layers stay free of I/O and third-party effect libraries.
- A new effect with a nondeterministic or network side needs a Protocol, an adapter and a `deps.py` provider.
- Swapping SQLite would touch repositories directly; accepted for a single-store v1.

## Alternatives Considered

- **Ports for repositories.** Rejected: one store, and the abstraction would only add indirection.
- **A clock port.** Rejected: a single `clock` module with a frozen-clock test fixture is simpler ([ADR-0140](0140-canonical-clock-and-today-dependency.md)).
