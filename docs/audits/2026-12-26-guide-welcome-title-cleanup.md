# Visual audit: guide welcome title and old starter welcome removal (#810)

Branch `wi/feat/guide-rework/810`, base `origin/feat/guide-rework` (1ce18dc8). The visible change is nil: the guide welcome (`fragments/guide/welcome.html`) is untouched and still renders "Hi, I’m {starter_name}." (curly apostrophe, as all app copy), "Welcome." for the plain variant. The deleted template `fragments/starter/welcome.html` had been unreachable since #781. No new design.

## Routes and behaviour (contract tests and e2e, not a screenshot sweep)
- `GET /today`: one loader `#guide-welcome-loader`; no `#starter-welcome-loader` in the template or the allowlists (`rg "starter/welcome|starter-welcome-loader" src tests`: 0 hits).
- `GET /guide/welcome`: title "Hi, I’m Levi." for the default name, "Hi, I’m Crumb." for a stored name, "Welcome." with the starter hidden (`tests/contract/test_guide_welcome.py`, exact text).
- The three old routes and `WELCOME_URL`, `WELCOME_HIDE_URL`, `WELCOME_DISMISS_URL`, `welcome_context`, `welcome_close`, `TodayCard.welcome`, `preferences.welcome_pending` and `hide_starter_from_welcome` are deleted (their only callers were the old routes); `acknowledge_welcome` and `welcome_marked` stay (guide path, seeds).
- `starter-welcome.css` is still linked by the guide welcome (comment updated).

## Step 3b
- No template arithmetic, `float` or currency literal added (only a template deletion).
- Failing save: unchanged guide path (422 with a visible error, #781 record).

## Design deviations
none

## UI review
Pending (the UI reviewer fills this section).
