# Case study: Entra ID + Okta → Cloudflare Access (SAML + OIDC)

Lab integration for the [SSO App Catalog](https://alanvpv.dev/sso/). Cloudflare Access protects a dummy intranet on Pages. **Entra** is SAML + SCIM. **Okta** is a second IdP on the same hostname (OIN **Cloudflare One**, OIDC) — SSO only; no native Okta SCIM to Cloudflare One.

> Static app code: `[07-cf-access-intranet/](../07-cf-access-intranet/)`. Screenshots in `docs/assets/sso/cf/`.

---

## 1. Summary

- **IdPs:** Microsoft Entra ID (lab tenant); Okta Identity Engine (Integrator org)
- **Edge / SP:** Cloudflare Zero Trust Access
- **App:** FinFlow Intranet — `https://internal.alanvpv.dev` (dummy static page)
- **Auth:** Entra as Generic **SAML** IdP; Okta via OIN **Cloudflare One** (**OIDC**, PKCE). Same Access app, two login methods.
- **Provisioning:** SCIM (Entra → Cloudflare Zero Trust). Okta: none (skip OPP / custom SCIM connector)
- **Outcome:** Access gate + page shows signed-in email, display name, groups, and **IdP** from `/cdn-cgi/access/get-identity`

---



## 2. Architecture

```text
Browser → https://internal.alanvpv.dev
       → Cloudflare Access (policy; Entra or Okta)
       → IdP (Entra SAML or Okta OIDC)
       → Access callback
       → Pages static app
       → GET /cdn-cgi/access/get-identity  (CF_Authorization cookie)
       → Render email / name / groups / IdP on the page
```

Public portfolio demos (`alanvpv.dev`, Auth0, passkeys, etc.) stay **outside** this Access application.

---



## 3. SAML


| Setting                      | Notes                                                                                               |
| ---------------------------- | --------------------------------------------------------------------------------------------------- |
| Application domain           | `internal.alanvpv.dev`                                                                              |
| Access type                  | Self-hosted → **Public DNS** (Pages custom domain)                                                  |
| Entra Identifier / Reply URL | `https://<team>.cloudflareaccess.com/cdn-cgi/access/callback`                                       |
| NameID                       | `user.userprincipalname` (emailAddress)                                                             |
| Groups claim (Entra)         | `http://schemas.microsoft.com/ws/2008/06/identity/claims/groups` → `user.groups` (ApplicationGroup) |
| CF IdP **SAML attributes**   | Must list claims to promote into the Access session (see failures)                                  |


---



## 4. Provisioning / SCIM + Display identity on the page after login

- Sync **assigned** users/groups into Cloudflare Zero Trust as needed for policy
- Keep scope tight (same lesson as AWS: don’t sync the whole directory)
- Intranet `[app.js](../07-cf-access-intranet/app.js)` calls `GET /cdn-cgi/access/get-identity` with `credentials: "same-origin"`
- Display name prefers `givenName` + `surName` (Access often sets `name` to the UPN)
- **Groups with Generic SAML** often appear under `custom["http://schemas.microsoft.com/ws/2008/06/identity/claims/groups"]`, not top-level `groups[]` — the page reads both

---



## 4b. Okta as second IdP (SSO only)

Same Access application and hostname. Login method list includes both IdPs; the user picks Okta or Entra at the Access prompt.

| Setting | Notes |
| -------- | ----- |
| Okta app | OIN **Cloudflare One** (`Cloudflare One - Internal`) — **OIDC**, not a custom SAML app |
| Assignment | User must be assigned in Okta (`okta@alanvpv.dev`) |
| Access policy | Allow that user / group **and** the Okta IdP |
| Cloudflare IdP | App ID from Okta; PKCE on; **API token empty** (no Okta→CF directory API / SCIM) |
| Provisioning | OIN has no native SCIM to Cloudflare One. General may show **Enable on-premises provisioning**; that is OPP, not a working SCIM pipeline in this lab. The Zero Trust user appears after **Access login** (JIT), not from an Okta SCIM `POST`. Entra already proves SCIM to the same SP. |

Private window → `https://internal.alanvpv.dev` → Okta → page **IdP** is `okta`. Zero Trust **Users** then lists `okta@alanvpv.dev` next to Bob (Entra).

---



## 5. Failures fixed


| Symptom                                              | Cause                                            | Fix                                                                                            |
| ---------------------------------------------------- | ------------------------------------------------ | ---------------------------------------------------------------------------------------------- |
| `POST …/cdn-cgi/access/callback` → **400**           | Redirect URI / client secret / app ID mismatch   | Exact callback on Entra app; rotate secret; re-test CF IdP                                     |
| Entra **Test SSO** fails, CF IdP test works          | Access is SP-initiated                           | Hit `internal.alanvpv.dev` instead                                                             |
| `get-identity` has no groups                         | CF IdP SAML attributes only listed `email`       | Add Entra group claim URI (and givenname/surname) under **SAML attributes**; save; fresh login |
| Page showed **Groups: none** while claim was in JSON | App only read `identity.groups`                  | Also read `custom[…/claims/groups]`                                                            |
| Group claim empty from Entra                         | `ApplicationGroup` but group not assigned to app | Assign `FinFlow-Engineering` to the enterprise app                                             |


---

## 6. Verification checklist

- [x] Pages deploy for `07-cf-access-intranet` on `internal.alanvpv.dev`
- [x] Access self-hosted app; policy **Allow** + Entra SAML IdP
- [x] CF IdP test succeeds; end-to-end via hostname
- [x] After Entra login, page shows email / **Bob Engineer** / **FinFlow-Engineering**
- [x] Okta OIN Cloudflare One; assigned user; Access policy allows Okta IdP
- [x] After Okta login, page loads identity; **IdP** is Okta (not Entra)
- [x] Unauthenticated / wrong user is denied

---

## 7. Screenshots

![Entra enterprise apps](assets/sso/cf/entra-enterprise-apps.png)

![Entra SAML config for Cloudflare Access](assets/sso/cf/entra-cloudflare-saml-config.png)

![Cloudflare Access policies (Allow / SAML)](assets/sso/cf/cloudflare-access-policies.png)

![Cloudflare Access login methods — Entra SAML](assets/sso/cf/cloudflare-access-login-methods.png)

![Cloudflare IdP — FinFlow Entra SAML + SCIM On](assets/sso/cf/cloudflare-idp-saml-scim.png)

![Entra provisioning overview (Cloudflare)](assets/sso/cf/entra-cloudflare-provisioning-overview.png)

![Cloudflare SCIM activity logs](assets/sso/cf/cloudflare-scim-activity-logs.png)

![Provisioning log — create user (Alice → Cloudflare)](assets/sso/cf/entra-cloudflare-provisioning-log-create-user.png)

![Intranet after Access — identity from get-identity](assets/sso/cf/intranet-identity-after-access.png)

![Okta OIN — Cloudflare One General](assets/sso/cf/okta-cloudflare-one-general.png)

![Okta OIN — Sign On (OIDC)](assets/sso/cf/okta-cloudflare-one-sign-on.png)

![Okta OIN — assignment (`okta@alanvpv.dev`)](assets/sso/cf/okta-cloudflare-one-assignments.png)

![Cloudflare IdP — Okta OIDC, PKCE on, no API token](assets/sso/cf/cloudflare-okta-idp-oidc.png)

![Zero Trust Users — Bob (Entra) and okta@alanvpv.dev](assets/sso/cf/cloudflare-users-bob-and-okta.png)

![Intranet after Okta login — IdP `okta`](assets/sso/cf/intranet-identity-after-okta.png)

---



## 9. References

- [Cloudflare Access — self-hosted applications](https://developers.cloudflare.com/cloudflare-one/applications/configure-apps/self-hosted-public-app/)
- [Identity providers — Cloudflare One](https://developers.cloudflare.com/cloudflare-one/integrations/identity-providers/)
- [Application token / get-identity](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/authorization-cookie/application-token/)
- Deploy notes: `[07-cf-access-intranet/README.md](../07-cf-access-intranet/README.md)`

