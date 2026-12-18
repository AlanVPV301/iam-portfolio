# Look up the existing custom authorization server at /oauth2/default.
data "okta_auth_server" "default" {
  name = "default"
}

resource "okta_app_oauth" "flask" {
  label                      = "Flask OIDC Lab"
  type                       = "web"
  response_types             = ["code"]
  grant_types                = ["authorization_code", "refresh_token"]
  pkce_required              = true
  token_endpoint_auth_method = "client_secret_post"

  redirect_uris             = ["http://localhost:5000/callback", "https://okta-oidc.alanvpv.dev/callback"]
  post_logout_redirect_uris = ["http://localhost:5000/", "https://okta-oidc.alanvpv.dev/"]

  # Copy the generated secret from Okta into .env.okta, not Terraform state.
  omit_secret = true

  # Replaces the org default, which requires a device-bound phishing-resistant factor.
  authentication_policy = okta_app_signon_policy.flask.id

  depends_on = [okta_app_signon_policy_rule.flask]
}

# Password plus the existing Okta Verify code. FastPass and passkeys stay optional.
resource "okta_app_signon_policy" "flask" {
  name        = "Flask OIDC Lab"
  description = "Password and Okta Verify code. Does not require FastPass or a passkey."
}

resource "okta_app_signon_policy_rule" "flask" {
  policy_id                   = okta_app_signon_policy.flask.id
  name                        = "Password and Okta Verify code"
  access                      = "ALLOW"
  status                      = "ACTIVE"
  priority                    = 1
  factor_mode                 = "2FA"
  type                        = "ASSURANCE"
  network_connection          = "ANYWHERE"
  re_authentication_frequency = "PT43800H"
  constraints = [
    jsonencode({
      knowledge = {
        required = true
        types    = ["password"]
      }
      possession = {
        required           = true
        deviceBound        = "OPTIONAL"
        hardwareProtection = "OPTIONAL"
        phishingResistant  = "OPTIONAL"
        userPresence       = "OPTIONAL"
        authenticationMethods = [
          {
            key    = "okta_verify"
            method = "totp"
          }
        ]
      }
    })
  ]
}

resource "okta_app_group_assignment" "flask_testers" {
  app_id   = okta_app_oauth.flask.id
  group_id = okta_group.example_group.id
}

resource "okta_auth_server_policy" "flask" {
  auth_server_id   = data.okta_auth_server.default.id
  name             = "Flask OIDC Lab"
  description      = "Token policy for the Flask web client"
  status           = "ACTIVE"
  priority         = 1
  client_whitelist = [okta_app_oauth.flask.client_id]
}

resource "okta_auth_server_policy_rule" "flask" {
  auth_server_id       = data.okta_auth_server.default.id
  policy_id            = okta_auth_server_policy.flask.id
  name                 = "Allow Flask testers"
  status               = "ACTIVE"
  priority             = 1
  group_whitelist      = [okta_group.example_group.id]
  grant_type_whitelist = ["authorization_code"]
  scope_whitelist      = ["openid", "profile", "email", "offline_access"]
}

output "oidc_issuer" {
  description = "OIDC_ISSUER for the local Flask app."
  value       = data.okta_auth_server.default.issuer
}

output "oidc_client_id" {
  description = "OIDC_CLIENT_ID for the local Flask app, not the Terraform API Services client."
  value       = okta_app_oauth.flask.client_id
}
