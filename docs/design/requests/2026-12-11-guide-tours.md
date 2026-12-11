# Guide: tours for every page, step fixes for the current app, and a guide-impact rule for future work

- Date: 2026-12-11 · Status: accepted
- Canvas: https://claude.ai/artifact/Ug6j9eRczVb4HS8ZmePud3 (all boards; spec `docs/design/specs/guide-tours.md`)

## Problem

The guide canvas (https://claude.ai/artifact/KU63LRxEj9i8APcWTh6Cmb) was drawn before Ledger › upcoming, Plan › rules, Goals (3.7) and the Starter (3.8) shipped. Against the current app:

- Steps 7 to 9 point at Ledger views that no longer exist (`/ledger?view=planned` and `?view=recurring` return 422); planned items live on `/ledger?view=upcoming`, rules on `/plan/rules`.
- Today and Accounts pins miss the Levi card, the check-in, the goals card and set aside / free / over-allocated.
- No tour covers upcoming, rules, recently deleted, year, analytics, goals, goal detail, the settings pages, the starter drawer, the paid-by dialog, the new-entry kinds or the feedback dialog.
- Step 1 asks for a temporary-password change that new users no longer have; step 4 says a workspace starts with Other and Salary (it starts with system categories only); step 5 has no way to start periods on payday.
- Nothing makes later work extend the guide, so the next page added would have no tour.

## Proposal

1. Keep the 12 setup steps; steps 1, 4, 5, 7, 8, 9 and 12 change as drawn (spec § Screens). Step 8 moves to `/ledger?view=upcoming`, step 9 to `/plan/rules`.
2. A page tour for every signed-in full page and every tab or view, plus four overlays: starter badge and drawer, paid by existing, new entry kinds, send feedback. Members never get the users tour.
3. Settings › preferences gets a Guide section (take it again, page tours on first visit, reset tours, tours seen).
4. Today re-offers the changed steps when the step catalogue version changes.
5. The `?` menu gets `tour this page` and `take the guide` through the `help_menu_rows` block.
6. Guide impact for future work (operator decision 2026-12-11, full enforcement):
   - a guard enumerates pages, tabs and views from code (the router `Literal` types) and an overlay registry, and fails when one has no tour;
   - a pin test renders each catalogue pin's page and fails when its target is missing;
   - a `Guide impact` field (none / tour-update / new-tour / new-step) on the task and feature issue forms, required by `just issue-check` for UI work;
   - a PR check: a change to `templates/pages/**` needs a catalogue change or a `Guide-Impact: none — <reason>` trailer;
   - the designer skill and the handoff template require a tour board with every new page;
   - the step catalogue hash is pinned to `GUIDE_VERSION`, so a changed step without a version bump fails.

## Scope impact

- `docs/requirements.md` guide section (T-UG01 #320): page tours for every page, tab, view and the four overlays; the Guide section in preferences; re-offer; help rows; members and starter-hidden variants.
- Guide ADR (T-UG02 #321): the enforcement rules above, recorded with guard ids in `docs/reference/guards.md`.
- Plan issues: #322, #323, #324..#329 (package), #332, #341..#348, #350..#354; new tasks for the enforcement rules.
- Nothing from requirements §3.8 (out of scope) is pulled in.

## Operator decision

Accepted 2026-12-11 in the /feature-prework session: keep 12 steps and cover the rest by tours; tours for pages and key overlays; full enforcement; boards agreed ("Agreed, Guide section ok, continue with spec and issues"). Issues: #323 (this design round), #322 and the tasks listed above.
