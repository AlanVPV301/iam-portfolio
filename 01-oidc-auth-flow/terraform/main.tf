terraform {
  required_providers {
    okta = {
      source = "okta/okta"
    }
  }
}

provider "okta" {
  org_name = "integrator-8799626"
  base_url = "okta.com"
  client_id   = "0oa1aw4rqj2WceVwt698"
  scopes = [
  "okta.apps.read",
  "okta.apps.manage",
  "okta.groups.read",
  "okta.groups.manage",
  "okta.authorizationServers.read",
  "okta.authorizationServers.manage",
  "okta.schemas.read",
  "okta.schemas.manage",
  "okta.profileMappings.read",
  "okta.profileMappings.manage",
]
  private_key = file("/home/alanvpv/iam-portfolio/01-oidc-auth-flow/okta-private-terraform.pem")
}

resource "okta_group" "example_group" {
  name = "Example Group"
}
