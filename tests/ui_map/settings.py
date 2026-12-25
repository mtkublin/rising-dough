"""Settings surface: categories, currency, preferences, security, users."""

from __future__ import annotations

from tests.ui_map.locator import Locator, by_id, label, role

# --- shell of every settings page ---
tabs = role("tablist")
tab_any = role("tab").inside(tabs)
panel = by_id("main")
any_link = role("link")
heading = role("heading", level=1)
security_heading = role("heading", "Security", level=1)
users_heading = role("heading", "Users", level=1)
preferences_heading = role("heading", "Preferences")
fx_heading = role("heading", "FX cache")

# --- categories (T-UR13: handoff pages/settings/categories and the category dialogs) ---
new_category = role("link", "+ new category")
create_category = role("button", "create category")
any_category_row = by_id("category-", prefix=True)
category_slot = by_id(
    "settings-categories"
)  # the list region that refetches on settings-categories-stale
category_form = role("dialog", "category")  # the new / edit category dialog


def category_usage_link(text: str) -> Locator:
    """The "N planned" / "N rules" link of the edit dialog's locked-direction line."""
    return role("link", text, exact=True).inside(category_form)


category_name = label("name", exact=True)
category_default_colour = label("default colour")
category_expense = label("\u2193 expense")
category_income = label("\u2191 income")
income_anchor = label("income anchor")
anchor_calendar_option = role("option", "calendar months", exact=True)
starter_categories = role(
    "link", "starter categories", exact=True
)  # the opener beside new category
starter_dialog = role("dialog", "starter categories")
flash_error = role("alert").inside(
    by_id("flash-region")
)  # the one message of a refused starter submit
starter_offer = by_id("starter-offer")
starter_picks_error = by_id("field-picks-error")


def starter_name_field(element_id: str) -> Locator:
    """A starter row's name input, by its id (the tick's ``aria-labelledby`` target)."""
    return by_id(element_id)


starter_pick_any = role("checkbox").inside(starter_dialog)
starter_add = role("button", "add these").inside(starter_dialog)


def starter_pick(name: str) -> Locator:
    """The tick of one starter row ("keep Salary")."""
    return role("checkbox", f"keep {name}", exact=True).inside(starter_dialog)


archive_dialog = role("alertdialog")
archive_confirm = role("button", "archive", exact=True).inside(archive_dialog)
modal_root = by_id("modal-root")
section_headings = role("heading", level=2)  # Expense, Income, System group titles

# --- security page (T-UR14: handoff pages/settings/security, security--error) ---
password_form = by_id("password-form")
current_password = label("current password", exact=True)
new_password = label("new password", exact=True)
confirm_password = label("confirm new password", exact=True)
change_password_button = role("button", "Change password")
save_and_continue = role("button", "Save and continue")
sign_out_instead = role("button", "Sign out instead")
password_summary = by_id("pw-summary")
forced_banner = role("note", "Your password needs rotating")
passkeys = role("region", "Passkeys", exact=True)
sessions = role("region", "Active sessions", exact=True)
session_signout = role("button", "Sign out")
passkey_label = label("label")
add_passkey = role("button", "Add passkey")

# --- users admin (T-UR14: handoff pages/settings/users and the edit-user, delete-user overlays) ---
users_table = by_id("users-table")
new_password_toast = by_id("new-password-toast")
new_password_value = by_id("new-password-value")
edit_form = role("dialog", "edit user")
edit_save = role("button", "save").inside(edit_form)
reset_dialog = role("alertdialog", "reset")
reset_confirm = role("button", "reset password").inside(reset_dialog)
delete_confirm = role("button", "delete user").inside(role("alertdialog", "delete"))
one_time_dialog = role("dialog", "one-time password")
one_time_done = role("button", "done").inside(one_time_dialog)
user_email = label("email", exact=True)
user_name = label("name", exact=True)
user_is_admin = label("admin", exact=True)
delete_dialog = role("alertdialog", "delete")
delete_blocked = role("alertdialog", "can't delete")
add_errors = by_id("error-summary")
add_user_link = role("link", "+ add user")
add_user_dialog = role("dialog", "add user")
add_user_email_error = by_id("au-email-error")
add_user_submit = role("button", "[ add user ]").inside(add_user_dialog)
create_invite_link = role("link", "+ invite by email")
create_invite_dialog = role("dialog", "invite by email")
invite_email_field = label("email", exact=True).inside(create_invite_dialog)
invite_role_admin = label("admin", exact=True).inside(create_invite_dialog)
invite_submit = role("button", "[ send invite ]").inside(create_invite_dialog)
invite_email_error = by_id("iu-email-error")
invite_link_dialog = role("dialog", "invite link")
invite_link_value = by_id("invite-link-value")
invite_mail_result = by_id("invite-mail-result")
invite_copy_button = role("button", "copy", exact=True).inside(by_id("invite-link-box"))
revoke_invite_dialog = role("alertdialog", "revoke the invite")
revoke_invite_confirm = role("button", "revoke", exact=True).inside(revoke_invite_dialog)
any_invite_row = by_id("invite-row-", prefix=True)
flash_success = role("status")
flash_error = role("alert")
flash_error_region = by_id("flash-region")  # styled rd-flash--error fragment (T-UR20a F1)
flash_error_close = role("button", "Dismiss").inside(flash_error_region)


def password_error(field_name: str) -> Locator:
    return by_id(f"{field_name.replace('_', '-')}-error")


def tab(name: str) -> Locator:
    return role("tab", name).inside(tabs)


def category_row(category_id: int) -> Locator:
    return by_id(f"category-{category_id}")


def edit_category(category_id: int) -> Locator:
    return role("link", "edit", exact=True).inside(category_row(category_id))


def archive_category(category_id: int) -> Locator:
    return role("link", "archive", exact=True).inside(category_row(category_id))


def user_row(user_id: int) -> Locator:
    return by_id(f"user-row-{user_id}")


def remove_user(name: str) -> Locator:
    return role("menuitem", "delete user").inside(role("row", name))


def reset_user(name: str) -> Locator:
    return role("menuitem", "reset password").inside(role("row", name))


def user_menu(name: str) -> Locator:
    """The row-menu button of a user row (not on your own row)."""
    return role("button", "Row menu").inside(role("row", name))


def edit_user_item(name: str) -> Locator:
    return role("menuitem", "edit user").inside(role("row", name))


def passkey_remove(name: str) -> Locator:
    return role("button", f"Remove passkey {name}")


# --- T-UT08b: category form, FX tab, preferences, toast undo ----------------
form_name = category_name.inside(category_form)
form_income = category_income.inside(category_form)
form_expense = category_expense.inside(category_form)
form_create = create_category.inside(category_form)
edit_form_save = role("button", "save").inside(category_form)
edit_form_name = category_name.inside(category_form)
fx_table = role("table", "Cached FX rates")


def fx_row(pair: str) -> Locator:
    """A cached-rate row by its ``EUR → PLN`` pair text."""
    return role("row", pair).inside(fx_table)


pref_terms = role("term").inside(panel)
pref_values = role("definition").inside(panel)
prefs_panel_heading = role("heading", "Workspace", level=2)
theme_group = role("group", "theme")


def theme_option(value: str) -> Locator:
    """One of the system / light / dark buttons in the Appearance card (T-UR27)."""
    return role("button", value, exact=True).inside(theme_group)


def invite_row(invite_id: int) -> Locator:
    return by_id(f"invite-row-{invite_id}")


def invite_menu_item(label_text: str, invite_id: int) -> Locator:
    return role("menuitem", label_text).inside(invite_row(invite_id))


def anchor_option(name: str) -> Locator:
    return role("option", name, exact=True).inside(income_anchor)


# --- T-UR97: keyboard map (tab strip) ---------------------------------------
settings_tabs = role("tablist", "Settings", exact=True)


def settings_tab(label: str) -> Locator:
    """A settings tab by its accessible name (``Categories``, ``Currency & FX``, ...)."""
    return role("tab", label, exact=True).inside(settings_tabs)


# --- landmarks (A11YHERO: axe landmark-unique) ---
any_region = role("region")

# --- Settings feedback tab, Your reports (T-FB24a) ---
reports_box = role("region", "Your reports", exact=True)
report_row = role("link").inside(reports_box)  # one link per report
reports_alert = role("alert").inside(reports_box)
send_feedback = role("link", "[ send feedback ]", exact=True)
try_again = role("link", "try again", exact=True)

# --- Settings feedback, one report in the read-only dialog (T-FB24b) ---
report_dialog_any = role("dialog")
report_dialog_close = role("button", "Close", exact=True).inside(report_dialog_any)

# --- starter card of Preferences (S1.9; handoff goals-starter pages/settings/preferences) ---
starter_group = role("radiogroup")  # the shown / hidden switch (the handoff's group is "Levi")
starter_form = by_id("starter-form")
starter_name = label("name", exact=True).inside(starter_form)
starter_status = by_id("starter-status")
starter_name_error = by_id("starter-name-error")

# --- Guide section of Preferences (T-UG16, board settings-preferences-guide) ---
guide_section = by_id("guide-prefs")
guide_take = role("button", "take", exact=True).inside(guide_section)
guide_again = role("button", "again", exact=True).inside(guide_section)
guide_start_over = role("button", "start over", exact=True).inside(guide_section)
guide_start = role("button", "start", exact=True).inside(guide_section)
guide_resume = role("button", "resume at step").inside(guide_section)


def starter_option(value: str) -> Locator:
    """The shown / hidden option of the Starter card."""
    return role("radio", value, exact=True).inside(starter_form)
