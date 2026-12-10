# M2 Review — Accounts, Roles, Supabase Auth and Audit

| Item | Value |
|---|---|
| Milestone | M2 |
| Branch | `feature/accounts-auth` → `develop` |
| Plan | [`plans/2026-12-10-m2-accounts-auth.md`](plans/2026-12-10-m2-accounts-auth.md) |
| Reviewer | Lead engineer (self-review of the whole branch; no independent reviewer was used) |
| Date | 2026-12-10 |

## What was delivered

| Area | Result |
|---|---|
| Roles & policy | Five roles, multi-role users, single policy `can(user, action)`, decorator and mixin, template access (`can.manage_users`) |
| Audit | Append-only `AuditEvent` (updates/deletes refused at model and queryset level), request metadata, read-only admin |
| Identity adapter | `SupabaseAuthProvider` (httpx; keys only in `apikey`, Bearer only for user tokens; full error mapping) and `FakeAuthProvider` for tests and offline development |
| Sign-in | Invitation-only; generic errors (no account enumeration); database throttling (5 failures / 15 min); friendly outage message; safe `next`; preferred-language redirect; every page requires login by default |
| Password flows | Forgot password (sent only to active users, same message for everyone), `/auth/confirm` token-hash verification, set password (15-minute server-side pending state), change password with current-password check |
| User management | Invite (Supabase invitation e-mail), edit name/language/roles, deactivate/reactivate (Supabase ban/unban), resend invitation, last-administrator protection, search and filters (Arabic/English) |
| Profile | Name and preferred language (redirects to the chosen language) |
| Deployment | `bootstrap_admin` (idempotent, never blocks start-up), `MASAR_SITE_URL`, Supabase Auth setup guide with bilingual e-mail templates |

## Evidence

- 325 tests pass; coverage 99 % overall (accounts services 99 %, audit 100 %, policy 100 %).
- All five Review Focus scenarios have dedicated tests (provider outage, invalid confirm links,
  external `next`, Supabase user without active local account, last administrator).
- Browser check (Chrome + Playwright): sign-in (desktop, mobile), forgot password, invalid link,
  users list, invite form, profile, change password — Arabic RTL and English LTR, no console
  errors besides the intended 400 of the invalid-link page.
- Lint, format, migrations and translation checks clean.

## Defects found and fixed during the milestone

| Defect | Found by | Test |
|---|---|---|
| Failed sign-in audit row rolled back with the transaction | Test `test_login_unknown_local_user_fails` | same |
| Two clients in one test shared a session (test defect) | Test failure analysis | `test_users_nav_visible_only_to_admin` |
| `bootstrap_admin` crashed without `MASAR_SITE_URL` | Tests | `test_bootstrap_requires_site_url` |

## Engineering decisions (rulings)

1. Plan approved by the lead engineer under the stakeholder's delegation of phase reviews.
2. Production always uses Supabase Auth (`MASAR_AUTH_PROVIDER` forced in `prod.py`).
3. The Supabase session is closed right after verification; Django's session is the only one.
4. Reset e-mails are sent only to active local users.
5. `MASAR_SITE_URL` introduced with the password flows.
6. `/auth/confirm` answers 503 during a Supabase outage, 400 for invalid links.
7. Account URLs live at the root under one namespace (`auth/…`, `users/…`, `profile/`).
8. Resending an invitation calls the Supabase invite endpoint again — **to verify on staging**.
9. Deactivation bans the user in Supabase first; if Supabase is down the local account stays active.
10. `bootstrap_admin` always exits successfully and explains in the log why it skipped.

## Deferred minor observations

- Forgot-password and change-password requests are not throttled by Masar (Supabase applies its
  own rate limits); add Masar throttling if abuse is observed.
- The e-mail fallback that links a Supabase identity to a local user without a UID is only
  reachable for accounts created outside the invitation flow; keep public sign-up disabled.
- The users list derives "Invited" from `last_login`; an explicit invitation state could be
  added when invitation expiry is shown.

## Verdict

M2 meets its plan. Ready to merge into `develop`; production activation requires the Supabase
settings in `docs/06-deployment/supabase-auth.md` and the new Wasmer variables.
