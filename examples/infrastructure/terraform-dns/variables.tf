variable "domain_name" {
  description = "The registered domain, lower case, without a trailing dot."
  type        = string

  validation {
    condition     = can(regex("^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\\.)+[a-z]{2,63}$", var.domain_name))
    error_message = "Use a lower-case domain name such as example.com, without a trailing dot."
  }
}

variable "manage_registration" {
  description = "True when the domain is registered with Route 53 Domains; false for another registrar, which then needs the ds_record output entered by hand."
  type        = bool
  default     = true
}

variable "acme_account_uri" {
  description = "The ACME account that alone may obtain certificates (RFC 8657 accounturi)."
  type        = string

  validation {
    condition     = startswith(var.acme_account_uri, "https://acme-v02.api.letsencrypt.org/acme/acct/")
    error_message = "Name a Let's Encrypt production account URL; the CAA record allows only that account."
  }
}

variable "additional_caa_issuers" {
  description = "Other certificate authorities allowed to issue, for example amazon.com for ACM."
  type        = list(string)
  default     = []
}

variable "incident_mailbox" {
  description = "mailto: URI for CAA violation reports (iodef) and DMARC aggregate reports (rua)."
  type        = string

  validation {
    condition     = can(regex("^mailto:[^@\\s]+@[^@\\s]+$", var.incident_mailbox))
    error_message = "Use a mailto: URI with one address."
  }
}

variable "sends_mail" {
  description = "False for a domain that never sends or receives mail: it gets a null MX, SPF -all, and DMARC reject."
  type        = bool
  default     = false
}

variable "dmarc_policy" {
  description = "DMARC policy for a domain that sends mail. Start at none while reading reports, then raise it."
  type        = string
  default     = "reject"

  validation {
    condition     = contains(["none", "quarantine", "reject"], var.dmarc_policy)
    error_message = "DMARC policy must be none, quarantine, or reject."
  }
}

variable "tags" {
  description = "Tags for every taggable resource."
  type        = map(string)
  default     = {}
}
