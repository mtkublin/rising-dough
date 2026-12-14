# Guide contract for the backend

Source: canvas board `Ref-contract` (read only). What the screens expect from the server. Names are suggestions; keep them stable once chosen. All figures, ticks and step text are server-rendered.

## Guide state, per user

| field | values |
|---|---|
| `status` | `not_started` · `in_progress` · `paused` · `finished` · `dismissed` |
| `current_step` | a step key (below); the welcome is not a step |
| `steps[key]` | `todo` · `done` · `skipped` · `unavailable`, with `done_at`; step 1 also keeps its tasks |
| `scope` | `all` or one chapter (1 to 6) |
| `started_at`, `finished_at`, `version` | `version` lets us re-offer a changed guide later |

## Steps and what ticks them

| # | key | page | ring | done when | milestone |
|---|---|---|---|---|---|
| 01 | `make_it_yours` | `/settings/preferences` (`/settings/security` first when invited) | theme · change-password | tasks: `password` only if the password is temporary (set by an admin or an invite), done when changed; `theme` saved or kept; `starter` shown, hidden or name saved or kept, absent when the starter is off | Lid locked if a passkey is added |
| 02 | `account` | `/accounts` | `new-account` | at least 1 account | Jar on the counter |
| 03 | `accounts_tour` | `/accounts` | none | next | none |
| 04 | `categories` | `/settings/categories` | `new-category` | at least 1 category the user created | Own flavour |
| 05 | `salary` | dialog over `/ledger` | `new-entry` | a repeating income rule in the income-anchor category | On repeat |
| 06 | `budget` | `/plan/budget` | `budget:<category>` | any budget amount in the current period | Budget set |
| 07 | `entry` | `/ledger` | `new-entry` | at least 1 actual entry | First entry |
| 08 | `planned` | `/ledger/planned` | `new-entry` | at least 1 planned entry | Planned ahead |
| 09 | `recurring` | `/ledger/recurring` | `new-entry` | at least 1 repeating expense rule | On repeat, if not yet |
| 10 | `ripple` | `/plan/budget` → `/plan/forecast` | `tab:forecast` | forecast opened, then next | none |
| 11 | `goal` | `/plan/goals` | `new-goal` | at least 1 goal; optional | Something to rise for · Set aside |
| 12 | `today` | `/today` | none | finish | none |

When a step is reached, evaluate its rule first: if already true it arrives done. Re-evaluate after every write the user makes while the guide is in progress.

## Markup hooks

| hook | contract |
|---|---|
| card | `<aside class="rd-guide-card" data-guide-step="budget">` on every page while `status = in_progress` |
| ring | `data-guide-target="new-account"` on the control; the server adds `rd-guide-target` (and `--filled` on a filled button) to the current one |
| pins | `data-guide-pin="1"` on the explained element |
| dialog open | `data-dialog="open"` on the root: the card moves left at 1200 px and up, a pill takes its place below |
| starter | `data-starter="hidden"` hides everything marked `data-starter-only` |
| Levi's state | the badge and the fed-line jar get the starter's real `data-state`; the guide never sets it |

## Actions

| action | effect |
|---|---|
| `POST /guide/start` `{ scope }` | the first open step's page |
| `POST /guide/next` · `/back` · `/skip` | move or mark the step |
| `POST /guide/pause` · `/resume` | pause on the card; resume on Today, the shortcuts sheet or Preferences |
| `POST /guide/stop` | status `dismissed`; work is kept |
| `POST /guide/finish` | status `finished` |
| errors | the card keeps its place and shows the standard inline error line |

## States the card needs

| state | behaviour |
|---|---|
| spotlight | tour steps only: an overlay filled with `--ground` at `--guide-dim` (dark 0.8, light 0.7) with a rounded cut-out per pinned slot (pad 12, radius 18), redrawn on resize and scroll; slot and card line linked on hover and focus; a click outside clears it for the step |
| field error | the form's own validation; `aria-invalid` plus the ▲ line; the guide changes nothing |
| save failed | the dialog keeps its values and shows `rd-alert`; the step stays `todo` |
| reopened | on any page load while `in_progress`: render the card for `current_step` with a resume line built from what is already saved |
| off path | the current page is not the step's page: card with "take me back" to the step's page; the ring is not drawn |
| dialog cancelled | the step's do card with a one-line note; no server write |
| existing data | on start, evaluate every rule; open on the first step that is not done |
| chapter scope | the top line counts the chapter ("2/3 · give it a shape"); after its last step a chapter-done card; next chapter starts with the next scope |
| renamed starter | the fed line and badge labels use the starter's name from preferences |

## Triggers and the starter

- First sign-in after sign-up or an accepted invite, status `not_started`: show the welcome once.
- A milestone fed while the card is on screen: record it, play the badge reaction, show the fed line, hold back the toast.
- Meet Levi (starter) comes first and is unchanged; its "say hi" or "hide it" leads into the guide welcome, which shows with or without Levi. Existing users at rollout get Meet Levi only.
- Step 1's Levi task is the name only; the show or hide choice comes from Meet Levi.
- No extra feeds for the guide itself.
- A step the user cannot perform is `unavailable`, with a reason string.

Note: the tours canvas (`docs/design/specs/guide-tours.md`) drops the step 1 password task; where it differs from the table above the tours spec wins.
