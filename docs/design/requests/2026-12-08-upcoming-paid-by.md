# Upcoming: paid by existing, unlink, future skip and category links

- Date: 2026-12-08 · Status: accepted
- Canvas: https://claude.ai/artifact/JAjAyWFFX1mg8ZEwpjMWNA (artboards, dark and `.light` copy of each: UpcomingPaidBy, UpcomingLinked, CategoryLinks, UpcomingPhoneLink, UpcomingEmpty; `upcoming--empty` and `rules--empty` are the two states on UpcomingEmpty)

## Problem

The Upcoming canvas was drawn before decisions D6, D7 and D9 of feature #474 were taken. As drawn it has:

- no "paid by existing…" picker, so a recurring or planned payment entered as a normal transaction stays overdue until it is skipped (the overdue noise named in #474);
- no unlink for a row promoted by link, and no linked-row sub line naming the transaction it was paid by;
- no skipped future row with undo (today a skip is deleted, `services/recurring.py:358`, and D6 keeps it);
- no "N planned" / "N rules" links in the category dialog or the account-delete dialog (D9);
- no empty states for Ledger › Upcoming and Plan › Rules.

## Proposal

Each board below is drawn in dark and light. The operator agreed all of them on the canvas on 2026-12-08 (see Operator decision).

- **UpcomingPaidBy: picker dialog on Ledger › Upcoming** (`paid by existing · <item>`, 560 px). Hero shows the item's amount, due date, account, cadence and overdue days. Candidates are transactions on the same account and direction, not yet linked, within ±15 days of the due date, closest amount first, one selectable (radio). Each candidate shows date, description, reference, account, amount and the difference to the item ("same amount", "50.00 less"). Four states:
  - candidates (default list, `[ link ]` enabled once one is picked);
  - search narrows the window ("1 of 5 in the window match “rent”");
  - empty: "No transaction within 15 days." with a "promote instead" action;
  - error: an alert says the chosen transaction was linked to another item a moment ago, and the list is refreshed.
  
  The same board shows the row menus opened from ⋮ (recurring not promoted: override, skip, paid by existing…, edit rule, open in rules; planned not promoted: edit, paid by existing…, delete; promoted by link: view transaction, edit rule, unlink) and two toasts: "linked to … · undo" and "unlinked · pending again · undo". Follows **D7** (paid by existing, unlink, transaction amount wins) and **D6** (skip, undo in the menus).
- **UpcomingLinked: full Ledger › Upcoming page** (dark and light). Shows:
  - a promoted-by-link row (Rent, "✓ linked · view"), whose sub line reads "paid by BLIK · landlord, fri 16 oct · planned −1,900.00" and whose amount is the transaction's, with its ⋮ menu open at unlink (**D7**);
  - a skipped future row (Subscriptions, 05 Nov, struck through, "– skipped · undo", ⋮ menu with undo skip, edit rule, open in rules) (**D6**);
  - the hero note counting linked and skipped items, and the overdue group pinned on top.
- **CategoryLinks: category dialog and account-delete dialogs** (**D9**). The category dialog's usage line becomes links: "2 planned" to Ledger › Upcoming and "3 rules" to Plan › Rules, filtered to the category. The account-delete refusal shows "view planned items" and "view recurring rules" when both remain, and only "view recurring rules" when rules alone remain (F2.8).
- **UpcomingPhoneLink: phone (375 px) action sheets and picker** (**D7**). The action sheet of an overdue recurring row starts with promote, then "paid by existing…", override, skip, edit rule, open in rules, cancel. The action sheet of a promoted-by-link row offers view transaction, edit rule, unlink, cancel. The picker opens full width with a compact candidate list.
- **UpcomingEmpty: empty states.** Ledger › Upcoming with nothing in the period (`upcoming--empty`): "Nothing planned or repeating in oct.", with new entry and show all →. Plan › Rules with no rules (`rules--empty`): "No recurring rules.", with new entry. These follow the Upcoming and Rules structure of #474; no new decision.

## Scope impact

- Requirements amended on 2026-12-08 (#474) that these boards implement: F1.6 (category usage links), F2.8 (account-delete refusal links, D9), F3.6 (per-occurrence overrides, skip kept, D6), F3.9 (skip per occurrence and undo, D6).
- The D7 linking requirement is **F3.12k** "Manual link, 'paid by existing…' (decision D7)", with the row actions in **F3.12i**, the states in **F3.12c**, and the Upcoming range and layout in **F3.12** to **F3.12m**.
- Feature #474 (Ledger › Upcoming and Plan › Rules).
- Plan tasks #478 (this request), #479, #480, #495, #493, #498.
- No §3.8 item is pulled in. Automatic matching of transactions to occurrences stays out of scope (#474, out-of-scope list); only manual linking is in.

## Operator decision

accepted 2026-12-08, issue #478. Operator agreed every board in the canvas comment threads: https://github.com/mtkublin/rising-dough/issues/478#issuecomment-7531642395
