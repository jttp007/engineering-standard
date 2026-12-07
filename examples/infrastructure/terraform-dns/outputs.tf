output "name_servers" {
  description = "Delegate the domain to these name servers at the registrar."
  value       = aws_route53_zone.this.name_servers
}

output "ds_record" {
  description = "The DS record for the parent zone; enter it by hand when another registrar holds the domain."
  value       = aws_route53_key_signing_key.this.ds_record
}
