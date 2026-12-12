# ADR-0186: Project Licence: Source-Available, Custom Text Based on PolyForm Strict 1.0.0

- **Status**: Proposed 2026-12-12
- **Date**: 2026-12-12
- **Relates to**: [ADR-0156](0156-docs-structure-lean-generators-and-issue-harness.md), [ADR-0130](0130-prevention-regime-and-full-architectural-compliance.md)
- **Tasks**: T-LC03 ([#635](https://github.com/mtkublin/rising-dough/issues/635)), plan [#630](https://github.com/mtkublin/rising-dough/issues/630)

## Context

The repository is public and has no licence file. Without a licence, default copyright applies: nobody may copy, modify or run the code beyond what the law and the GitHub Terms of Service give (viewing and forking on GitHub). The operator decided the terms (comments on #630, 2026-12-12, rounds 1-3). They change policy and are costly to reverse, so this ADR records them (ADR-0156 threshold table). Going private stays in milestone 3.21.1 (#79).

## Decision

1. **Source-available, not open source.** The licence does not meet the OSI definition. The README and every other text must never say "open source".
2. **Licensor** is Mikołaj Kublin personally: `Copyright (c) 2026 Mikołaj Kublin`.
3. **Base text.** A custom licence based on PolyForm Strict 1.0.0. It reuses that text's tested wording where it fits. There is no lawyer review; the operator accepts the drafting risk. The modified text must not use the PolyForm name.
4. **Allowed:** use on the licensee's own hardware (home or private network) by the licensee and their household; modifications for that copy; reading and learning from the code; education and research that study the code (teaching from it, reading it), but not running it for others.
5. **Banned:** rented or third-party hosting (VPS, cloud VM) and hosting for others, on a public or private network; publishing or sharing forks and modified copies and any redistribution; copying any part (snippets) into other projects; commercial use; competing products; AI/ML training and text and data mining (TDM). PolyForm Strict's general noncommercial-organisation clause is removed.
6. **Scope.** One licence covers the whole repository (code, docs, ADRs, design system, handoff packages). Third-party parts (fonts, vendored libraries) keep their own licences, listed in `NOTICE`.
7. **No outside PRs.** `CONTRIBUTING.md` says pull requests are not accepted; bug reports and ideas come in through issues. The operator stays the sole rights holder.
8. **Operator's rights kept:** the operator's own paid SaaS, and selling or granting commercial licences. The README names the contact for commercial licences: mtkublin@gmail.com. No open-source conversion clause (no BSL-style change date).
9. **All versions.** The licence applies to all past and future versions of the repository. No earlier grant existed, so no past commit's licence is changed retroactively.
10. **Dependency-licence rule.** Runtime dependencies must be permissive (an allowlist, checked by T-LC06). Copyleft (GPL, AGPL, LGPL, SSPL) runtime dependencies are banned. Dev-only tools are exempt because they are not distributed.
11. **Guard G36** (T-LC06, [#638](https://github.com/mtkublin/rising-dough/issues/638)) checks dependency licences against that rule and `NOTICE` coverage of third-party parts. `tests/architecture/licences.toml` is a policy file (the permitted licence set), not a ratchet allowlist: it may change by an ADR amendment and is not subject to the shrink-only rule.
12. **Authorship.** AI use is disclosed: the Claude co-author trailers stay. The human authorship (design, decisions, review, selection) is documented in `docs/reference/authorship.md` (T-LC02, [#633](https://github.com/mtkublin/rising-dough/issues/633)).
13. **AI scraping.** LICENSE, README and operator-controlled web hosts state an opt-out of text and data mining under art. 4(3) of the EU DSM Directive (Polish copyright act art. 26³). Limits: it does not bind TDM for scientific research (art. 3) and it does not stop non-compliant crawlers.

## Alternatives considered

- **OSI licences (MIT, Apache-2.0, GPL, AGPL).** Rejected: they allow hosting, forking and commercial use, which the operator wants to keep.
- **PolyForm Noncommercial 1.0.0.** Rejected: allows noncommercial organisations and redistribution of copies.
- **PolyForm Strict 1.0.0 as is.** Rejected: its noncommercial-organisation clause and its lack of household, private-modification, no-hosting, no-snippet and TDM terms do not match the decisions.
- **PolyForm Shield, Elastic 2.0.** Rejected: they permit use and redistribution except competing offerings; too open.
- **BSL 1.1.** Rejected: its change date converts the code to open source, which the operator excludes.
- **CC BY-NC-ND 4.0.** Rejected: not meant for software, and weak on hosting and modification terms.
- **No licence (status quo).** Rejected: the terms stay undefined, and the household and own-use rights are unclear.
- **Private repository now.** Rejected for now: the repo stays public with the licence; going private stays in milestone 3.21.1 (#79).

## Consequences

- `LICENSE` (T-LC04) carries the custom text; README wording follows this ADR and never says "open source"; `NOTICE` lists third-party parts; `CONTRIBUTING.md` states no outside PRs.
- Guard G36 (T-LC06) fails a runtime dependency with a banned licence or a third-party part missing from `NOTICE`.
- The GHCR image is private (T-LC09).
- The drafting has no lawyer review: an unclear clause may not hold. This is an accepted risk.
- Commits made with AI help have weaker copyright protection; `docs/reference/authorship.md` records the human authorship to support the claim.
- Going private later (#79) does not change the licence.
