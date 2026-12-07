variable "site_name" {
  description = "Short lower-case name used for the bucket and other resources."
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,40}$", var.site_name))
    error_message = "Use 3 to 41 lower-case letters, digits, or hyphens, starting with a letter."
  }
}

variable "domain_name" {
  description = "The site's host name, for example www.example.com."
  type        = string

  validation {
    condition     = can(regex("^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\\.)+[a-z]{2,63}$", var.domain_name))
    error_message = "Use a lower-case host name such as www.example.com, without a trailing dot."
  }
}

variable "zone_id" {
  description = "Route 53 hosted zone that holds domain_name (see the terraform-dns module)."
  type        = string

  validation {
    condition     = can(regex("^Z[A-Z0-9]{4,32}$", var.zone_id))
    error_message = "Use a Route 53 hosted zone ID such as Z0123456789ABCDEFGHIJ."
  }
}

variable "content_security_policy" {
  description = "Content-Security-Policy sent with every response; tighten it for the site's real needs."
  type        = string
  default     = "default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"

  validation {
    condition     = !strcontains(var.content_security_policy, "'unsafe-inline'") && !strcontains(var.content_security_policy, "'unsafe-eval'")
    error_message = "Do not allow 'unsafe-inline' or 'unsafe-eval'; use hashes or nonces instead."
  }
}

variable "requests_per_ip_per_5_minutes" {
  description = "WAF rate limit per client IP over a 5-minute window; requests above it are blocked."
  type        = number
  default     = 2000

  validation {
    condition     = var.requests_per_ip_per_5_minutes >= 100 && var.requests_per_ip_per_5_minutes <= 100000
    error_message = "Choose a rate limit between 100 and 100000 requests per 5 minutes."
  }
}

variable "monthly_budget_usd" {
  description = "Monthly cost budget for the account; alerts go out at 80% actual and 100% forecast."
  type        = number
  default     = 20

  validation {
    condition     = var.monthly_budget_usd > 0
    error_message = "The budget must be greater than zero."
  }
}

variable "budget_alert_email" {
  description = "Who receives budget alerts."
  type        = string

  validation {
    condition     = can(regex("^[^@\\s]+@[^@\\s]+\\.[a-z]{2,}$", var.budget_alert_email))
    error_message = "Use one email address."
  }
}

variable "tags" {
  description = "Tags for every taggable resource."
  type        = map(string)
  default     = {}
}
