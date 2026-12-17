# Guide copy deck

Source: canvas `Rising Dough · Guide` board `Ref-copy` (read only), with the points fixed by the tours canvas (`docs/design/specs/guide-tours.md` § Copy), which win for steps 1, 4, 5 and 9, the Today re-offer, the feedback dialog and the help rows. Voice: plain, second person, short. Dough words only in the fed line, which shows only with the starter. No exclamation marks, no "just" or "simply", no pressure. `[ new entry ]` is the header button; `·` separates parts of one string group; `{name}` is the starter's name (Levi by default).

Each row has an id the build items use. The page boards carry the final line breaks; this deck is the text.

## Entry and pause

| id | where | text |
|---|---|---|
| `entry.meet.eyebrow` | Meet Levi (starter, unchanged) | something new in the jar |
| `entry.meet.title` | same | Meet Levi. |
| `entry.meet.body` | same | A sourdough starter that feeds on good money habits. Check in, reconcile, save a little, and it rises. Leave it be and it naps. Nothing's lost. |
| `entry.meet.actions` | same | [ say hi ] · hide it |
| `entry.welcome.title` | guide welcome | Let's set things up. |
| `entry.welcome.sub` | same | About ten minutes, with your own money. |
| `entry.welcome.levi` | same (starter shown only) | + Levi comes along and gets fed at each step. |
| `entry.welcome.actions` | same | [ start the guide ] · later |
| `entry.later.body` | Today, after later | The guide is here when you want it. About ten minutes. |
| `entry.later.actions` | same | start the guide · not now |
| `entry.paused.body` | Today, paused | Guide paused at step 4 of 12 · make your own categories. |
| `entry.paused.actions` | same | resume · stop |
| `entry.stop.title` | stop confirm | Stop the guide? |
| `entry.stop.body` | same | What you've set up stays. The notice on Today goes away; the guide stays in Settings → preferences, at step 4. |
| `entry.stop.actions` | same | keep it · stop the guide |
| `entry.prefs.title` | Settings › preferences › Guide | Guide |
| `entry.prefs.count` | same | 3 of 12 steps done |
| `entry.prefs.body` | same | A walk through the app with your own data, about ten minutes. Take all of it, or one chapter. |
| `entry.prefs.actions` | same | take · again · resume at step 4 · start over |
| `entry.shortcuts.rows` | shortcuts sheet | guide · new · tour this page · take the guide |
| `entry.reoffer.body` | Today re-offer (tours) | The guide has three new stops since you took it: upcoming, rules and goals. About three minutes. (the list of stops comes from the changed catalogue entries) |
| `entry.reoffer.actions` | same | show me what's new · not now |
| `entry.help.rows` | help menu (tours) | tour this page · take the guide · n of 12 · take the guide again |
| `entry.feedback.types` | feedback dialog (tours) | bug · feature (the attach line follows the shipped hint: amounts, names and notes masked) |

## Card

| id | where | text |
|---|---|---|
| `card.topline` | every step | 7/12 · log what happens · pause (`n/12 · chapter`; chapter scope: `2/3 · give it a shape`) |
| `card.actions` | every step | back · skip · next (outline buttons; a step that waits for the user has no primary) |
| `card.fed` | when a milestone is fed | First entry · Levi's fed (shown only when it happens, only with the starter) |
| `card.fed.renamed` | renamed starter | First entry · Bułka's fed (the line uses the name from preferences) |
| `card.pill` | dialog open below 1200 px | guide · 7/12 ⌃ |
| `card.unavailable` | step the user cannot do | Only an admin can add categories in this workspace. Ask yours, or carry on: budgets work with the categories you already have. · skip this step (the reason string is per step) |
| `card.already-done` | step already true when reached | You already have one: mBank Checking. Add another, or move on. |
| `card.anchor.not-now` | step 5 done card | not now |

## States and errors

| id | where | text |
|---|---|---|
| `err.account.name` | field error | ▲ give the account a name |
| `err.password.match` | field error | ▲ doesn't match the new password |
| `err.amount.format` | field error | ▲ use a full amount, like 1,200.00 |
| `err.category` | field error | ▲ pick a category |
| `err.amount.zero` | field error | ▲ the amount can't be 0.00 |
| `err.save.alert` | save failed, dialog | ▲ Couldn't save. Check your connection and try again; what you typed is still here. |
| `err.save.action` | same | [ try again ] |
| `err.save.card` | same, card | Not saved yet, so the step stays open. Try again when you're back online. |
| `err.password.card` | password, card | Nearly. The two new passwords have to match. |
| `state.reopened` | reopened | Picking up where you left off. Groceries has a budget; rent and eating out are still open. One is enough to move on. |
| `state.off-path` | off the path | You're on Accounts; this step is on Plan → budget. Look around as long as you like, the guide waits. · take me back |
| `state.dialog-cancelled` | dialog cancelled | No account yet. The dialog's closed, nothing was saved. Press + new account when you're ready. |
| `state.existing` | existing user | You've been using the app, so steps 1 to 7 were already done and are ticked. This is the first one left: … |
| `state.chapter.line` | chapter done | chapter 3 of 6 · done |
| `state.chapter.title` | same | That's give it a shape. |
| `state.chapter.body` | same | Next is log what happens, in the Ledger. Take it now or later from Settings → preferences. |
| `state.chapter.actions` | same | done for now · next chapter |

## Steps

Step 1 follows the tours canvas: no password task, the passkey is an optional hint.

| id | text |
|---|---|
| `step01.body` | Pick how it looks; the page changes as you choose. Then Levi's name: keep it, or give your starter one of your own. |
| `step01.tasks` | pick a theme · name Levi (optional) · keep these |
| `step01.passkey-hint` | Signing in on your phone too? A passkey in Settings › security saves typing the password. Optional, any time. |
| `step01.done` | Done. You can change any of it later in Settings. |
| `step01.levi-hidden` | Levi's hidden. It won't show anywhere, and the guide carries on without it. |
| `step02.body` | Accounts are where your money actually sits: a bank account, savings, cash, a credit card. Start with the one you pay from most. The opening balance is what it holds today. |
| `step02.dialog` | Name it the way your bank does, so it's easy to match when you reconcile. |
| `step02.done` | Your first account is in. Its balance is your net worth for now. |
| `step03.pins` | Balance · Trend · Transactions · Reconcile: type in what your bank says; the difference becomes one adjustment. Once a week keeps things true. · Net worth (six pins on the accounts tour; the final lines are on the page boards) |
| `step04.body` | Categories are what you spend on and earn from. The app keeps two of its own for moving money; add the ones you actually think in. Three to five is plenty. We'll use Groceries, Rent, Eating out and Salary from here on. |
| `step04.pins` | Expense · Income · System (Reconciliation for adjustments, Transit for moves between your accounts) · the income anchor |
| `step05.do` | Everything that moves money goes in through [ new entry ], top right. Press it now; the next card says which kind to pick. |
| `step05.dialog` | This is [ new entry ], the way anything gets in. It has three kinds: happened, planned and repeats. You'll use all three. Add your salary as a repeating income… |
| `step05.done.offer` | Salary repeats on the 7th, so it's in Upcoming now. Your periods still run by calendar month. Start them on payday instead? Then the first is 7 nov → 7 dec, 17 days left. |
| `step05.done.anchor-label` | use Salary to start your periods · not now |
| `step05.done.set` | Your periods now start on the 7th. The first is November: 7 nov → 7 dec, 17 days left. |
| `step06.body` | Give each category a monthly amount. It doesn't have to be right; you'll see by the end of the period. |
| `step06.pins` | the period · the bar · override |
| `step07.body` | Same [ new entry ] as for your salary, this time the happened kind… On your phone it's the + at the bottom. |
| `step07.dialog` | Minus means money out. The date defaults to today. |
| `step08.do` | Something coming up once, like a dinner or a dentist? Press [ new entry ] again and pick planned. |
| `step08.dialog` | The planned kind is for something you know is coming, once… |
| `step08.done` | On the day, press promote and it becomes a real entry. |
| `step09.do` | Last one in the Ledger: something that goes out every month. Press [ new entry ] and pick repeats. (the ring is on + new rule on Plan › Rules, which opens new entry with repeats preselected) |
| `step09.dialog` | Repeats, like your salary, but money going out: rent, subscriptions, a loan… |
| `step09.fed` | none (On repeat is fed at step 5) |
| `step10.body` | Spent · Committed · Left · Open forecast to see the same payments as a balance over time. |
| `step11.body` | Optional. An envelope earmarks money in an account for one thing… |
| `step11.done` | goal line: 4,500.00 to go; a date shows once there is a saving pace |
| `step12.pins` | Per day · The period bar · Can I afford it? · Upcoming · finish |
| `finish.title` | You're set up. |
| `finish.body` | five ticks · From here on: log what you spend, and look here before you buy something big. |
| `finish.action` | done |

The step titles and the lines marked `…` are cut at the ellipsis on Ref-copy; their full text is on the step boards (`pages/steps/`), which win for line breaks and the rest of the sentence.
