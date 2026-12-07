#!/usr/bin/env bash
# Extracted from the workflows (T-CS32); inputs come from the step env.
# GitHub secrets are masked already; this also covers each line of
# multi-line values. Secrets minted inside Terraform (Tailscale key,
# IAM keys) are only caught by scripts/mask_plan.py patterns.
for v in TF_VAR_ghcr_pull_pat TF_VAR_litestream_age_identity TF_VAR_tailscale_oauth_client_secret TF_VAR_app_scw_secret_key SCW_SECRET_KEY; do
  while IFS= read -r line; do
    if [ -n "$line" ]; then echo "::add-mask::$line"; fi
  done <<< "${!v:-}"
done
