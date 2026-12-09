output "domain_id" {
  description = "TEM domain id (not sensitive)."
  value       = scaleway_tem_domain.this.id
}
