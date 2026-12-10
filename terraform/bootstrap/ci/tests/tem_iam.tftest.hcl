# T-IE02 / ADR-0171 section 5: TEM IAM for invite email. Offline (mock provider,
# plan only, no credentials). Run:
#   terraform -chdir=terraform/bootstrap/ci init -backend=false
#   terraform -chdir=terraform/bootstrap/ci test

mock_provider "scaleway" {}

variables {
  scaleway_organization_id = "00000000-0000-0000-0000-000000000001"
  prod_project_id          = "00000000-0000-0000-0000-000000000002"
  drill_project_id         = "00000000-0000-0000-0000-000000000003"
  state_admin_principals   = ["user_id:00000000-0000-0000-0000-000000000004"]
}

run "mail_identity_is_tem_send_only_on_prod" {
  command = plan

  assert {
    condition     = scaleway_iam_application.prod_mail.name == "budget-planner-prod-mail"
    error_message = "The mail identity must be the application budget-planner-prod-mail."
  }

  assert {
    condition = (
      length(scaleway_iam_policy.prod_mail.rule) == 1
      && toset(flatten([for r in scaleway_iam_policy.prod_mail.rule : tolist(r.permission_set_names)])) == toset([local.tem_send])
    )
    error_message = "The mail identity must hold exactly one rule with only the TEM send permission set."
  }

  assert {
    condition = alltrue([
      for r in scaleway_iam_policy.prod_mail.rule :
      toset(r.project_ids) == toset([var.prod_project_id]) && r.organization_id == null
    ])
    error_message = "The mail rule must be scoped to the prod project only (no organization scope)."
  }

  assert {
    condition     = scaleway_iam_api_key.prod_mail.default_project_id == var.prod_project_id
    error_message = "The mail API key must default to the prod project."
  }
}

run "ci_prod_gains_tem_domain_full_on_prod_only" {
  command = plan

  assert {
    condition = length([
      for r in scaleway_iam_policy.ci_prod.rule : r
      if contains(tolist(r.permission_set_names), local.tem_domain_full)
      && toset(r.project_ids) == toset([var.prod_project_id])
      && r.organization_id == null
      && length(r.permission_set_names) == 1
    ]) == 1
    error_message = "ci_prod must hold TEM full access in exactly one rule, on the prod project only."
  }

  assert {
    condition = alltrue([
      for r in scaleway_iam_policy.ci_prod.rule :
      !contains(tolist(r.permission_set_names), local.tem_domain_full) || toset(r.project_ids) == toset([var.prod_project_id])
    ])
    error_message = "TEM full access must never be granted outside the prod project."
  }
}

run "ci_plan_has_tem_domain_read_and_no_tem_write" {
  command = plan

  assert {
    condition = length([
      for r in scaleway_iam_policy.ci_plan.rule : r
      if contains(tolist(r.permission_set_names), local.tem_domain_read)
      && toset(r.project_ids) == toset([var.prod_project_id])
    ]) == 1
    error_message = "ci_plan must hold TEM read-only on the prod project."
  }

  assert {
    condition = alltrue([
      for n in flatten([for r in scaleway_iam_policy.ci_plan.rule : tolist(r.permission_set_names)]) :
      !startswith(n, "TransactionalEmail") || n == local.tem_domain_read
    ])
    error_message = "ci_plan must hold no TEM permission set other than read-only (no TEM write)."
  }
}

run "drill_identities_hold_no_tem" {
  command = plan

  assert {
    condition = alltrue([
      for n in flatten([for r in scaleway_iam_policy.ci_drill.rule : tolist(r.permission_set_names)]) :
      !startswith(n, "TransactionalEmail")
    ])
    error_message = "ci_drill must hold no TEM permission set (drills keep the no-op mail adapter)."
  }
}

run "notify_identity_is_tem_send_only_on_prod" {
  command = plan

  assert {
    condition = (
      scaleway_iam_application.notify.name == "budget-planner-notify"
      && length(scaleway_iam_policy.notify.rule) == 1
      && toset(flatten([for r in scaleway_iam_policy.notify.rule : tolist(r.permission_set_names)])) == toset([local.tem_send])
    )
    error_message = "The notify identity must hold exactly one rule with only the TEM send permission set."
  }

  assert {
    condition = alltrue([
      for r in scaleway_iam_policy.notify.rule :
      toset(r.project_ids) == toset([var.prod_project_id]) && r.organization_id == null
    ])
    error_message = "The notify rule must be scoped to the prod project only (no organization scope)."
  }
}
