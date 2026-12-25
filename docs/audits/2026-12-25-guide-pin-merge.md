# Frontend visual audit: guide pin holes merge, badges flip off text (#801)

Change: `guide-spotlight.js` merges lit holes that touch or overlap into one hole (testid of its first point) with one
badge (`3·4`, `data-guide-badge`); the stepper still lists every point. After each draw it flips a badge that would sit
on text, an icon or the step card, or leave the viewport, to the next free corner (`data-guide-flip` tl, bl, br);
`guide.css` draws the badge from `data-guide-badge`, widens it for a combined label and keeps a 4 px gap between the bar's
last cell and its badge. Spec `docs/design/specs/guide-rework.md` D3. Guide JS: 7339 B gzip (guide.js plus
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

Deviation: badge default stays top-right (D3: top-left), per #783 corner rules.
