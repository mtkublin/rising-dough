# ADR-NNNN: What's New: Release Notes in the Repo, a Per-User Seen Version, Tours Checked Into the Notes

- **Status**: Proposed (draft; numbered at merge with `just adr-number`)
- **Date**: 2026-12-13
- **Relates to**: [ADR-0109](0109-release-from-github-release-tags.md) (releases from tags), [ADR-0177](0177-ci-shape-release-drill-and-single-pr-gate.md) (`pr-gate`), [ADR-0021](0021-functional-style-no-oop.md) (pure layers), [ADR-0022](0022-repository-layer-soft-delete-audit-discipline.md), [ADR-0160](0160-numbered-sql-migrations-frozen-checksums-fk-off-no-drop.md), the guide ADR (T-UG02 #321, draft)
- **Tasks**: plan `notifications`, Feature #385, T-WN01 to T-WN12 (#707 to #718)

## Context

Users do not notice new features unless the app tells them (#385). From 3.9.0 the user guide gives every signed-in page, tab, view and registered overlay a page tour, and the guide-impact rules (#600, #601) make new UI ship with its tour. The operator decided on 2026-12-13 that a release which adds or changes a tour must offer it from the what's-new dialog, and settled three choices: notes live in a repo file shipped in the image, any release with a notes entry shows the dialog (a minor release must have one), and existing milestones move one minor up to make 3.10.0 this feature. In the design round (T-WN03, canvas options A dialog, B Levi pager, C banner and drawer) the operator chose a banner first and the release-notes dialog on request (A+C), `✕` on the banner counting as seen, a `what's new` row in the ⋮ menu, and no opt-out.

Facts this builds on:

- The running version is `settings.app_version` (`BUDGET_APP_VERSION`, set by the Docker build arg): `vX.Y.Z` for an image built from a release tag, `sha-<short>` for a build from `main`, `dev` outside an image (`.github/workflows/build.yml`, `config.py`).
- A release is publishing a GitHub release tagged `vX.Y.Z`; `release.yml` starts with a `guard` job before `build` (ADR-0109).
- The repository is going private and prod has no reason to call the GitHub API at runtime for this.
- The guide keeps its tour catalogue in `domain/guide.py` and opens a tour with `GET /guide/tour?page=<route>` (T-UG07 #332, T-UG17 #342).

## Decision

### 1. Notes are a TOML file in the package

`src/budget_planner/release_notes.toml`, shipped in the wheel and the image:

```toml
[[release]]
version = "3.10.0"

[[release.entry]]
title = "What's new"
body = "After each update you see what changed, with a tour where there is one."

[[release.entry]]
title = "Plan your year"
body = "..."
tours = ["tour-plan-year"]
```

- `version` is `X.Y.Z` without `v`, unique. An entry has `title` (≤ 60 characters), `body` (plain text, ≤ 200 characters) and optional `tours` (tour ids from the guide catalogue). Unknown keys are an error.
- Notes are written in the PR that ships the feature, under the version of its milestone. A released version's entry is not edited afterwards (the release check compares against the tag).
- `domain/release_notes.py` parses and selects (pure, G22); `adapters/release_notes.py` reads the packaged file once at startup through `importlib.resources`. It is the canonical owner of 'release notes and app version comparison'.

### 2. Seen state is one row per user

Table `whats_new_state(user_id PK → users, seen_version TEXT NULL, seen_at, created_at, updated_at)`, `seen_version` CHECK `X.Y.Z` or NULL, user-scoped and audited through repository helpers. Plaintext metadata: it reveals only when a user last opened the app after a release (data-protection note: no financial content).

- The migration inserts a row with `seen_version = '3.9.0'` for every existing user, so they see the 3.10.0 notes once.
- A new user (setup page, invite accept, admin add) gets the running version in the same transaction as the user row, or NULL when the running version is not a release version.
- A user without a row (created between the migration and the deploy, or by a path missed above) is treated as having seen the running version, and the row is written on that read.
- Opening the dialog while versions are pending, `✕` on the banner, and `got it` / `✕` / Esc / `show me` in the dialog set `seen_version` to the running version.

### 3. Display rule

`running = parse_app_version(settings.app_version)`; `None` for anything but `vX.Y.Z`, and then nothing is shown or written. Otherwise `pending = [r for r in notes if seen < r.version <= running]`, newest first; a NULL `seen` shows nothing. Tours are filtered per user by the catalogue's role and starter conditions (an entry whose tours are all filtered out still shows, without `show me`). `layouts/base.html` renders the banner into `#flash-region` on a full-page load when `pending` is not empty (never on an HTMX swap); the count is the number of pending entries and of those with a tour the user can open. `GET /whats-new` returns the dialog fragment into `#modal-root`: pending releases tagged NEW, then earlier releases, up to the five newest with notes (all pending when more). Opening it with pending versions and `POST /whats-new/seen` (the banner's `✕`, `got it`, `show me`) mark them seen. The ⋮ menu's `what's new` row loads the same fragment and is hidden when `running` is `None`. The banner shows alongside Meet Levi and the guide welcome; nothing opens by itself.

### 4. Every new or changed tour reaches the notes

Each rule has a deterministic check (ADR-0156 §1(e)); guard ids are the next free ones in `docs/reference/guards.md`, given by the task that adds the check.

1. **File check** (unit test, T-WN05): the shipped file parses; every `tours` id exists in the guide catalogue.
2. **PR check** (T-WN10): `scripts/ci/check_release_notes.py pr --base <sha>` in the `pr-gate` job compares the tour catalogue at base and head. A tour is *changed* when the stable hash of its pins and card lines differs. Each added or changed tour must be named in `tours` of an entry whose version is above the latest `v*` tag. Removed tours are ignored. Read-only, no secret.
3. **Release check** (T-WN11): `scripts/ci/check_release_notes.py release <tag>` in the `release.yml` `guard` job, before `build`. A minor tag (`vX.Y.0`) without an entry fails; a tour added or changed between the previous `v*` tag and this tag that this tag's entry does not name fails. A patch tag without an entry passes.

The PR check catches the omission where it is cheap; the release check catches what lands on `main` by other routes (a tour change in a patch PR, an entry moved to the wrong version).

### 5. The dialog is a notice, not a toured overlay

The banner and the what's-new dialog are transient, like the guide's re-offer notice: it is not added to `GUIDE_OVERLAYS` and has no tour of its own. Its issues carry Guide impact `none` with this ADR as the reason.

## Consequences

- Writing notes becomes part of every feature PR; a minor release cannot ship without them, and the milestone's version must be known when the PR is written (it is: milestones carry the version).
- Notes are reviewed like code and are in the image, so a rollback also rolls the notes back; a user who saw a newer version's notes keeps `seen_version` above the running one and sees nothing until the app passes it again.
- `sha-*` drills and local `dev` never show the dialog; the e2e test sets `BUDGET_APP_VERSION=vX.Y.Z` to exercise it.
- One more table and migration; nothing runs in the background.
- Reading notes again later is a separate Feature (#386) that reads the same file.

## Alternatives

- **GitHub release body as the notes.** Rejected: the app would call the GitHub API at runtime (token in prod, private repo, network failure on page load) or a build step would have to copy it in; notes would be written after the code is final, so the tour check could only run at release time.
- **A `whats_new_seen_version` column on `users`.** Rejected: `users` is the auth table and is under the data-protection migration (ADR-0081); a separate per-feature table matches `guide_state` and `starter_state` and keeps the migration independent.
- **A dialog that opens by itself on the first load after a release** (canvas option A alone). Rejected by the operator: releases come several times a week, and a pop-up each time annoys; the banner costs nothing to ignore.
- **A side drawer for the notes** (option C). Rejected: the dialog is the shared shell and reads better than a drawer for a short list.
- **A Levi-styled pager, one change per card** (option B). Rejected by the operator: Levi on release notes suggests every feature is about Levi.
- **An opt-out preference.** Rejected: the banner is non-modal and patches without notes stay silent; an opt-out would also hide behaviour changes, with no archive (#386) to read them later.
- **Show only minor releases.** Rejected by the operator: a user-visible patch fix may deserve a line; silence is opt-in by writing no entry.
- **Seen per entry instead of per version.** Rejected: more state for no user value; notes are short and read together.
- **Only a release-time check.** Rejected: it fails late, after merge to `main`, when the PR author is gone.
