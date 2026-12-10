"""Pytest plugin: re-exports the integration-web ``admin_client`` fixture for contract tests."""

from __future__ import annotations

from tests.integration.web.conftest import admin_client

__all__ = ["admin_client"]
