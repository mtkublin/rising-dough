# Frontend visual audit: guide pin holes merge, badges flip off text (#801)

Change: `guide-spotlight.js` merges lit holes that touch or overlap into one hole (testid of its first point) with one
badge (`3·4`, `data-guide-badge`); the stepper still lists every point. After each draw it flips a badge that would sit
on text, an icon or the step card, or leave the viewport, to the next free corner (`data-guide-flip` tr, bl; default top-left);
`guide.css` draws the badge from `data-guide-badge`, widens it for a combined label and keeps a 4 px gap between the bar's
last cell and its badge. Spec `docs/design/specs/guide-rework.md` D3. Guide JS: 7286 B gzip (guide.js plus
guide-spotlight.js; limit 8000, 7400 kept for #804).

## Measured

- `test_neighbouring_rings_and_badges_never_overlap` (accounts, budget, upcoming; 1440, 1024 and 375, every point through
  the stepper): 9 of 9 pass on this branch, with the 0.5 px text tolerance added (the three budget cases that failed
  locally on base from a 0.00003 px float touch now pass).
- `test_accounts_badges_stay_off_free_and_net_worth` (1440 and 1024): passes. The seeded accounts have no set-aside, so
  the "free" line is absent there; the check mainly guards "net worth" and the hero note text.

## Round 2 (CI run 51849069832 triage)

Fixed: `place()` uses the active point's merged hole; `covered()` rejects a badge outside its clipping ancestor; holes
carry `data-ns` and tests use the `by_hole(n)` locator; the accounts test seeds one set-aside so `free` renders. JS 7376 B
gzip. Local run: 45 passed, 6 failed (accounts and upcoming overlap at 1440/1024, rules tour). On /plan/rules only holes 1
and 2 draw; pins 3 and 4 draw none, cause unconfirmed, e2e budget spent. Open for pr.yml.

## Round 3

Spec D3 applied: `--guide-hole-pad` 6 px (token in `tokens.css`, read by the script); holes closer than 12 px merge
(`3·4`, ids sorted); the badge default is top-left with top-right and bottom-left flips, the active badge takes
`--ring` (`data-guide-active`); the #783 per-context insets follow (hero stat start corner, heading end inset dropped).
The rules-tour test now seeds a pay rule (pin 3 needs two rules, pin 2 a pay rule) and asserts the spec: one `3·4`
hole at 1440, two holes at 375 where the toggle and the menu are 36 px apart. Local run: 47 of 51 passed, the 4 failures
were stale 12 px test values and the missing pay rule; all overlap cases (1440, 1024, 375) pass.
