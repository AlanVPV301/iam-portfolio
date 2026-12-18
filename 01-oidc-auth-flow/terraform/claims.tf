# Okta user department and employeeNumber are built in. cost_center is the
# only custom user attribute.
resource "okta_user_schema_property" "cost_center" {
  index       = "cost_center"
  title       = "Cost center"
  type        = "string"
  description = "Lab cost center copied onto the Flask app user."
  master      = "PROFILE_MASTER"
  permissions = "READ_WRITE"
}

resource "okta_app_user_schema_property" "department" {
  app_id      = okta_app_oauth.flask.id
  index       = "department"
  title       = "department"
  type        = "string"
  description = "Department copied from the Okta user."
  master      = "OKTA"
}

resource "okta_app_user_schema_property" "employee_id" {
  app_id      = okta_app_oauth.flask.id
  index       = "employee_id"
  title       = "employee_id"
  type        = "string"
  description = "Employee number copied from the Okta user."
  master      = "OKTA"
}

resource "okta_app_user_schema_property" "cost_center" {
  app_id      = okta_app_oauth.flask.id
  index       = "cost_center"
  title       = "cost_center"
  type        = "string"
  description = "Cost center copied from the Okta user."
  master      = "OKTA"
}

data "okta_user_profile_mapping_source" "user" {}

# Adds three mappings to the existing Okta-user-to-app mapping. Leave
# delete_when_absent off so Okta's name and email mappings stay.
# always_apply is omitted: this private-key client cannot call that API.
resource "okta_profile_mapping" "flask" {
  source_id = data.okta_user_profile_mapping_source.user.id
  target_id = okta_app_oauth.flask.id

  mappings {
    id         = "department"
    expression = "user.department"
    push_status = "PUSH"

  }

  mappings {
    id         = "employee_id"
    expression = "user.employeeNumber"
    push_status = "PUSH"

  }

  mappings {
    id         = "cost_center"
    expression = "user.cost_center"
    push_status = "PUSH"
  }

  depends_on = [
    okta_user_schema_property.cost_center,
    okta_app_user_schema_property.department,
    okta_app_user_schema_property.employee_id,
    okta_app_user_schema_property.cost_center,
  ]
}

resource "okta_auth_server_claim" "department" {
  auth_server_id          = data.okta_auth_server.default.id
  name                    = "department"
  value                   = "appuser.department"
  claim_type              = "IDENTITY"
  value_type              = "EXPRESSION"
  scopes                  = ["openid"]
  always_include_in_token = true
  status                  = "ACTIVE"

  depends_on = [
    okta_app_user_schema_property.department,
    okta_app_user_schema_property.employee_id,
    okta_app_user_schema_property.cost_center,
  ]
}

resource "okta_auth_server_claim" "employee_id" {
  auth_server_id          = data.okta_auth_server.default.id
  name                    = "employee_ID"
  value                   = "appuser.employee_id"
  claim_type              = "IDENTITY"
  value_type              = "EXPRESSION"
  scopes                  = ["openid"]
  always_include_in_token = true
  status                  = "ACTIVE"

  depends_on = [
    okta_app_user_schema_property.department,
    okta_app_user_schema_property.employee_id,
    okta_app_user_schema_property.cost_center,
  ]
}

resource "okta_auth_server_claim" "cost_center" {
  auth_server_id          = data.okta_auth_server.default.id
  name                    = "CC"
  value                   = "appuser.cost_center"
  claim_type              = "IDENTITY"
  value_type              = "EXPRESSION"
  scopes                  = ["openid"]
  always_include_in_token = true
  status                  = "ACTIVE"

  depends_on = [
    okta_app_user_schema_property.department,
    okta_app_user_schema_property.employee_id,
    okta_app_user_schema_property.cost_center,
  ]
}
