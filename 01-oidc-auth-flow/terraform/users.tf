variable "okta_test_user_emails" {
  description = "Two distinct, deliverable email addresses you control. Each is also used as the Okta login."
  type = object({
    assigned   = string
    unassigned = string
  })
  nullable = false

  validation {
    condition = alltrue([
      for email in values(var.okta_test_user_emails) :
      can(regex("^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$", email))
    ])
    error_message = "Provide a valid email address for each Okta test user."
  }

  validation {
    condition     = try(lower(var.okta_test_user_emails.assigned) != lower(var.okta_test_user_emails.unassigned), false)
    error_message = "The assigned and unassigned Okta test users need distinct email addresses."
  }
}

# Leave credentials unset so Okta handles activation and authenticator enrollment.
# Profile values are written after the Flask mapping exists so Okta copies them
# onto the app user. An earlier write would leave the app profile empty.
resource "okta_user" "assigned_tester" {
  first_name      = "Assigned"
  last_name       = "Flask Tester"
  login           = var.okta_test_user_emails.assigned
  email           = var.okta_test_user_emails.assigned
  status          = "ACTIVE"
  department      = "Engineering"
  employee_number = "E1001"

  custom_profile_attributes = jsonencode({
    cost_center = "CC-100"
  })

  depends_on = [okta_profile_mapping.flask]
}

resource "okta_user" "unassigned_tester" {
  first_name      = "Unassigned"
  last_name       = "Flask Tester"
  login           = var.okta_test_user_emails.unassigned
  email           = var.okta_test_user_emails.unassigned
  status          = "ACTIVE"
  department      = "Engineering"
  employee_number = "E1001"

  custom_profile_attributes = jsonencode({
    cost_center = "CC-100"
  })

  depends_on = [okta_profile_mapping.flask]
}

resource "okta_user_group_memberships" "assigned_tester" {
  user_id = okta_user.assigned_tester.id
  groups = [
    okta_group.example_group.id,
    okta_group.lab_users.id,
  ]
}

resource "okta_user_group_memberships" "unassigned_tester" {
  user_id = okta_user.unassigned_tester.id
  groups  = [okta_group.lab_users.id]
}
