variable "domain" {
  description = "Sending domain, hosted in the Scaleway DNS zone of the same name (ADR-0171 section 4)."
  type        = string
}

variable "project_id" {
  description = "Scaleway project that owns the TEM domain and the DNS zone (ADR-0092: the prod project)."
  type        = string

  validation {
    condition     = can(regex("^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", var.project_id))
    error_message = "project_id must be a UUID."
  }
}

variable "region" {
  description = "TEM region (ADR-0171: fr-par)."
  type        = string
  default     = "fr-par"
}

variable "record_ttl_secs" {
  description = "DNS record TTL in seconds."
  type        = number
  default     = 300
}
