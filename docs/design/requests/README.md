# Designer change requests

A design proposal that changes scope (a new feature, a changed flow, data the app lacks, a requirement it contradicts) is written here as `<YYYY-MM-DD>-<slug>.md` by the `/designer` skill ([ADR-0155](../../adr/0155-designer-skill-handoff-builder-and-package-template.md) §2). The designer proposes; the operator decides. An accepted request becomes a GitHub issue (forms in `.github/ISSUE_TEMPLATE/`) whose docs-impact field names the requirements or ADR change (CLAUDE.md change policy, ADR-0156 §6); no package or code before that issue is ready.

## Template

```markdown
# <Title>

- Date: <YYYY-MM-DD> · Status: proposed | accepted | rejected
- Canvas: https://claude.ai/artifact/<id> (artboards: …)

## Problem
What the user cannot do or does badly today, with evidence (screenshots from the demo app, routes).

## Proposal
What changes, by screen.

## Scope impact
Requirements sections, ADRs and plan issues it touches; v1 out-of-scope items (requirements §3.8) it would pull in.

## Operator decision
<filled by the operator; accepted: issue #n>
