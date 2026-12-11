# ----------------------------------------------------------------------------
# Operator-supplied inputs (declared in envs/<env>/terraform.tfvars).
# ----------------------------------------------------------------------------

variable "env" {
  description = "Deployment environment. One of 'drill' or 'prod'. Drives naming + state key."
  type        = string

  validation {
    condition     = contains(["drill", "prod"], var.env)
    error_message = "env must be either 'drill' or 'prod'."
  }
}

variable "break_glass_ssh_cidrs" {
  description = "Drill-only, temporary: CIDRs allowed public SSH (TCP 22) to debug a failed boot when Tailscale does not come up (T-D81, ADR-0094). Must be empty unless env = drill; remove after debugging."
  type        = list(string)
  default     = []

  validation {
    condition     = alltrue([for c in var.break_glass_ssh_cidrs : can(cidrhost(c, 0))])
    error_message = "Every break_glass_ssh_cidrs entry must be a valid CIDR, e.g. 203.0.113.7/32."
  }

  validation {
    condition     = length(var.break_glass_ssh_cidrs) == 0 || var.env == "drill"
    error_message = "break_glass_ssh_cidrs is drill-only (env must be 'drill')."
  }
}

variable "break_glass_console_password" {
  description = "Drill-only, temporary: generate a password for the operator user so it can log in on the Scaleway serial console to debug a failed boot (T-D84, ADR-0094). SSH password login stays disabled. Must be false unless env = drill."
  type        = bool
  default     = false

  validation {
    condition     = !var.break_glass_console_password || var.env == "drill"
    error_message = "break_glass_console_password is drill-only (env must be 'drill')."
  }
}

variable "boot_log_upload" {
  description = "Drill-only, temporary: upload boot diagnostics (cloud-init logs, journal, dmesg, ...) from the VM to the drill bucket under boot-logs/ from cloud-init bootcmd (T-D86, ADR-0094). Must be false unless env = drill."
  type        = bool
  default     = false

  validation {
    condition     = !var.boot_log_upload || var.env == "drill"
    error_message = "boot_log_upload is drill-only (env must be 'drill')."
  }
}

variable "drill_expires_at" {
  description = "Drill-only (T-D90, ADR-0099): RFC3339 UTC expiry of the drill environment, recorded as the server tag `expires-at=<value>` so the sweeper can read it from the Scaleway API without state access. Empty = no tag. Must be empty unless env = drill."
  type        = string
  default     = ""

  validation {
    condition     = var.drill_expires_at == "" || var.env == "drill"
    error_message = "drill_expires_at is drill-only (env must be 'drill')."
  }

  validation {
    condition     = var.drill_expires_at == "" || can(regex("^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$", var.drill_expires_at))
    error_message = "drill_expires_at must be an RFC3339 UTC timestamp like 2026-11-07T18:30:00Z."
  }
}

variable "admin_email" {
  description = "Email address of the bootstrap admin user (ADR-0061 §3). Used by the app's startup bootstrap routine. Required on prod; a drill may leave it empty (T-UR22, ADR-0134 §9): the app then starts without a bootstrap admin and /setup opens once setup_token_hash is set."
  type        = string
  default     = ""

  validation {
    condition     = can(regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$", var.admin_email)) || (var.env == "drill" && var.admin_email == "")
    error_message = "admin_email must be a valid email address (empty only for env 'drill')."
  }
}

variable "setup_token_hash" {
  description = "sha256 hex of the one-time first-run setup token (ADR-0134 section 9, T-UR21a). Empty = unset, /setup stays closed. Never the token itself."
  type        = string
  default     = ""
  sensitive   = true

  validation {
    condition     = var.setup_token_hash == "" || can(regex("^[0-9a-f]{64}$", var.setup_token_hash))
    error_message = "setup_token_hash must be empty or a lowercase sha256 hex digest."
  }
}

variable "scaleway_project_id" {
  description = "Scaleway project id that owns the resources."
  type        = string
}

variable "scaleway_organization_id" {
  description = "Scaleway organization id."
  type        = string
}

variable "scaleway_region" {
  description = "Scaleway region (pl-waw places compute and storage in Warsaw)."
  type        = string
  default     = "pl-waw"
}

variable "scaleway_zone" {
  description = "Scaleway availability zone within the region."
  type        = string
  default     = "pl-waw-2"
}

variable "domain" {
  description = "Root domain under which the app is reachable (e.g. 'example.com')."
  type        = string
}

variable "subdomain_drill" {
  description = "Subdomain used for the disposable 'drill' environment."
  type        = string
  default     = "drill.budget"
}

variable "subdomain_prod" {
  description = "Subdomain used for the production environment."
  type        = string
  default     = "budget"
}

variable "managed_dns_zone" {
  description = "When true, the domain's zone already exists at Scaleway DNS (Scaleway Domains registration) and this env manages only its own A/AAAA records in it; Terraform never creates the zone (ADR-0088). When false, no DNS resources are created (operator maintains records elsewhere)."
  type        = bool
  default     = false
}

variable "dns_zone_project_id" {
  description = "Scaleway project that owns the DNS zone (the prod project, rising-dough). DNS records of every env are created there, even when the env's own resources live in another project (ADR-0092)."
  type        = string
  default     = "53175dd0-b944-489b-b05d-3f55d65d79af"

  validation {
    condition     = can(regex("^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", var.dns_zone_project_id))
    error_message = "dns_zone_project_id must be a UUID."
  }
}

variable "drill_instance_type" {
  description = "Drill only (T-D123): instance type of the drill VM. Scaleway allows one STARDUST1-S per organisation (not raisable) and prod uses it, so the drill runs on DEV1-S. Prod is pinned to STARDUST1-S (ADR-0032) and ignores this."
  type        = string
  default     = "DEV1-S"

  validation {
    condition     = can(regex("^[A-Z0-9]+(-[A-Z0-9]+)+$", var.drill_instance_type))
    error_message = "drill_instance_type must be a Scaleway commercial type such as DEV1-S."
  }
}

variable "tailnet_dns_name" {
  description = "Drill only (T-D97, ADR-0101): the tailnet's MagicDNS suffix, e.g. 'tail1234.ts.net' (admin console > DNS). The drill is tailnet-only: its hostname is budget-planner-drill.<tailnet_dns_name>, it gets no public DNS record and no public 80/443. Not a secret. Required when env = drill, must be empty on prod."
  type        = string
  default     = ""

  validation {
    condition     = var.tailnet_dns_name == "" || can(regex("^[a-z0-9]([a-z0-9-]*[a-z0-9])?\\.ts\\.net$", var.tailnet_dns_name))
    error_message = "tailnet_dns_name must look like 'tail1234.ts.net' (lowercase label + .ts.net)."
  }

  validation {
    condition     = var.env != "drill" || var.tailnet_dns_name != ""
    error_message = "tailnet_dns_name is required when env = 'drill' (ADR-0101)."
  }

  validation {
    condition     = var.env != "prod" || var.tailnet_dns_name == ""
    error_message = "tailnet_dns_name must be empty on prod (prod uses subdomain + domain, ADR-0101)."
  }
}

variable "drill_run_id" {
  description = "Drill only (T-D139, ADR-0116): numeric CI run id. When set, the drill registers on the tailnet as budget-planner-drill-<id> instead of budget-planner-drill, so every drill VM asks Let's Encrypt (via tailscaled) for a certificate for a name it has not used before. Empty keeps the fixed name. Must be empty on prod."
  type        = string
  default     = ""

  validation {
    condition     = can(regex("^[0-9]{0,20}$", var.drill_run_id))
    error_message = "drill_run_id must be digits only (it becomes budget-planner-drill-<digits>, the pattern the tailnet cleanup deletes)."
  }

  validation {
    condition     = var.env != "prod" || var.drill_run_id == ""
    error_message = "drill_run_id must be empty on prod."
  }
}

variable "app_image_ref" {
  description = "App image the host runs: `<tag>@sha256:<digest>` (ADR-0111). CI passes the build output; plans without a new image pass the current ref from state."
  type        = string

  validation {
    condition     = can(regex("^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}@sha256:[0-9a-f]{64}$", var.app_image_ref))
    error_message = "app_image_ref must be pinned by digest: <tag>@sha256:<64 hex>."
  }
}

variable "app_image_previous_ref" {
  description = "Ref the host ran before this apply (ADR-0111). CI reads it from state (`terraform output -raw app_image_ref`); empty on a first apply."
  type        = string
  default     = ""
}

variable "operator_ssh_pubkey" {
  description = "Operator's personal SSH public key (ed25519) authorised for the 'operator' sudoer account."
  type        = string
  sensitive   = true
}

variable "ci_ssh_pubkey" {
  description = "Drill-only (T-D137, ADR-0094, ADR-0111): public half of the CI SSH key (`restore-drill.yml`), added to the 'operator' user's authorized keys. Never rendered unless env = drill (main.tf local `ci_ssh_pubkey_effective`), whatever the value. Empty = not authorised."
  type        = string
  default     = ""

  validation {
    condition     = var.ci_ssh_pubkey == "" || can(regex("^ssh-ed25519 [A-Za-z0-9+/=]+( [A-Za-z0-9@._-]+)?$", var.ci_ssh_pubkey))
    error_message = "ci_ssh_pubkey must be empty or a single-line ssh-ed25519 public key."
  }
}

variable "ghcr_pull_pat" {
  description = "GHCR read-only PAT used by cloud-init to pull the private container image on first boot."
  type        = string
  sensitive   = true
}

variable "github_owner" {
  description = "GitHub owner (user or org) that hosts the container image repository."
  type        = string
}

variable "github_repo" {
  description = "GitHub repository whose build.yml signs the image; the host agent's cosign identity (ADR-0111)."
  type        = string
  default     = "rising-dough"
}

# ----------------------------------------------------------------------------
# Bucket policy principals (ADR-0091, T-D68).
# Format: "user_id:<uuid>" (scw iam user list) or "application_id:<uuid>"
# (scw iam application list).
# ----------------------------------------------------------------------------

variable "bucket_admin_principals" {
  description = "Operator principals granted full access to this env's bucket. Needed unless Terraform runs as the Organization owner."
  type        = list(string)
  default     = []

  validation {
    condition     = alltrue([for p in var.bucket_admin_principals : can(regex("^(user|application)_id:[0-9a-f-]{36}$", p))])
    error_message = "Each entry must look like 'user_id:<uuid>' or 'application_id:<uuid>'."
  }
}

variable "bucket_readonly_principals" {
  description = "Read-only principals for this env's bucket. Prod: the application owning the restore key (scw_access_key_restore). Leave empty on drill."
  type        = list(string)
  default     = []

  validation {
    condition     = alltrue([for p in var.bucket_readonly_principals : can(regex("^(user|application)_id:[0-9a-f-]{36}$", p))])
    error_message = "Each entry must look like 'user_id:<uuid>' or 'application_id:<uuid>'."
  }
}

variable "bucket_plan_principals" {
  description = "Terraform plan identities that may read this env's bucket configuration but no objects. Prod: ci-plan (ADR-0105). Empty on drill."
  type        = list(string)
  default     = []

  validation {
    condition     = alltrue([for p in var.bucket_plan_principals : can(regex("^(user|application)_id:[0-9a-f-]{36}$", p))])
    error_message = "Each entry must look like 'user_id:<uuid>' or 'application_id:<uuid>'."
  }
}

# ----------------------------------------------------------------------------
# Computed locals derived from inputs (surfaced through outputs).
# ----------------------------------------------------------------------------

locals {
  # T-D57 / ADR-0078 section 4: Litestream keeps generations for 720h (30 d, see
  # cloud-init/compose/litestream.yml.tpl); the remainder of the ceiling is
  # the bucket's noncurrent-version expiry (37 - 30 = 7 d by default).
  litestream_retention_days = 30
  lifecycle_days            = var.backup_max_age_days - local.litestream_retention_days

  subdomain = var.env == "prod" ? var.subdomain_prod : var.subdomain_drill

  # ADR-0101: drill is tailnet-only and answers on its MagicDNS name; prod keeps
  # <subdomain>.<domain> (public DNS + ACME).
  tailnet_only = var.env == "drill"
  fqdn         = local.tailnet_only ? "${local.tailscale_hostname}.${var.tailnet_dns_name}" : "${local.subdomain}.${var.domain}"

  name_prefix = "budget-planner-${var.env}"
  bucket_name = "${local.name_prefix}-${var.scaleway_region}"

  tailscale_tag = "tag:${var.env}"
  # MagicDNS name used by CI and the operator. T-D139 / ADR-0116: a drill run id
  # makes it unique per run (Let's Encrypt allows 5 certificates per exact name per week).
  tailscale_hostname = var.env == "drill" && var.drill_run_id != "" ? "budget-planner-drill-${var.drill_run_id}" : "budget-planner-${var.env}"
}

# ----------------------------------------------------------------------------
# Restore drill (T-D41a, ADR-0034 §5). Only consumed when env == "drill".
# Supplied via TF_VAR_* from the restore-drill workflow; never committed.
# Empty on prod; the helper aborts at runtime if they are empty on a drill host.
# ----------------------------------------------------------------------------

variable "scw_access_key_restore" {
  description = "READ-ONLY access key scoped to the prod replica bucket (GetObject + ListBucket). Drill env only."
  type        = string
  default     = ""
  sensitive   = true
}

variable "scw_secret_key_restore" {
  description = "Secret key paired with scw_access_key_restore."
  type        = string
  default     = ""
  sensitive   = true
}

# ----------------------------------------------------------------------------
# Litestream replica encryption (T-D56, ADR-0078 section 3; split by role in
# T-Q277 / ADR-0135). Two roles, two inputs:
#   * the host's OWN replica key pair (litestream_age_identity / _recipient):
#     required on prod (supplied from the `prod` environment); NOT an input on
#     drill, where Terraform generates a per-drill pair (age_secret_key.drill,
#     main.tf) that lives in that drill's state and dies with its teardown;
#   * the PROD replica read identity (restore_source_age_identity): supplied only
#     by the restore drill's apply, from `prod-restore-read` (ADR-0132).
# Generate the prod pair with `age-keygen -o litestream-age.key`; derive the
# recipient with `age-keygen -y litestream-age.key`. Supply via TF_VAR_* (never
# committed). A lost prod identity makes the encrypted replica unrecoverable.
# The committed dev-only identity under deploy/ must never be used here.
# Empty = unset: tf_env.py exports an empty string for a missing secret.
# ----------------------------------------------------------------------------

variable "litestream_age_identity" {
  description = "Prod only: age private identity for the Litestream replica (AGE-SECRET-KEY-1... line or the full age-keygen output file). Rendered to /etc/budget-planner/litestream-age.key at 0600. Must be empty on drill (the drill generates its own pair, ADR-0135)."
  type        = string
  default     = ""
  sensitive   = true

  validation {
    condition     = var.env == "drill" || can(regex("AGE-SECRET-KEY-1[0-9A-Z]{50,}", var.litestream_age_identity))
    error_message = "litestream_age_identity must contain an AGE-SECRET-KEY-1... line (from age-keygen) when env = 'prod'."
  }

  validation {
    condition     = var.env != "drill" || var.litestream_age_identity == ""
    error_message = "litestream_age_identity must be empty when env = 'drill': the drill generates its own key pair (ADR-0135)."
  }
}

variable "litestream_age_recipient" {
  description = "Prod only: age public recipient (age1...) the replica is encrypted to; derive with `age-keygen -y <identity file>`. Must be empty on drill (ADR-0135)."
  type        = string
  default     = ""

  validation {
    condition     = var.env == "drill" || can(regex("^age1[0-9a-z]{58}$", var.litestream_age_recipient))
    error_message = "litestream_age_recipient must be an age public key (age1 + 58 chars), e.g. the output of age-keygen -y, when env = 'prod'."
  }

  validation {
    condition     = var.env != "drill" || var.litestream_age_recipient == ""
    error_message = "litestream_age_recipient must be empty when env = 'drill': the drill generates its own key pair (ADR-0135)."
  }
}

variable "restore_source_age_identity" {
  description = "Restore drill only: the PROD replica's age private identity (AGE-SECRET-KEY-1...), used by restore-from-prod to decrypt the prod replica. Empty everywhere else (ADR-0135, ADR-0132). Rendered to restore-source-age.key at 0600 only when the restore helper is enabled."
  type        = string
  default     = ""
  sensitive   = true

  validation {
    condition     = var.restore_source_age_identity == "" || can(regex("AGE-SECRET-KEY-1[0-9A-Z]{50,}", var.restore_source_age_identity))
    error_message = "restore_source_age_identity must be empty or contain an AGE-SECRET-KEY-1... line (from age-keygen)."
  }

  validation {
    condition     = var.restore_source_age_identity == "" || var.env == "drill"
    error_message = "restore_source_age_identity is restore-drill only (env must be 'drill')."
  }
}

# T-D57 / ADR-0078 section 4: THE knob for the maximum age of any copy of user
# data. Terraform derives the bucket noncurrent-expiry from it; the app's
# BUDGET_BACKUP_MAX_AGE_DAYS (rendered into the compose template) derives the
# pre-migration backup pruning.
variable "backup_max_age_days" {
  description = "Maximum age in days of any copy of user data outside the live DB (ADR-0078 section 4)."
  type        = number
  default     = 37

  validation {
    condition     = var.backup_max_age_days >= 31 && var.backup_max_age_days <= 365
    error_message = "backup_max_age_days must be 31..365 (30 d Litestream retention + at least 1 d noncurrent expiry)."
  }
}

# ----------------------------------------------------------------------------
# Tailscale (T-D67, ADR-0094). SSH/admin access only. Supply via TF_VAR_*
# (never committed). The OAuth client needs scope `auth_keys` (write) and carries
# only tag:automation, which owns tag:prod + tag:drill (ADR-0094 amendment).
# ----------------------------------------------------------------------------

variable "tailscale_oauth_client_id" {
  description = "Tailscale OAuth client ID (scope auth_keys, tag tag:automation)."
  type        = string
  sensitive   = true
}

variable "tailscale_oauth_client_secret" {
  description = "Tailscale OAuth client secret."
  type        = string
  sensitive   = true
}

# ----------------------------------------------------------------------------
# T-D103 / ADR-0104: IAM identities created by terraform/bootstrap/ci, passed in
# as GitHub environment secrets (APP_*, RESTORE_READER_APPLICATION_ID).
# ----------------------------------------------------------------------------

variable "app_application_id" {
  description = "IAM application id of this env's Litestream identity (bootstrap/ci output app_application_ids)."
  type        = string

  validation {
    condition     = can(regex("^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", var.app_application_id))
    error_message = "app_application_id must be a UUID."
  }
}

variable "app_scw_access_key" {
  description = "Access key of the Litestream identity (object storage on this env's project only)."
  type        = string
  sensitive   = true
}

variable "app_scw_secret_key" {
  description = "Secret key paired with app_scw_access_key."
  type        = string
  sensitive   = true
}

variable "restore_reader_application_id" {
  description = "Restore-reader application id, added read-only to the prod bucket policy. Prod only; empty on drill."
  type        = string
  default     = ""

  validation {
    condition = (
      var.env == "prod"
      ? can(regex("^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", var.restore_reader_application_id))
      : var.restore_reader_application_id == ""
    )
    error_message = "restore_reader_application_id must be a UUID on prod and empty on drill."
  }
}

# T-D156 / ADR-0127: a prod boot with no database and an empty replica fails
# unless this is set for one reviewed apply (first-ever boot, deliberate fresh
# start). The drill allows it unless drill_allow_empty_db is false (its bucket
# starts empty).
variable "allow_empty_db" {
  description = "Let a prod host start an empty database when the replica has no generation. Keep false except for one reviewed apply."
  type        = bool
  default     = false
}

# ADR-0127 §7: drill-only knobs of replace-rehearsal.yml. Prod ignores both.
variable "drill_allow_empty_db" {
  description = "Drill only (ADR-0127 §7): false proves the restore guard refuses an empty replica. Prod uses allow_empty_db."
  type        = bool
  default     = true
}

variable "drill_root_volume_type" {
  description = "Drill only (ADR-0127 §7): root volume type. sbs_volume (Block Storage, prod before T-D143) lets the rehearsal replay the move to l_ssd. Prod is always l_ssd."
  type        = string
  default     = "l_ssd"

  validation {
    condition     = contains(["l_ssd", "sbs_volume"], var.drill_root_volume_type)
    error_message = "drill_root_volume_type must be l_ssd or sbs_volume."
  }
}

variable "mail_secret_key" {
  description = "Scaleway TEM API secret key the app sends invites with (ADR-0171 section 6, T-IE03). Prod only (GitHub prod env MAIL_SCW_SECRET_KEY). Empty = no mail env rendered, invite email stays off (the no-op sender)."
  type        = string
  default     = ""
  sensitive   = true
}

variable "feedback_github_token" {
  description = "Fine-grained GitHub PAT the app files feedback issues with (T-FB07). Prod only (GitHub prod env FEEDBACK_GITHUB_TOKEN). Empty = no feedback env rendered, the feature stays off."
  type        = string
  default     = ""
  sensitive   = true
}

variable "feedback_marker_key" {
  description = "HMAC key of the feedback reporter marker (T-FB07). Prod only (GitHub prod env FEEDBACK_MARKER_KEY). Rendered only together with the token; rotating it hides older reports."
  type        = string
  default     = ""
  sensitive   = true
}

variable "mail_from" {
  description = "Sender address of invite email (ADR-0171: noreply@<domain>)."
  type        = string
  default     = "noreply@rising-dough.eu"
}

variable "mail_domain" {
  description = "Sending domain registered in the prod-project DNS zone (ADR-0171 section 4)."
  type        = string
  default     = "rising-dough.eu"
}
