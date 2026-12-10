# Dev setup: native arm64 uv and interpreters

Moved out of ADR-0168 §1 (ADR-0156 §7: setup steps live in `reference/`). Why: [ADR-0168](../adr/0168-python-upgrade-and-native-arm64-dev-interpreter.md).

1. Install arm64 `uv` with the standalone installer (Homebrew has no macOS 14 bottles) and put `~/.local/bin` on `PATH` after the conda block. `uv --version` must report `aarch64-apple-darwin`.
2. `uv python install cpython-3.12-macos-aarch64-none`.
3. Recreate `.venv` in the main checkout and in every active worktree.
4. `pre-commit clean`, then reinstall the hooks (hook environments are cached per architecture).
5. Fallback without replacing uv: an explicit request key (`--python cpython-3.12-macos-aarch64-none` or `UV_PYTHON`), local only.

Never commit the arch-specific key to `.python-version`: Linux CI and the Docker build read it.

Supported: Linux, macOS arm64 only (`[tool.uv] environments`; T-MT17).
