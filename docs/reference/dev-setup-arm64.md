# Dev setup: native arm64 uv and interpreters

Moved out of ADR-0168 §1 (ADR-0156 §7: setup steps live in `reference/`). Why: [ADR-0168](../adr/0168-python-upgrade-and-native-arm64-dev-interpreter.md).

1. Install an arm64 `uv` that wins on `PATH` over Anaconda's (`/opt/anaconda3/bin/uv`, `x86_64-apple-darwin`). `uv --version` must report `aarch64-apple-darwin`.
2. Reinstall the managed interpreters.
3. Recreate `.venv` in the main checkout and in every active worktree.
4. Run `pre-commit clean` before reinstalling the hooks (hook environments are cached per architecture).
5. Fallback without replacing uv: an explicit request key (`--python cpython-3.12-macos-aarch64-none` or `UV_PYTHON`), used locally only.

Never commit the arch-specific key to `.python-version`: Linux CI and the Docker build read it.

Native uv install failed 2026-11-26: T-SC07.

Supported: Linux, macOS arm64 only (`[tool.uv] environments`; T-MT17).
