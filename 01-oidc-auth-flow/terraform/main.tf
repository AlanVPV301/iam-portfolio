terraform {
  required_providers {
    okta = {
      source = "okta/okta"
    }
  }
}

variable "okta_org_name" {
  description = "Okta org subdomain, without .okta.com."
  type        = string
}

variable "okta_client_id" {
  description = "Client ID of the Okta API Services app used by Terraform."
  type        = string
}

variable "okta_private_key_path" {
  description = "Path to the API Services app PEM, absolute or relative to this Terraform directory."
  type        = string

  validation {
    condition     = fileexists(pathexpand(var.okta_private_key_path))
    error_message = "Set okta_private_key_path to an existing PEM file."
  }
}

provider "okta" {
  org_name    = var.okta_org_name
  base_url    = "okta.com"
  client_id   = var.okta_client_id
  private_key = abspath(pathexpand(var.okta_private_key_path))

  scopes = [
    "okta.apps.read",
    "okta.apps.manage",
    "okta.groups.read",
    "okta.groups.manage",
    "okta.users.read",
    "okta.users.manage",
    "okta.authorizationServers.read",
    "okta.authorizationServers.manage",
    "okta.policies.read",
    "okta.policies.manage",
    "okta.authenticators.read",
    "okta.authenticators.manage",
    "okta.schemas.read",
    "okta.schemas.manage",
    "okta.profileMappings.read",
    "okta.profileMappings.manage",
  ]
}

resource "okta_group" "example_group" {
  # Keep the existing Terraform address so the lab group is renamed in place.
  name = "Flask OIDC Lab Testers"
}
