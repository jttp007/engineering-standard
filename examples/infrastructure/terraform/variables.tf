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
