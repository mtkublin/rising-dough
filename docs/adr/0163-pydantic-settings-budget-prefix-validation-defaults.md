# ADR-0163: pydantic-settings Settings with a BUDGET_ Prefix: Validation and Production Defaults

- **Status**: Accepted
- **Date**: 2026-12-03
- **Relates to**: [ADR-0021](0021-functional-style-no-oop.md), [ADR-0069](0069-admin-bootstrap-env-policy-and-operator-cli.md), [ADR-0145](historical/0145-nbp-table-a-daily-fx-refresh-in-app-task.md)

Retrospective: records the configuration model.

## Context

- `src/budget_planner/config.py:57-63`: `class Settings(BaseSettings)` with `env_prefix="BUDGET_"`.
- Secrets are `SecretStr` (`config.py:149`, `admin_initial_password`).
- Field validators cover `base_currency`, `admin_email`, `fx_api_url`, `display_timezone`, `bind_host`, `trusted_hosts` and the setup-token hash (`config.py:167-250`); a `model_validator(mode="after")` at `config.py:252` checks cross-field rules.
- Settings slices and `ResolvedSettings` are decided elsewhere; the base class and validation policy were not.

## Decision

1. All configuration is one `pydantic_settings.BaseSettings` class read from `BUDGET_*` environment variables; there are no other config files.
2. Defaults are the safe production values (bind `127.0.0.1`, `Europe/Warsaw`, `PLN`); development and tests override by environment or `app.state.settings`.
3. Secrets are `SecretStr` and are never logged (redaction applies).
4. Validation is fail-fast at construction: an invalid value stops startup with a pydantic error rather than degrading.
5. Code receives settings as an argument (via `Depends`); it does not read `os.environ`.

## Consequences

- A new setting is one typed field, with a validator when its domain is restricted.
- A misconfigured deploy fails at boot and shows in the health check.

## Alternatives Considered

- **Config file (TOML or YAML).** Rejected: env vars fit the host agent and Terraform-declared metadata.
- **Lazy validation at use.** Rejected: late failures in request paths.
