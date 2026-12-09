# Toast link action centred

- Date: 2026-12-09 · Status: accepted
- Canvas: none (component fix found in the T-LU23 UI review)

## Problem
The toast action of the planned and repeating save ("view →") is an anchor. `.rd-toast__action` styled only the button form, so the link label sat off-centre, could wrap and kept the link underline.

## Proposal
Component fix: the anchor action is centred like the button form and never wraps (inline-flex, centred, no wrap, no underline; tokens only). The T-LU04 package copy is fixed in T-LU04.

## Scope impact
None: no requirement, ADR or flow changes.

## Operator decision
Accepted by the orchestrator as a component bug fix (T-LU23, issue #499).
