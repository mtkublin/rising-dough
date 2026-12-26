# Guide rework (3.10.0): final copy

- Issue: #785 (parent #768, milestone 3.10.0) · Spec: `docs/design/specs/guide-rework.md` · Requirements: §19
- Source: wording proposal v5 (approved, review rounds 1 to 5 closed). The code is the other half of this file: the strings below are read from `web/guide_copy.py`, `guide_copy_steps.py`, `guide_copy_tours.py` and `guide_copy_overlay.py`, and `tests/unit/web/test_guide_copy_budget.py` fails when a card passes its budget.
- Budgets: a whole card (body, hint, note, task rows; a collapsed disclosure is not counted) ≤ 40 words, a point (lead plus text) ≤ 25, a button ≤ 3, the welcome body ≤ 100. A rendered date counts as one word, like a placeholder. The copy names no category, currency, date or starter; those come from the user's data.

## How to read the strings

- A `{placeholder}` in a string is filled by the view. The slots the view fills today: `{name}` (the starter's name; v5 calls it `{starter_name}`), `{existing}`, `{goal}`, `{amount}`, `{how_far}`, `{start}`/`{end}`/`{month}`/`{left}`/`{category}`/`{payday}` (the anchor step), `{control}`, `{count}`, `{chapter}`, `{next_chapter}`, `{number}`, `{total}`, `{n}`, `{names}`, `{stops}`, `{step}`.
- A v5 line that needs a fact the view does not fill yet keeps its placeholder-free form in the code and is listed under "Waiting for #799" with the v5 text. #799 adds the facts and swaps the line.
- Quoted app labels are the labels as shipped in 3.10.0. `rules · per month` (Rules hero) and `Delete this entry?` (Ledger delete prompt) are the renamed labels (#788). `set aside` (#774) and the anchor labels (#772) use the new text.

## Terminology and placeholders (v5 sections 1)

Every text below uses one term per concept, the one in the Guide term column. The first-use explanation appears the first time the guide uses the term. Rows marked *differs* are where the app’s own labels use another word. Section 8 holds the matching UI-label proposals.

| Concept | Guide term | First-use explanation (where) | Not used | App UI label today | Recommendation |
| --- | --- | --- | --- | --- | --- |
| Budget window | **period** (“this period”, “the next period”) | “A period runs from one payday to the next, or from the 1st to the last day of the month with calendar months.” (step 7) | pay period, fiscal month, budget month, paycheck period, month (for the window) | “period”, “this period”, “↺ this period” (Ledger, Plan) | Guide matches the UI. Old guide copy said “budget month” and “the whole month”: retired. |
| A date of anchor income | **payday** | “Payday is any date of {income\_category} income, received or still scheduled.” (step 7) | pay date | none | Guide-only word, explained at first use. |
| Income category that sets periods | **income anchor** | “The income anchor is the income category whose dates start your periods.” (step 7) | anchor (alone), salary anchor | INCOME ANCHOR (Settings › Categories) | Matches. |
| Period without an anchor | **calendar months** | “Calendar months run from the 1st to the last day of the month.” (step 7) | month view | none | Guide-only. |
| Bank, cash, card | **account** | “An account is where money sits: a bank account, savings, cash or a credit card.” (step 1) | wallet | account | Matches. |
| Amount at creation | **the balance your bank shows today** | Step 1 dialog line | opening balance (in guide text), real current amount | “Opening balance” (account dialog) | Keep the UI label; the guide explains it. |
| Making the balance match the bank | **reconcile** | “Reconcile: type the balance your bank shows. The app books the difference as one Reconciliation entry.” (step 2) | correct, adjust | reconcile | Matches. |
| What you earn from, spend on | **category**, by type: **income category**, **expense category** | “Categories are what you earn from and spend on.” (step 3) | Groceries, Salary, any starter name | category | Guide never names a category except through a placeholder. |
| Transit, Reconciliation | **system categories** | “Two categories are fixed: Transit for money moved between your accounts, Reconciliation for balance corrections. You can’t rename, delete or add to them.” (step 3) | default categories | System group (Settings › Categories) | Matches. They are fixed (F1.6), never “defaults”. |
| Optional starter checklist | **starter categories** | “A ticked list to begin with. Rename or delete any of them later.” (step 3) | default set, our categories | new UI | Name the checklist “starter categories”. |
| Any record of money | **entry** | “Everything that moves money goes in through new entry.” (step 4) | transaction, payment (as a general term) | “new entry”, “Delete this entry?” | Matches (label renamed in #788). |
| Money that already moved | **happened** (entry kind); its list is **Actual** | “Happened is money that already moved. Ledger lists it under Actual.” (step 4) | real entry | kind tab “happened”, Ledger tab “actual” | *differs*: two words for one thing. The guide bridges them; see section 8. |
| Own-account move | **transfer**, logged with the **Transit** category | Step 5 | transit (as a verb), move | Transit (category), “destination account” | Guide-only word “transfer”, explained in step 5. |
| Repeating money | **repeating entry**, kept as a **rule** | “Repeats saves a rule: the app adds each new date to Upcoming.” (step 6) | recurring, standing order | kind “repeats”, page “Rules” | Matches. |
| One-off still to come | **planned item** | “Planned is a one-off that hasn’t happened yet.” (step 9) | plan, planned payment | kind “planned” | Matches. |
| What is still to come | **Upcoming** | “Upcoming lists planned items and the next dates of your rules.” (step 6) | scheduled | Ledger tab “upcoming” | Matches. |
| Planned or occurrence becomes real | **promote** | “Promote: when it really happens, confirm the amount and date. It becomes a happened entry.” (step 9) | mark executed, convert | promote | Matches. |
| Link to an entry already logged | **paid by existing** | Step 9 pin | match | “paid by existing” | Matches. |
| Budget amount | **budget** | Step 11 | envelope, limit | “set budget”, “edit budget” | Matches. |
| Budget scopes | **every month (default)**, **every {month}**, **this month only** | “The default repeats every period. Every {month} covers that month each year. This month only covers one.” (step 12) | new default, override (alone) | the same three labels (budget dialog, Year chips) | Matches. Old dialog line said “New default”: retired. |
| Bar parts | **spent**, **committed**, **left** | “Committed is planned items and bill dates in this period that you haven’t promoted yet.” (step 8, defined step 13) | promised, reserved | spent, committed, left | Matches. |
| Goal earmark | **set aside** (verb and state); its opposite **release** | “Setting money aside earmarks it for a goal. It stays in the account; Today’s afford check warns before you spend it.” (step 14) | allocate, allocated, envelope | button “allocate”, row “allocated · free” (both renamed to set aside in 3.10.0), column “SET ASIDE FOR GOALS” | *differs*: see section 8. |
| Balance minus set aside | **free** | Accounts tour | spendable | free | Matches. |
| Money per day | **per day** | Step 15 | daily allowance | “left to spend per day” (Today hero, \`fragments/today/hero.html:20\`) | Matches. |
| Starter | **{starter\_name}** (default Levi), “your starter” | Welcome | Levi (fixed), dough words while hidden | the name the user set | Every dough line is starter-only (GU1.8). |
| Header menu | **the ⋮ menu** | First mention in the welcome promise line | ? menu, help menu | ⋮ (aria “Menu”) | Fix the feedback tour, which says “? menu”. |
| A guide stop | **step** | Welcome | stop, card | “step n of m” | Re-offer said “stops”: retired. |

### Placeholders

The view fills every placeholder from the user’s data; no rendered string contains a writer’s example. Dates use the Upcoming header format, “07 oct” (`domain/periods._day_month`), and a range uses its en dash: “{period\_start} – {period\_end}”. Money uses `domain.money.format_figure` with the currency code.

| Placeholder | Source | Format | When empty |
| --- | --- | --- | --- |
| {starter\_name} | starter name (`GuideStarter.name`) | as the user set it | Starter hidden: the plain variant, which names no starter. |
| {account} | the account created in step 1 (its focus id); with none from step 1, the newest live account of this user. Never `accounts[0]` (#759) | name as typed | No account: the prerequisite card. |
| {account\_2} | destination account of the user’s newest Transit entry | name | Not used before the transfer exists. |
| {count\_more} | live accounts minus 1 | “and 1 more”, “and {n} more” | 0: the clause is left out. |
| {net\_worth} | Accounts hero net worth (base currency) | money | Never empty once an account exists. |
| {amount} | the amount of the item the sentence names | money | Never empty in a done state. |
| {base\_currency} | `settings.base_currency` | ISO code | Always set. |
| {income\_category} | anchor category if set; else the category of the newest active recurring income rule | name | None: the prerequisite card (step 6) or (step 7). |
| {expense\_category} | ringed budget line: first own expense category without a default budget that has spending or a bill this period, else the first by name | name | None: the prerequisite card. |
| {entry}, {planned} | entry or planned item description | description, else the category name | Never empty. |
| {rule} | rule note (`default_description`) | note, else the category name | Never empty. |
| {goal}, {target} | goal name and target amount | name, money | {target} absent: “How far you are” without “toward {target}”. |
| {cadence} | `Cadence` of the rule | monthly, quarterly or yearly | Never empty. |
| {next\_date} | next pending occurrence of the rule (`services/occurrences`) | date | No occurrence in the horizon: “It has no date in the next year.” |
| {due\_date} | planned item `operation_date` | date | Never empty. |
| {due\_relative} | the Upcoming row’s state text (`fragments/rows/upcoming-row.html`) | “in N days”, “due today”, “overdue N days” | Never empty. |
| {period\_start} | `services/pay_periods.current_period(...).start` | date | Always set (1st of the month at worst). |
| {period\_end} | `PeriodWindow.last_day` (the **last day**, inclusive) | date | Always set. |
| {days\_left\_text} | `periods.days_remaining(today, end)`, counting today | “1 day left”, “{n} days left” | Never below 1. |
| {period\_month} | `periods.window_label_month` (month holding most days, tie later) | full month name, capitalised | Always set. |
| {month} | label month of the period shown, as in the scope labels (`plan_year_view.tier_labels`) | lowercase month name (“every june”) | Always set. |
| {month\_start}, {month\_end} | calendar month of today | 1st and last day, as dates | Always set. |
| {next\_payday} | `services.income.next_anchor_date` after today | date | None in the horizon: the anchor-done fallback says “until your first payday” with no date. |
| {page} | long page name (header line) | Settings › Categories, Ledger › Upcoming, Plan › Budget | Never empty. |
| {page\_short} | one-word page name for buttons | Accounts, Categories, Ledger, Upcoming, Rules, Budget, Forecast, Goals, Today | Never empty. |
| {step\_title} | step title | sentence case | Never empty. |
| {n}, {total} | `guide.top_line` position and scope size; {total} = number of steps in scope (15 for the whole guide) | number | Never empty. |
| {chapter\_total} | steps in the running chapter | number | Chapter runs only. |
| {chapter}, {next\_chapter} | chapter names | lowercase in chrome, sentence case at a title’s start | {next\_chapter} absent after chapter 6: the finish card shows instead. |
| {count}, {steps} | changed steps for the re-offer (GU1.13) | number; “step” or “steps” | 0: no notice. |
| {income\_count\_text}, {expense\_count\_text} | own categories per direction | “1 income category”, “{n} income categories” (same for expense) | 0: the done rule is not met yet. |
| {account\_count\_text} | step 5 unavailable reason | “You have one account.” or “Your accounts use different currencies.” | Not shown when available. |
| {missing}, {missing\_short} | prerequisite the step lacks | “an account” / account, “an income category” / category, “an expense category” / category, “a rule” / rule | Not shown when met. |
| {reason} | unavailable reason from the service | one clause | Empty: the sentence ends at “here.” |
| {readiness\_action} | the tour’s readiness predicate | “add an entry”, “set a budget”, “create a goal”, “delete something” | Never empty. |
| {existing} | the item already in the data | name | Empty: the generic already-done line. |
| {fed} | starter milestone title | as in the starter catalogue | Starter hidden: no fed line. |

**Chrome placeholders** (card frame, notices, Settings, tours)

| Placeholder | Source | Format | When empty |
| --- | --- | --- | --- |
| {step\_page} | long name of the running step’s page | as {page} | Never empty on an off-path card. |
| {control} | label of the step’s ringed control | new account, new category, new entry, set budget, new goal | A step with no dialog has no cancelled line. |
| {names} | titles of the changed steps (re-offer) | sentence case, comma-separated, “and” before the last | 0 steps: no notice. |
| {done} | done steps in the guide (Settings count) or chapter (chapter row) | number | 0 is shown as “0”. |
| {m} | steps in the chapter (Settings chapter row) | number | Never empty. |
| {where} | tour header location | lowercase page › tab, as today (“plan › budget”) | Never empty on a page with a tour. |
| {top\_line} | the card’s top line | as rendered | Never empty while a card shows. |
| {chapter\_count} | number of chapters in the catalogue (6 today) | number | Never empty. |
| {n} (tour count) | number of points the tour shows after drops | number | 0: the “Nothing to show here yet” line. |
| {tours\_seen} | tours the user has opened (Settings › Preferences › Guide); reset tours deletes these rows, so it drops to 0 (ADR-0192) | number | 0 is shown as “0”. |
| {tours\_total} | number of tours in the tour catalogue | number | Never empty. |


## Every string, as shipped

Generated from the copy modules at the commit that added this file; the modules win if they differ.

### Step cards

| Step | Title | Body | Done | Dialog line | Cancelled | Points while doing | Points once done |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `account` | Your first account | An account is where money sits: a bank account, savings, cash or a credit card. Press new account and start with the one you pay from most. | Your first account is in. Its balance is your net worth for now. | Type the balance your bank shows for this account today as the opening balance. Name it the way your bank does. A credit card? Set “counts as” to liability. | Closed without saving. Press new account when you're ready. |  |  |
| `accounts_tour` | Reading your accounts | A few things to know on this page. | That's Accounts. Next: your categories, in Settings. |  |  | 1. **Balance.** What this account holds now: the amount you typed, changed by every entry since.<br>2. **Set aside · free.** Money set aside for goals stays in the account. Free is the rest.<br>3. **Over.** Your goals hold more than this account has. Release some from a goal, or reconcile if the balance is wrong.<br>4. **Reconcile.** Out of step with your bank? Type the balance your bank shows today. The app books the difference as one Reconciliation entry.<br>5. **The ⋮ menu.** Edit the account, or delete one that's empty: zero balance, nothing logged, planned or repeating.<br>6. **Net worth.** Everything you own minus what you owe. |  |
| `categories` | Your categories | Categories are what you earn from and spend on. Press starter categories to start from a list, or add your own. You need at least one income and one expense category. | Your categories are in. The page has three groups: |  | Closed without saving. Press new category when you're ready. |  | 1. **Expense.** What you spend on. Budgets are set on these.<br>2. **Income.** Money coming in. One of these can start your periods; the guide asks you soon.<br>3. **System.** Two fixed categories: Transit for money moved between your accounts, Reconciliation for balance corrections. You can't rename or delete them. |
| `budget` | Set a budget | A budget is how much you plan to spend on a category each period. Press set budget on one of your expense categories. A rough guess is fine. | Your budget is set. | Keep every month (default) and save. It repeats each period until you change it. | Closed without saving. Press set budget when you're ready. | 1. **The period.** It takes the name of the month that holds most of its days. | 1. **The period.** It takes the name of the month that holds most of its days.<br>2. **The bar.** █ is spent, ░ is the rest of the budget. Committed shows in the hero above and lowers what's left.<br>3. **The ⋮ menu.** Edit budget changes the amount or its scope: every month, every month of that name, or this month only. |
| `one_month` | Just this month | Some periods differ. In a line's ⋮ menu, pick edit budget, then a scope: every month (default), every month of that name, or this month only. The narrower one wins. | Your budget repeats every period. Change a single period any time from the ⋮ menu. |  |  |  |  |
| `entry` | Something that happened | Log something that already happened: groceries, a coffee, money that came in. Everything goes in through new entry. Press it; it opens on happened. | Your first entry is in, in Actual: Ledger's list of what happened. | Type the amount as a plain number. An expense category means money out, an income category money in. The date is today unless you change it. | Closed without saving. Press new entry when you're ready. |  | 1. **Actual and Upcoming.** Actual is what happened. Upcoming is what's still to come; that's the next chapter.<br>2. **Your entry.** It's in Actual. Edit or delete it from its ⋮ menu.<br>3. **The ⋮ menu.** If you delete an entry, it waits 90 days in Recently deleted, where you can restore it. |
| `transfer` | Moving money | Move money between your own accounts, like into savings? Press new entry, keep happened, and pick the Transit category and the account it goes to. A transfer isn't income or spending. | Your transfer is in. Both balances changed; your budget didn't. | With Transit picked, choose the destination account. Both accounts must use the same currency. | Closed without saving. Press new entry when you're ready. |  | 1. **Your transfer.** One row, between your two accounts. It never counts as income or spending. |
| `pay` | Your pay | Now the money that comes in regularly. Press new entry and pick repeats. Choose an income category, the amount, the start date and how often. | Your pay repeats. Its next date is in Upcoming. | Pick an income category, the amount, the start date and the cadence: monthly, quarterly or yearly. Repeats saves a rule, and each next date shows in Upcoming. | Closed without saving. Press new entry when you're ready. |  |  |
| `anchor` | When your period starts | A period is how long a budget lasts. Payday is a date of your pay's income category. Start your periods on payday, or keep calendar months. | Your periods are set. Change it in Settings › Categories, under income anchor. |  |  |  | 1. **This period.** Upcoming shows {month}, {start} – {end}. Step through periods with the arrows. |
| `bill` | A regular bill | Now a bill that repeats: rent, a phone plan, a subscription. Press new entry, pick repeats, and choose an expense category. | Your bill repeats. It shows in Upcoming each time it comes due. | Pick an expense category. Fixed value is the same amount each time; formula ƒ takes a percentage of other rules' amounts, for things like tax. | Closed without saving. Press new entry when you're ready. |  |  |
| `planned` | Something planned | Something coming up once, like a dinner or a gift? Press new entry and pick planned. Give it a due date later this period. | Your planned item is in Upcoming. Nothing has moved yet. | The due date is set a few days ahead; change it if you like. Planned is a one-off that hasn't happened yet. | Closed without saving. Press new entry when you're ready. |  | 3. **Promote.** When it really happens, press it. You confirm the amount and date, and it becomes a happened entry.<br>4. **The ⋮ menu.** Already logged the payment? Paid by existing links to it, so nothing counts twice. Edit and delete are here too. |
| `rules` | Your rules | Everything that repeats lives here, including your pay and your bill. | That's Rules. Next: your budget. |  |  | 1. **Per month.** What your rules add up to in a month. Quarterly and yearly ones are spread across the months.<br>2. **Next.** Your pay's next date. It stays in Upcoming until you promote it.<br>3. **ƒ formula.** A rule can take a percentage of other rules' amounts, like tax on your pay.<br>4. **The ⋮ menu.** Edit or delete your bill. To skip one month or change one month's amount, pick view in upcoming. |  |
| `ripple` | The ripple | Here's what your entries did to this period. Then open the forecast tab to see where your balance is heading. | That's the ripple. Next: a goal, if you're saving for one. |  |  | 1. **Spent.** Money spent this period in budgeted categories.<br>2. **Committed.** Bills and planned items due this period, or overdue, that you haven't promoted. They lower what's left now.<br>3. **Left.** Budget minus spent and committed. Today splits it over the days left. | 1. **The projection** assumes your bills and planned items happen, and every budget is spent in full.<br>2. **Each tooth** runs from one pay to the next: spending pulls the line down, income lifts it. |
| `goal` | A goal | Saving for something? A goal holds a target and an optional date. Press new goal. Not saving yet? Skip it. | {goal} is set. To set money aside, open its ⋮ menu and pick set aside. The money stays in the account. Can I afford it? on Today warns before you spend it. |  | Closed without saving. Press new goal when you're ready. |  | 1. **{goal}.** {how_far} Open it for history and pace.<br>2. **Set aside.** {amount} so far. Release frees it again. |
| `today` | Your daily page | Check this page before you spend. Here's what's on it: |  |  |  | 1. **Per day.** What's left in your budget, split over the days until payday.<br>2. **The period bar.** Where you are in this period.<br>3. **Can I afford it?** Type an amount for your new per-day figure. It warns you if it would use money set aside for a goal.<br>4. **{name}.** Fed when you log, set money aside and reconcile. Nothing to log today? Press nothing to log today and the day still counts. *(starter only)*<br>5. **Goals.** Your top three, and how far each one has come.<br>6. **Upcoming.** Your pay, bills and planned items in the next 30 days. Switch to 7 days or all. |  |

Fed-line milestones (starter only), joined as `{fed} · {name} is fed` in the card: `account`: Jar on the counter, `categories`: Own flavour, `budget`: Budget set, `entry`: First entry, `pay`: On repeat, `planned`: Planned ahead, `goal`: Something to rise for.

### Page tours

| Tour | Title | Purpose line | Points |
| --- | --- | --- | --- |
| `/today` | Your daily page | What you can spend today, and what's coming. | 1. **Per day.** What's left in your budget, split over the days until payday.<br>2. **The period bar.** Where you are in this period.<br>3. **Can I afford it?** Type an amount for your new per-day figure. It warns you if it would use money set aside for a goal.<br>4. **{name}.** Fed when you log, set money aside and reconcile. Nothing to log today? Press nothing to log today and the day still counts. *(starter only)*<br>5. **Goals.** Your top three, and how far each one has come.<br>6. **Upcoming.** Your pay, bills and planned items in the next 30 days. Switch to 7 days or all. |
| `/ledger` | What happened | Everything you've logged, newest first. | 1. **Actual and Upcoming.** Actual is what happened. Upcoming is what's still to come; that's the next chapter.<br>2. **Your entry.** It's in Actual. Edit or delete it from its ⋮ menu.<br>3. **The ⋮ menu.** If you delete an entry, it waits 90 days in Recently deleted, where you can restore it. |
| `/plan/rules` | What repeats | Your pay, bills and everything else that repeats. | 1. **Per month.** What your rules add up to in a month. Quarterly and yearly ones are spread across the months.<br>2. **Next.** Your pay's next date. It stays in Upcoming until you promote it.<br>3. **ƒ formula.** A rule can take a percentage of other rules' amounts, like tax on your pay.<br>4. **The ⋮ menu.** Edit or delete your bill. To skip one month or change one month's amount, pick view in upcoming. |
| `/plan?tab=budget` | How this period is going | Your budget for this period. | 1. **The period.** It takes the name of the month that holds most of its days.<br>2. **The bar.** █ is spent, ░ is the rest of the budget. Committed shows in the hero above and lowers what's left.<br>3. **The ⋮ menu.** Edit budget changes the amount or its scope: every month, every month of that name, or this month only. |
| `/plan?tab=forecast` | Where your balance is heading | Your balance, period by period, if things go as planned. | 1. **The projection** assumes your bills and planned items happen, and every budget is spent in full.<br>2. **Each tooth** runs from one pay to the next: spending pulls the line down, income lifts it. |
| `/accounts` | What you own and owe | Where your money sits. | 1. **Balance.** What this account holds now: the amount you typed, changed by every entry since.<br>2. **Set aside · free.** Money set aside for goals stays in the account. Free is the rest.<br>3. **Over.** Your goals hold more than this account has. Release some from a goal, or reconcile if the balance is wrong.<br>4. **Reconcile.** Out of step with your bank? Type the balance your bank shows today. The app books the difference as one Reconciliation entry.<br>5. **The ⋮ menu.** Edit the account, or delete one that's empty: zero balance, nothing logged, planned or repeating.<br>6. **Net worth.** Everything you own minus what you owe. |
| `/plan?tab=year` | The whole year's budget | Every month of the year, by category. | 1. **The year.** Step to last year or next.<br>2. **A month.** Click it to change that month's amount, like more for gifts in December.<br>3. **The marks.** Plain is every month (default). ↻ is every month of that name. • is this month only.<br>4. **No budget yet.** Expense categories without an amount. |
| `/plan?tab=analytics` | Where it went | Where your money went, by category and over time. | 1. **Range.** month is the current period; year to date and 12 months follow calendar months.<br>2. **By category.** What each category took, biggest first.<br>3. **In vs out.** Income and spending, month by month. The current month is marked.<br>4. **Largest items.** The single entries that moved the period most. |
| `/plan?tab=goals` | What you're saving for | Your goals and the money set aside for them. | 1. **New goal.** A target, an optional date, and the accounts that hold it.<br>2. **A goal.** Open it for its history, pace and where the money sits.<br>3. **The ⋮ menu.** Set aside moves money onto the goal from an account; release frees it. Edit, reorder, archive or delete here too.<br>4. **The shelf.** One loaf for every goal you've reached. It stays when you archive the goal. *(starter only)*<br>5. **Archived.** Goals you put away; bring one back from its menu. |
| `/goals/{goal_id}` | One goal up close | How far, where, and how fast. | 1. **How far.** Set aside so far, against the target.<br>2. **Held in.** Which accounts the money sits in. It stays there; the goal only earmarks it.<br>3. **Pace.** What a month needs to hit the date, and how you're doing.<br>4. **History.** Every time you set money aside or released it. Fix or delete one from its menu.<br>5. **Set aside, release, edit, archive.** To delete a goal, use its ⋮ menu on Goals. |
| `/ledger?view=upcoming` | What's still to come | Planned items and the next dates of your rules. | 1. **The period.** Step through periods, or open the picker to pick a range or show all.<br>2. **Overdue.** Stays on top until you promote it, link it with paid by existing, skip it (a rule's date) or delete it (a planned item).<br>3. **Promote.** Turns a row into a happened entry. The due date and amount are filled in; change them if needed.<br>4. **The ⋮ menu.** Paid by existing links an entry you already logged. Override this month changes the amount; skip this month drops it.<br>5. **Tags.** ƒ: the amount comes from a formula. ↻: this date has an override.<br>6. **Type.** Filter to planned items, rules, or overridden dates. |
| `/ledger/recently-deleted` | Deleted, not gone | What you deleted in the last 90 days: entries, planned items, rules and categories. Ended rules stay listed. | 1. **90 days.** After that, it leaves this list and can't be restored.<br>2. **Deleted.** When you deleted each one.<br>3. **Restore.** Puts it back where it was. |
| `/settings?tab=categories` | What you earn and spend on | Your categories, grouped by type. | 1. **Expense.** What you spend on. Budgets are set on these.<br>2. **Income.** Money coming in. One of these can start your periods; the guide asks you soon.<br>3. **System.** Two fixed categories: Transit for money moved between your accounts, Reconciliation for balance corrections. You can't rename or delete them.<br>4. **Income anchor.** The paydays of one income category start your periods. Before the first payday, a period starts on the 1st. |
| `/settings?tab=prefs` | Your preferences | How the app looks, your starter, and the guide. | 1. **Theme.** System follows your device; light or dark fixes it.<br>2. **{name}.** Rename your starter, or hide it everywhere. Your data stays either way. *(starter only)*<br>3. **Guide.** Take the guide or one chapter again, or resume where you paused.<br>4. **Workspace.** Base currency and timezone are set for the whole app. |
| `/settings?tab=fx` | Other currencies | Exchange rates for accounts in another currency. | 1. **Rates.** Accounts in another currency count in your base currency at these rates.<br>2. **As of.** Spending uses the rate from each entry's own day, so past periods don't shift.<br>3. **Refresh.** Rates update by themselves once a day; nothing to do here. |
| `/settings/security` | Signing in safely | Your password, passkeys and signed-in devices. | 1. **Password.** Change it any time. Your other devices are signed out; this one stays signed in.<br>2. **Passkeys.** Sign in with your face or fingerprint, no password. Add one on each device, like your phone.<br>3. **Sessions.** Every device signed in. Sign one out if you don't recognise it. |
| `/settings/users` | Who else uses it | The people who use this app, and their roles. | 1. **Add user.** Makes the account now and shows a one-time password to hand over.<br>2. **Invite by email.** Sends a link; they pick their own password.<br>3. **Role.** Admins manage users; members don't see this page.<br>4. **The ⋮ menu.** Edit name or role, reset a password, or delete a user. Each person's money stays their own. *(admin only)* |
| `/settings/feedback` | Your reports | What you've sent us, and our replies. | 1. **Send feedback.** A bug or an idea, with a picture of the page if you like. Also in the ⋮ menu on every page.<br>2. **A report.** Open it to see the replies.<br>3. **Status.** Open, planned or fixed, kept up to date for you. |

### Overlay tours

| Overlay | Top line | Title | Points |
| --- | --- | --- | --- |
| `starter-drawer` | your starter | {name}, up close | 1. **{name}'s mood.** Rises when you keep the app up to date, sinks when it's left alone. Never because of how much you spend.<br>2. **Recent feeds.** What fed {name} lately.<br>3. **Getting set up.** First things to do in the app. The guide walks you through them.<br>4. **Milestones.** Bigger moments, like the first goal you reach. |
| `paid-by` | paid by existing | Already paid it? | 1. **Find it.** Search the entries you already logged.<br>2. **Pick one.** Entries closest in amount, then date, come first. Linking marks this item paid, so nothing counts twice.<br>3. **Not logged yet?** Close this and promote the item instead. |
| `new-entry` | new entry | One dialog for every entry | 1. **Kind.** Happened is money that already moved. Planned is a one-off still to come. Repeats saves a rule, like rent.<br>2. **Direction.** The category sets it: expense, income, or Transit for a transfer between your accounts.<br>3. **The amount.** Type it as a plain number; the category decides in or out. Press N on any page to open this dialog. |
| `feedback` | send feedback | Tell us what you found | 1. **Type.** A bug, or a feature you'd like.<br>2. **Where.** Filled in with the page you came from; change it if needed.<br>3. **Attach this page.** A picture of the page with amounts, names and notes masked. Replies show in Settings › Feedback. |

### Lines of the card frame, notices, dialogs and menus

| Constant | Text |
| --- | --- |
| `guide_copy.TAKE_ME_BACK` | take me back |
| `guide_copy.LABEL_BACK` | back |
| `guide_copy.LABEL_SKIP` | skip |
| `guide_copy.LABEL_NEXT` | next |
| `guide_copy.LABEL_PAUSE` | pause |
| `guide_copy.LABEL_FINISH` | finish |
| `guide_copy.LABEL_KEEP_GOING` | keep going |
| `guide_copy.DIALOG_CANCELLED` | The dialog's closed, nothing was saved. |
| `guide_copy.CLOSED_UNSAVED` | Closed without saving. Press {control} when you're ready. |
| `guide_copy.SAVE_FAILED` | Not saved: the app couldn't reach the server. Try again; the step stays open. |
| `guide_copy.FED_LINE` | {fed} · {name} is fed |
| `guide_copy.TASK_KEY_THEME` | theme |
| `guide_copy.TASK_THEME` | pick a theme |
| `guide_copy.TASK_NAME` | name {name} |
| `guide_copy.TASK_NAME_HINT` | optional |
| `guide_copy.TASK_THEME_HINT` | system now |
| `guide_copy.STEP1_PASSKEY_HINT` | Signing in on your phone too? Add a passkey in Settings › Security and skip the password. |
| `guide_copy.STEP1_BODY_STARTER` | Pick how it looks; the page changes as you choose. Then {name}'s name: keep it, or give your starter one of your own. |
| `guide_copy.STEP1_BODY_HIDDEN` | Pick how it looks; the page changes as you choose. {name} stays hidden; you can bring him back below. |
| `guide_copy.ANCHOR_CHANGE` | Change it in Settings › Categories, under income anchor. |
| `guide_copy.PAGE_TOUR_LINE` | tour · {where} |
| `guide_copy.PAGE_TOUR_ARROW` |  ›  |
| `guide_copy.LABEL_DONE` | done |
| `guide_copy.LABEL_GOT_IT` | got it |
| `guide_copy.LABEL_CLOSE` | close |
| `guide_copy.OVERLAY_STEP_PREFIX` | overlay_ |
| `guide_copy.WELCOME_BAND` | welcome |
| `guide_copy.WELCOME_TITLE` | Welcome. |
| `guide_copy.WELCOME_SUB` | Rising Dough shows where your money is, what's coming, and how much you can spend each day. It knows only what you type in; nothing connects to your bank. |
| `guide_copy.WELCOME_LEVI` | I'm a sourdough starter. I rise when you keep your money up to date and nap when you don't. |
| `guide_copy.WELCOME_START` | start the guide |
| `guide_copy.WELCOME_LATER` | later |
| `guide_copy.NOTICE_LATER` | The guide is ready when you are. You can also start it from the ⋮ menu. |
| `guide_copy.NOTICE_START` | start the guide |
| `guide_copy.NOTICE_NOT_NOW` | not now |
| `guide_copy.NOTICE_REOFFER` | The guide has {count} new {stops} since you took it: {names}. |
| `guide_copy.NOTICE_REOFFER_TAKE` | show what's new |
| `guide_copy.NOTICE_PAUSED` | Guide paused at step {number} of {total}: {step}. |
| `guide_copy.NOTICE_RESUME` | resume |
| `guide_copy.NOTICE_STOP` | stop |
| `guide_copy.PREFS_START` | start |
| `guide_copy.PREFS_START_OVER` | start over |
| `guide_copy.STOP_TITLE` | Stop the guide? |
| `guide_copy.STOP_BODY` | Everything you set up stays. The notice on Today goes away. Start again any time from Settings › Preferences or the ⋮ menu. |
| `guide_copy.STOP_KEEP` | keep going |
| `guide_copy.STOP_CONFIRM` | stop the guide |
| `guide_copy_steps.LABEL_NEXT_TO` | next: {page} |
| `guide_copy_steps.TRANSFER_UNAVAILABLE` | Moving money needs two accounts in the same currency. |
| `guide_copy_steps.TRANSFER_ONE_ACCOUNT` | You have one account. |
| `guide_copy_steps.TRANSFER_CURRENCIES` | Your accounts use different currencies. |
| `guide_copy_steps.LABEL_ADD_ACCOUNT` | add an account |
| `guide_copy_steps.ANCHOR_BODY` | A period is how long a budget lasts. Payday is a date of {category} income. Start periods on payday, and this one would run {start} – {end}. |
| `guide_copy_steps.ANCHOR_BODY_BEFORE` | A period is how long a budget lasts. Payday is a date of {category} income. Start periods on payday, and this one would run from the 1st until your first payday: {start} – {end}. |
| `guide_copy_steps.ANCHOR_CALENDAR_LINE` | Calendar months: {start} – {end}. |
| `guide_copy_steps.ANCHOR_HOW_SUMMARY` | how it works |
| `guide_copy_steps.ANCHOR_HOW` | The income anchor is the income category whose paydays start your periods. A period starts on your latest {category} payday on or before today, received or still scheduled, and ends the day before the next one. Before your first payday, it starts on the 1st of the month. With no later payday scheduled, it runs one month. A period takes the name of the month that holds most of its days. |
| `guide_copy_steps.ANCHOR_SOME_INCOME` | income |
| `guide_copy_steps.LABEL_ANCHOR` | start on payday |
| `guide_copy_steps.LABEL_CALENDAR` | keep calendar months |
| `guide_copy_steps.ANCHOR_DONE` | Your periods now start on payday. This one is {month}: {start} – {end}, {left}. |
| `guide_copy_steps.ANCHOR_DONE_BEFORE` | From now on, each period runs payday to payday. Until your first payday on {payday}, this one runs {start} – {end}. |
| `guide_copy_steps.ANCHOR_DONE_BEFORE_UNDATED` | From now on, each period runs payday to payday. Until your first payday, this one runs {start} – {end}. |
| `guide_copy_steps.ANCHOR_DONE_CALENDAR` | Your periods run by calendar month: {start} – {end}. To start them on payday later, go to Settings › Categories, under income anchor. |
| `guide_copy_steps.ANCHOR_DONE_PLAIN` | Your periods now start on payday. |
| `guide_copy_steps.ANCHOR_DONE_CALENDAR_PLAIN` | Your periods run by calendar month. To start them on payday later, go to Settings › Categories, under income anchor. |
| `guide_copy_steps.TASK_ONE_MONTH` | change one month |
| `guide_copy_steps.OPTIONAL_TOP` |  · optional |
| `guide_copy_steps.GOAL_HOW_FAR` | How far you are toward {target}. |
| `guide_copy_steps.GOAL_HOW_FAR_PLAIN` | How far you are. |
| `guide_copy_steps.ANCHOR_MISSING` | This step needs an income with a date. Add your pay now and the guide brings you back here. |
| `guide_copy_steps.LABEL_ADD_PAY` | add your pay |
| `guide_copy_steps.RULES_MISSING` | Nothing repeats yet. Add your pay or a bill first. |
| `guide_copy_steps.LABEL_ADD_RULE` | add a rule |
| `guide_copy_steps.ONE_MONTH_DONE_OVERRIDE` | Your change is in. Plan › Year marks this month only with • and every month of that name with ↻. |
| `guide_copy_steps.DAYS_LEFT_ONE` | 1 day left |
| `guide_copy_steps.DAYS_LEFT` | {days} days left |
| `guide_copy_steps.GOAL_FED_ALLOCATED` |  · Set aside |
| `guide_copy_steps.TASK_GOAL_CREATE` | create a goal |
| `guide_copy_steps.TASK_GOAL_ALLOCATE` | set money aside |
| `guide_copy_steps.TASK_OPTIONAL` | optional |
| `guide_copy_steps.GOAL_DONE_ALLOCATED` | {amount} in {account} is set aside for {goal}. Accounts shows it as set aside; the rest is free. |
| `guide_copy_steps.FINISH_LINE` | guide · done |
| `guide_copy_steps.FINISH_TITLE` | You're set up. |
| `guide_copy_steps.FINISH_BODY` | From here on, log what you spend and check Today before you buy. |
| `guide_copy_steps.FINISH_ACCOUNT` | your first account |
| `guide_copy_steps.FINISH_ACCOUNT_MORE` | {account} and {count} more |
| `guide_copy_steps.FINISH_CATEGORIES` | categories |
| `guide_copy_steps.FINISH_CATEGORIES_ONE` | 1 category |
| `guide_copy_steps.FINISH_CATEGORIES_COUNT` | {count} categories (2 or more) |
| `guide_copy_steps.FINISH_BUDGET` | a budget |
| `guide_copy_steps.FINISH_BUDGET_AMOUNT` | a {amount} budget |
| `guide_copy_steps.FINISH_LEDGER` | an entry, a transfer, your pay, a bill |
| `guide_copy_steps.FINISH_LEDGER_TRANSFER` | a transfer |
| `guide_copy_steps.FINISH_LEDGER_BILL` | a bill |
| `guide_copy_steps.FINISH_PLANNED` | a planned item |
| `guide_copy_steps.FINISH_GOAL` | a goal |
| `guide_copy_steps.FINISH_LEDGER_ENTRY` | an entry |
| `guide_copy_steps.FINISH_LEDGER_PAY` | your pay |
| `guide_copy_steps.RESUMED_NOTE` | Picked up where you left off. |
| `guide_copy_steps.UNAVAILABLE_BODY` | This step can't be done here. Skip it and go on. |
| `guide_copy_steps.ALREADY_DONE_ONE` | You already have {existing}. Add another, or go on. |
| `guide_copy_steps.ALREADY_DONE` | Your data already covers this step. Go on, or add more. |
| `guide_copy_steps.CHAPTER_DONE_TITLE` | {chapter}: done. |
| `guide_copy_steps.CHAPTER_DONE_BODY` | Next: {next_chapter}. |
| `guide_copy_steps.CHAPTER_LINE` | chapter {number} of {total} |
| `guide_copy_steps.MENU_TOUR` | tour this page |
| `guide_copy_steps.MENU_TAKE` | take the guide |
| `guide_copy_steps.MENU_TAKE_N` | resume the guide · step {n} of {total} |
| `guide_copy_steps.MENU_TAKE_AGAIN` | take the guide again |
| `guide_copy.PAGE_TOUR_WHERE` | /today → today; /ledger → ledger; /plan/rules → plan › rules; /plan?tab=budget → plan › budget; /plan?tab=forecast → plan › forecast; /accounts → accounts; /plan?tab=year → plan › year; /plan?tab=analytics → plan › analytics; /plan?tab=goals → plan › goals; /goals/{goal_id} → goal; /ledger?view=upcoming → ledger › upcoming; /ledger/recently-deleted → ledger › recently deleted; /settings?tab=categories → settings › categories; /settings?tab=prefs → settings › preferences; /settings?tab=fx → settings › currency & fx; /settings/security → settings › security; /settings/users → settings › users; /settings/feedback → settings › feedback |
| `guide_copy.CHAPTER_WHERE` | 1: accounts; 2: categories; 3: ledger; 4: ledger › upcoming; 5: rules · budget · forecast; 6: goals · today |
| `guide_copy.DIALOG_RING` | pay → kind-repeats; bill → kind-repeats; entry → kind-happened; planned → kind-planned; transfer → kind-happened |

## Waiting for #799 (v5 text that needs a fact the view does not fill yet)

| Where | v5 text | Shipped now (placeholder-free) |
| --- | --- | --- |
| Step 1 done | {account} is in, with {amount}. Have savings or cash too? Add them now; later you'll move money between two accounts. 2+ accounts: {account} and {count_more} more are in. Your net worth is {net_worth}. | Your first account is in. Its balance is your net worth for now. |
| Step 2 body and points | {n} things to know on this page. Balance: What {account} holds now ... Net worth variant: converted to {base_currency}. | A few things to know on this page. What this account holds now ... |
| Step 3 done | You have {income_count_text} and {expense_count_text}. The page has three groups: | Your categories are in. The page has three groups: |
| Step 4 done | {entry} is in Actual, Ledger's list of what happened. (expense variant: Once you set a budget, it counts as spent.) | Your first entry is in, in Actual: Ledger's list of what happened. |
| Step 5 done and point | {amount} moved from {account} to {account_2}. Both balances changed; your budget didn't. / One row, from {account} to {account_2}. | Your transfer is in. Both balances changed; your budget didn't. / One row, between your two accounts. |
| Step 6 done | {rule} repeats {cadence}. Its next date, {next_date}, is in Upcoming. (later-period variant) | Your pay repeats. Its next date is in Upcoming. |
| Step 8 done and point | {rule} repeats {cadence}. It's due next on {next_date}, in Upcoming. / Your bill. Due {next_date}. Once its category has a budget, it counts as committed. | Your bill repeats. It shows in Upcoming each time it comes due. |
| Step 9 done and points | {planned} is due {due_date}. Nothing has moved yet: it waits in Upcoming. (later-period, due-today and overdue variants); Your planned item. Due {due_relative}.; ✓ Promoted. | Your planned item is in Upcoming. Nothing has moved yet. |
| Step 10 body variant and points | Everything that repeats lives here, starting with {rule}. / {rule}'s next date. / Edit or delete {rule}. | Everything that repeats lives here, including your pay and your bill. / Your pay's next date. / Edit or delete your bill. |
| Step 11 body, done, points | Press set budget on {expense_category}; it already has spending or a bill. / {expense_category} has {amount} each period. / The period. {period_month}: {period_start} – {period_end}, payday to payday (calendar and before-first-payday variants). / {n} categories without a budget. | Press set budget on one of your expense categories. / Your budget is set. / The period. It takes the name of the month that holds most of its days. |
| Step 12 body, scope list, done | Open {expense_category}'s ⋮ menu ...; every {month} covers {month} each year. / {expense_category} has {amount} for {month} only. Plan › Year marks it •. | In a line's ⋮ menu, pick edit budget, then a scope: every month (default), every month of that name, or this month only. The narrower one wins. / Your change is in. Plan › Year marks this month only with • and every month of that name with ↻. |
| Step 15 points | Per day: ... {days_left_text}. Period bar: ... from {period_start} to {period_end}. Calendar-months and nothing-set-aside variants. | Per day: What's left in your budget, split over the days until payday. Period bar: Where you are in this period. |
| Welcome | Title "Hi, I'm {starter_name}." with the starter; guide line, chapter list, promise line, theme and name controls, hide link. | Title "Welcome." plus the intro and the starter line; the merged dialog is built by the design items. |
| Chrome | continue: {page_short}, resume: {page_short}, "You're on {page}. This step is on {step_page}.", Next: {next_chapter}, on {page}. | take me back, resume, keep going, Next: {next_chapter}. |
| Settings › Preferences › Guide | page tours on first visit, its hint, reset tours, tours seen, the reset notice; where-lines with chapter numbers. | Where-lines without the numbers; the new controls are not built. |
| Income anchor point (Categories tour) | The "set" and "not set" variants with {income_category}. | One line that reads with both choices. |
| Finish card | The plan row with {expense_category}. | Shipped rows are by the counts the view has (see Card states as shipped). |
| Placeholder-only differences | Budget tour body {period_month}; goal detail body "{goal}: how far, where, and how fast."; Year point 3 "↻ is every {month}"; FX and Preferences points {base_currency}; unavailable "This step can't be done here: {reason}."; step 4 point "{entry}, in Actual" | Budget tour body "Your budget for this period."; goal detail body "How far, where, and how fast."; "↻ is every month of that name"; "your base currency"; "This step can't be done here."; "Your entry. It's in Actual." |
| Facts and structure, owner #799 | "✓ Promoted." (planned point once promoted); "Your pay's next date." as the rule's own next-date point; Step 2 "Set aside · free" and "Over" shown only with money set aside or over (a fact the tour does not read); "Credit limit." (a liability with a limit); step 11 "{n} categories without a budget"; step 13 "Committed" none-variant | Set aside · free and Over show whenever the tour shows; Credit limit and the variants are not built. |
| Owner #805 (card states and templates) | "You skipped this step. Do it now, or go on."; "This step needs {missing}" cards for steps 6, 8 and 11 (add category / add your pay); the passkey hint on the finish card; phone-only lines (Reconcile, ⋮ menu, Promote) and step 4's "On a phone, new entry is the + at the bottom." (below 48rem only); step 9 promote task and the chapter 4 end line; the short-period date variant (period ends within 2 days); step 11 and 13 variants; tour lines "{n} things to know here.", "Nothing to show here yet. Come back after you {readiness_action}." and the Recently deleted empty state "Nothing deleted in the last 90 days." | Not drawn. |
| Owner #777 (step 7) | "Which income is your pay?" select, shown with 2+ income candidates | Not drawn. |

## Card states as shipped (#805)

| Where | Text as shipped | Code |
| --- | --- | --- |
| Skipped step, back on it | Title "You skipped this step." Body "Do it now, or go on." Buttons: do it now (primary), back, skip. `do it now` records the `redo` task for the step and shows the step's own card. | `guide_copy_steps.SKIPPED_TITLE`, `SKIPPED_BODY`, `LABEL_DO_NOW`, `TASK_KEY_REDO` |
| Finish rows | account ("{account} and {count} more" from 2 accounts), "{count} categories", the ledger parts done (an entry, a transfer, your pay, a bill), "a planned item", "a {amount} budget", the goal's name. A row is ticked once its part exists. | `FINISH_*` |
| Finish passkey hint | Under the rows, only without a passkey: "Signing in on your phone too? Add a passkey in Settings › Security and skip the password." | `guide_copy.STEP1_PASSKEY_HINT` |
| Step 4 phone line | "On a phone, new entry is the + at the bottom." On its own line under the body, below 48rem only. | `ENTRY_PHONE_LINE` |
| Step 6 without an income category | Body "Your pay needs an income category. Add one first." Button "add a category", which opens Settings › Categories. | `PAY_MISSING`, `LABEL_ADD_INCOME_CATEGORY` |
| Step 9 optional task | "promote it", aside "optional"; ticked once `promote` is recorded by `services/planned.py` `promote_to_actual` (a real promote, while the guide runs). | `TASK_PROMOTE`, `TASK_KEY_PROMOTE` |
| Step 13 route | The ripple is on the forecast tab (`/plan?tab=forecast`); the budget tab stays on path. Forward button from step 12: "next: Forecast". | `domain.guide.STEPS`, `PAGE_SHORT` |

## Differences from v5 and why

- Tokens: the code keeps the slot names the view fills (`{name}`, `{stops}`, `{start}`, `{end}`); v5's `{starter_name}`, `{steps}`, `{period_start}`, `{period_end}` are the same facts under their written names.
- The ledger tour's first point is the step's "Your entry" line; v5 has "A row." for the tour and "Your entry." for the step.
- The paused notice keeps the step title's case ("Your categories"); the re-offer names stay lowercase mid-sentence.
- The goals tour's shelf point is starter only (a loaf is a dough word, GU1.8); this moves `GUIDE_CATALOGUE_HASH`.
- "Press new entry" has no brackets: v5 names the control by its label, and the empty-state link keeps its own brackets.
- "Can I afford it?" is cut to "Type an amount for your new per-day figure. It warns you if it would use money set aside for a goal." because v5's text is 27 words, over the 25-word point limit.
- Step 3 body says "Press starter categories to start from a list, or add your own." instead of v5's "Keep the starter categories below": run decision 2026-12-25, the list sits behind the top-right button (#772).
- The "Income anchor." point is in the Categories page tour only (v5 keeps it nowhere else), so the step's done card shows three points, matching "three groups".
- The Budget page tour has no separate "Scopes." point: the scope control lives inside the edit-budget dialog, so there is no slot at rest to light. The sentence is folded into the ⋮ menu point (3). It says "every month of that name" where v5 says "every {month}" (placeholder-free, like step 12 and Year point 3), and drops "The narrower one wins." to stay within 25 words.
- The fed line reads "{fed} · {name} is fed" (v5 decision 5); `{name}` is v5's `{starter_name}`.
- Save failed reads "Not saved: the app couldn't reach the server. Try again; the step stays open."
- Step 4's body drops the phone sentence: #805 renders it below 48rem only.
