# Copy deck · goals & starter

Source: canvas board `Ref-copy` (https://claude.ai/artifact/8Rco6ZmtZy9zgYZ53JAQrg, version `1797018415-8412`): "What Levi says. Every string in the goals and starter screens. English; warm, dry and short." All 67 rows of the board are here, in the board's order and wording; the pages carry these strings unchanged (the afford sentence is the spec's Decision 1). Strings of the goal menus, undo and delete toasts are in `docs/design/specs/goal-allocation-edit.md`.

## Voice

| Where | String |
|---|---|
| warm | Like a friend who bakes. Pleased for you, never needy. |
| dry | Short sentences, small jokes, no exclamation marks. |
| never | Guilt ("You neglected…"), pressure ("Don't break your streak!"), death, spending as a win. |

## Name and states

| Where | String |
|---|---|
| default name | Levi (from levain). Users rename it in Settings → Preferences. |
| ○ dormant | Levi's napping. · Log something to wake it up. |
| ◔ sleepy | Slow and sleepy. |
| ◑ bubbly | Bubbling along. |
| ◕ rising | Rising nicely. |
| ● overflowing | Over the rim. Steady hands. |
| badge label | Levi is rising. Open starter |
| last fed | Last fed: no-spend day, yesterday. |

## Recent feeds · newest first, ongoing ones on top

| Where | String |
|---|---|
| accounts in sync | All accounts in sync · ongoing |
| nothing overdue | Nothing overdue · ongoing (only while true) |
| day checked in | Checked in · No-spend day |
| accurate reconcile | Reconciled mBank, balanced |
| saved towards a goal | Saved towards New laptop |
| within budget | Stayed within the 7 oct → 7 nov budget |
| net worth grew | Net worth grew in October |
| goal reached | Vacation reached. Loaf baked. |

## Check-in

| Where | String |
|---|---|
| button | [ nothing to log today ] |
| dormant button (primary, opens the new-entry dialog) | [ log something ] |
| earlier day | nothing on monday? |
| done | ✓ today's covered · Last fed: checked in, just now. |
| done by logging | ✓ today's covered · Logged, Levi's fed. |
| undo control | undo |
| undo, accessible name (today) | Undo today's check-in |
| undo, accessible name (earlier day) | Undo monday's check-in (weekday of the day, lower case) |
| covered, earlier day | ✓ monday's covered |

## Milestones

| Where | String |
|---|---|
| Jar on the counter | Jar on the counter. First account, Levi's fed. |
| Own flavour | Own flavour. First own category, Levi's fed. |
| First entry | First entry. First ledger entry, Levi's fed. |
| On repeat | On repeat. First recurring payment, Levi's fed. |
| Planned ahead | Planned ahead. First planned payment, Levi's fed. |
| Something to rise for | Something to rise for. First goal, Levi's fed. |
| Set aside | Set aside. First allocation, Levi's fed. |
| Budget set | Budget set. First budget, Levi's fed. |
| Balanced | Balanced. First reconciliation, Levi's fed. |
| Lid locked | Lid locked. Passkey added, Levi's fed. |
| First loaf | First loaf. First goal reached, Levi's fed. |
| Within budget | Within budget. First period within budget, Levi's fed. |
| Nothing to log | Nothing to log. First no-spend check-in, Levi's fed. |
| Four good weeks | Four good weeks. Four healthy weeks in a row, Levi's fed. |

## Moments

| Where | String |
|---|---|
| welcome title | Meet Levi. |
| welcome body | A sourdough starter that feeds on good money habits. Check in, reconcile, save a little, and it rises. Leave it be and it naps. Nothing's lost. |
| welcome actions | [ say hi ] · hide it |
| woken | Morning. Levi's up. |
| loaf baked toast | Vacation reached. Loaf baked. · see the shelf |
| shelf, empty | The shelf is ready. Reach a goal and its loaf comes out here. |

## Preferences

| Where | String |
|---|---|
| section | Starter |
| control | levi · shown / hidden · Goals and the bakery shelf stay either way. |
| field | name |

## Goals · release 1, plain finance

| Where | String |
|---|---|
| statuses | ✓ reached · ● on track · ◐ behind · → about aug 2027 · ○ no recent saving · ○ ready when you are · ▲ 1,800.00 unbacked |
| status detail | save about 1,450.00 a month to make it · about 1,100.00 more a month makes it · at your recent pace, ~610.00 a month · no date until saving picks up · 1,300.00 over target · release it any time |
| detail lines | Reached, seven months early. · Save about 1,450.00 a month to make it by 28 feb. At ~400.00 a month it lands around october. · No deadline, so the date is an estimate from the last three months. |
| empty | Give some money a job. · [ new goal ] |
| kind | envelope: Set aside part of an account's balance. Nothing moves. · net worth: Follow everything you own minus what you owe. |
| edit | kind · envelope · fixed once money is set aside · [ save ] |
| colour | default colour · PREVIEW |
| errors | ▲ Two things to fix. · You're already past 60,000.00. Pick a target above 71,400.00. · Net-worth goals reach up to five years out: by nov 2031 at the latest. · Only 9,300.00 PLN is free in mBank Savings. · use 4,800.00 · what's left to target |
| allocate result | → New laptop becomes 2,200.00 of 6,000.00 · 8,300.00 stays free |
| allocate, EUR | → Emergency fund becomes ≈ 15,790.00 of 20,000.00 · 300.00 EUR ≈ 1,290.00 PLN at 4.30 today · 1,100.00 EUR stays free |
| release result | → Vacation becomes 8,000.00 of 8,000.00, still reached · mBank Savings free goes to 10,600.00 |
| over-allocated | mBank Savings is over-allocated by 3,000.00 PLN. Goals hold more than the account has. · release from goals · row: ▲ over by 3,000.00 |
| afford check | Fits the budget. Goals stay untouched. · ▲ Over the budget by 12,200.19, and it would dip into 383.47 set aside for goals. |
| free money | cash accounts (bank, savings, cash) after planned payments, minus what goals hold; investments and liabilities excluded |
| archive, reached | Archive Vacation? · Archiving keeps Vacation in your record as reached and releases 5,000.00 PLN in mBank Savings and 1,000.00 EUR in Revolut back to free balance. |
| archive, not reached | Set this goal down? · Archiving releases 1,200.00 PLN back to free balance in mBank Savings. The goal and its history stay under archived; you can bring it back. |
| archived rows | ✓ reached, then released · ○ set down · money released |
| today, no goals | Saving for something? · Set a goal to follow it here. |

## Words kept apart

| Where | String |
|---|---|
| goals | reached · behind · no recent saving: plain finance words, never starter words |
| starter | dormant · sleepy · bubbly · rising · overflowing · napping: only about Levi |
| reconcile | feed says “balanced”; the milestone is “Balanced” (first reconciliation) |

Note: dormant shows no check-in controls, only `[ log something ]` (S1.3: a "nothing to log" check-in cannot wake a dormant starter; D-DORMANT, applied by the orchestrator, operator may override).
