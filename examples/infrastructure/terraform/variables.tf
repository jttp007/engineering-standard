variable "name" {
  description = "Prefix for every resource name: lowercase letters, digits, and hyphens."
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,40}[a-z0-9]$", var.name))
    error_message = "name must be 4-42 characters of lowercase letters, digits, and hyphens, starting with a letter."
  }
}

variable "github_repository" {
  description = "The only GitHub repository allowed to assume the deploy role, as owner/name."
  type        = string

  validation {
    # No wildcards: "acme/*" would let every repository in the organization deploy.
    condition     = can(regex("^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", var.github_repository))
    error_message = "github_repository must be exactly owner/name, without wildcards."
  }
}

variable "github_environment" {
  description = "The GitHub environment (with its own protection rules) whose jobs may deploy."
  type        = string
  default     = "production"

  validation {
    condition     = can(regex("^[A-Za-z0-9_.-]+$", var.github_environment))
    error_message = "github_environment must be a single environment name, without wildcards."
  }
}

variable "tags" {
  description = "Tags for ownership and cost allocation. owner and cost-center are required."
  type        = map(string)

  validation {
    condition     = alltrue([for key in ["owner", "cost-center"] : contains(keys(var.tags), key)])
    error_message = "tags must include owner and cost-center."
  }
}

variable "dr_region" {
  description = "A second AWS region that holds a copy of every backup, for regional outages."
  type        = string

  validation {
    condition     = can(regex("^[a-z]{2}(-[a-z]+)+-[0-9]$", var.dr_region))
    error_message = "dr_region must be an AWS region name such as us-west-2."
  }
}

variable "backup_retention_days" {
  description = "Days to keep each backup and its copy. Must fit the vault lock (7 to 365 days)."
  type        = number
  default     = 35

  validation {
    # Outside these bounds the vault lock would reject every backup job, silently, at 05:00.
    condition     = var.backup_retention_days >= 7 && var.backup_retention_days <= 365
    error_message = "backup_retention_days must be between 7 and 365 to fit the vault lock."
  }
}
