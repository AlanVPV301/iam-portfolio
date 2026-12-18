# Both lab users belong here. Only the assigned user also belongs to the app
# assignment group, so the unassigned user can still be denied by Flask.
resource "okta_group" "lab_users" {
  name = "Flask OIDC Lab Users"
}

data "okta_authenticator" "email" {
  key = "okta_email"
}

# The email authenticator already exists. Creating this resource only adopts it;
# the import makes this apply update allowedFor instead of leaving it unchanged.
import {
  to = okta_authenticator.email
  id = data.okta_authenticator.email.id
}

resource "okta_authenticator" "email" {
  key    = "okta_email"
  name   = data.okta_authenticator.email.name
  status = "ACTIVE"
  settings = jsonencode({
    allowedFor             = "any"
    tokenLifetimeInMinutes = 5
  })
}

# Password remains required. Okta Verify and passkeys stay optional so this
# group is not asked to enroll them. The app sign-in policy in oidc.tf is what
# lets an existing Okta Verify code satisfy Flask.
resource "okta_policy_mfa" "flask" {
  name            = "Flask OIDC Lab"
  description     = "Lab enrollment: password required, Okta Verify and passkeys optional."
  status          = "ACTIVE"
  is_oie          = true
  priority        = 1
  groups_included = [okta_group.lab_users.id]

  okta_password = {
    enroll = "REQUIRED"
  }
  okta_email = {
    enroll = "OPTIONAL"
  }
  okta_verify = {
    enroll = "OPTIONAL"
  }
  webauthn = {
    enroll = "OPTIONAL"
  }

  depends_on = [okta_authenticator.email]
}

resource "okta_policy_rule_mfa" "flask" {
  policy_id = okta_policy_mfa.flask.id
  name      = "Prompt during sign-in"
  status    = "ACTIVE"
  enroll    = "LOGIN"
  priority  = 1
}
