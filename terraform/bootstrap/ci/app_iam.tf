# T-D103 / ADR-0104: the env stacks' IAM identities live here, so no CI key needs
# IAMManager. Prod resources were imported from the prod state (keys unchanged,
# cloud-init unchanged); drill was created here. The env stacks receive the ids and
# keys as GitHub environment secrets (APP_*, RESTORE_READER_APPLICATION_ID).

# Litestream + first-boot identity per env (moved from terraform/modules/iam).
module "app_prod" {
  source = "./modules/app_iam"

  name_prefix         = "budget-planner-prod"
  scaleway_project_id = var.prod_project_id
}

module "app_drill" {
  source = "./modules/app_iam"

  name_prefix         = "budget-planner-drill"
  scaleway_project_id = var.drill_project_id
}

# Read-only identity for the restore drill (moved from terraform/modules/restore_reader).
module "restore_reader" {
  source = "./modules/restore_reader"

  name_prefix         = "budget-planner-prod"
  scaleway_project_id = var.prod_project_id
}

# T-IE02 / ADR-0171 section 5: send-only identity for invite email (Scaleway TEM).
# Least privilege: only the TEM send permission set, on the prod project only; it
# cannot read TEM logs, manage domains or touch storage. The secret key is returned
# only at creation: copy it at once to the GitHub `prod` environment secret
# MAIL_SCW_SECRET_KEY (T-IE02b #514); otherwise replace the key with -replace=.
resource "scaleway_iam_application" "prod_mail" {
  name        = "budget-planner-prod-mail"
  description = "Send-only identity for invite email via Scaleway TEM (prod). ADR-0171."
}

resource "scaleway_iam_policy" "prod_mail" {
  name           = "budget-planner-prod-mail"
  description    = "TEM send only, prod project only (ADR-0171 section 5)."
  application_id = scaleway_iam_application.prod_mail.id

  rule {
    project_ids          = [var.prod_project_id]
    permission_set_names = [local.tem_send]
  }
}

resource "scaleway_iam_api_key" "prod_mail" {
  application_id     = scaleway_iam_application.prod_mail.id
  description        = "Prod app: send invite email via TEM (GitHub prod secret MAIL_SCW_SECRET_KEY, ADR-0171)"
  default_project_id = var.prod_project_id

  # Scaleway sets a 1-year default expiry when expires_at is unset; ignore it so
  # plans stay clean (same as the Litestream key in modules/app_iam).
  lifecycle {
    ignore_changes = [expires_at]
  }
}

# Outputs kept next to the identity (read with `terraform output -raw <name>`).
output "prod_mail_application_id" {
  description = "Prod mail application id (not secret)."
  value       = scaleway_iam_application.prod_mail.id
}

output "prod_mail_secret_key" {
  description = "Prod mail secret key -> GitHub environment prod, secret MAIL_SCW_SECRET_KEY."
  value       = scaleway_iam_api_key.prod_mail.secret_key
  sensitive   = true
}

output "prod_mail_key_expires_at" {
  description = "Expiry of the prod mail API key (Scaleway sets a 1-year default)."
  value       = scaleway_iam_api_key.prod_mail.expires_at
}
