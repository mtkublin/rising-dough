# Scaleway Transactional Email sending domain (ADR-0171 section 4, T-IE03).
# Prod only: the root module instantiates this with `count` on env = "prod".
# The zone already exists (ADR-0088) and lives in the prod project (ADR-0092);
# this module only adds records to it.

resource "scaleway_tem_domain" "this" {
  name       = var.domain
  accept_tos = true
  project_id = var.project_id
  region     = var.region
}

# SPF at the apex: only TEM may send for the domain.
resource "scaleway_domain_record" "spf" {
  dns_zone   = var.domain
  project_id = var.project_id
  name       = ""
  type       = "TXT"
  data       = "v=spf1 include:_spf.tem.scaleway.com -all"
  ttl        = var.record_ttl_secs
}

# DKIM public key published by TEM for this domain.
resource "scaleway_domain_record" "dkim" {
  dns_zone   = var.domain
  project_id = var.project_id
  name       = "${var.project_id}._domainkey"
  type       = "TXT"
  data       = scaleway_tem_domain.this.dkim_config
  ttl        = var.record_ttl_secs
}

# DMARC in monitor mode (p=none): no enforcement yet (ADR-0171).
resource "scaleway_domain_record" "dmarc" {
  dns_zone   = var.domain
  project_id = var.project_id
  name       = "_dmarc"
  type       = "TXT"
  data       = "v=DMARC1; p=none"
  ttl        = var.record_ttl_secs
}

# TEM checks the records above; the apply fails when they are missing.
# Timeout 900 s: the v3.5.0 first prod apply (run 48502661656, attempt 3) hit
# the old 300 s limit while DNS was still propagating (#556).
resource "scaleway_tem_domain_validation" "this" {
  domain_id = scaleway_tem_domain.this.id
  region    = var.region
  timeout   = 900

  depends_on = [
    scaleway_domain_record.spf,
    scaleway_domain_record.dkim,
    scaleway_domain_record.dmarc,
  ]
}
