# M2 — Accounts, Roles, Supabase Auth and Audit — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Secure, invitation-only, bilingual sign-in through Supabase Auth (sign-in, sign-out, forgot/reset password, invitation acceptance, change password), role-based access with one policy module, administrator user management, login throttling and an append-only audit log.

**Architecture:** Supabase is called only from the server through a thin `httpx` adapter behind an `AuthProvider` protocol (fake implementation for tests and local development). After Supabase verifies credentials, Django's own session takes over (`ModelBackend` session, inactive users rejected automatically). Every page requires login by default (`LoginRequiredMiddleware`); public endpoints opt out explicitly. Application services perform authorization, the transaction and the audit record.

**Tech Stack:** Django 5.2 (`LoginRequiredMiddleware`, `login_not_required`), httpx, respx (tests), HTMX for small interactions.

**Spec:** `docs/03-design/architecture-design.md` §5.1, §5.7, §7, §8, §10; `docs/02-analysis/requirements-specification.md` AUTH-01..07, USR-01..03, AUD-01..03 (accounts part), I18N-01.

**Branch:** `feature/accounts-auth` → PR into `develop`.

## Global Constraints

- Supabase keys travel only in the `apikey` header; `Authorization: Bearer` carries only a user access token. Service-role key never leaves the server, never appears in logs, templates or errors.
- Supabase tokens are never stored in cookies or sent to the browser; a short-lived recovery/invite access token may live only in the server-side session until the password is set, then is removed.
- No account enumeration: forgot-password and failed sign-in show the same generic message whether or not the e-mail exists.
- Public sign-up does not exist; users exist only after an administrator invitation.
- Roles: `ADMIN`, `BCM`, `OWNER`, `TECH`, `VIEWER` (design §4/§7); a user may hold several.
- All authorization decisions go through `masar.core.permissions.can(user, action, obj=None)`.
- Every state change in services writes one `AuditEvent` in the same transaction.
- All UI strings translated (ar/en); forms RTL/LTR correct; no inline scripts.
- Throttling uses the database (no Redis on Wasmer): 5 failures per e-mail or per IP within 15 minutes → 15-minute lock.

## Scope notes

- Assigning an organizational unit to a user (USR-01) waits for the units model in M3; the field is
  added to the invite/edit forms there.

## Review Focus

1. Supabase unreachable or returning 5xx during sign-in → friendly bilingual "service temporarily unavailable" message, audit `LOGIN_FAILED` with reason `provider_unavailable`, never a 500 page (Task 5 test `test_login_provider_down_shows_friendly_error`).
2. `/auth/confirm` with an expired/invalid `token_hash`, missing parameters, or an unknown `type` → error page with a link to request a new e-mail; nothing stored in session (Task 6 tests).
3. `next` parameter pointing to another host (`//evil.com`, `https://evil.com`) on login → ignored, redirect to home (Task 5 test `test_login_rejects_external_next`).
4. Supabase user authenticates successfully but has no matching active local user (deactivated, never invited, or deleted) → generic failure, no session (Task 5 tests).
5. Administrator removes their own ADMIN role or deactivates themselves while being the last active admin → refused with message (Task 7 tests).

---

## File structure

```
masar/core/permissions.py            Role, Action, can(), require() decorator, PermissionRequiredMixin
masar/accounts/models.py             + UserRole, LoginAttempt; User.roles / has_role
masar/accounts/auth_provider.py      AuthProvider protocol, AuthSession, errors, SupabaseAuthProvider, FakeAuthProvider, get_auth_provider()
masar/accounts/throttle.py           is_locked(), register_failure(), reset()
masar/accounts/services.py           sign_in, sign_out, request_password_reset, confirm_email_token, set_password,
                                     change_password, invite_user, update_user, deactivate_user, reactivate_user
masar/accounts/forms.py              LoginForm, ForgotPasswordForm, SetPasswordForm, ChangePasswordForm, InviteUserForm, UserEditForm, ProfileForm
masar/accounts/views.py, urls.py     auth + users + profile views
masar/accounts/management/commands/bootstrap_admin.py
masar/audit/{apps,models,services,admin}.py + migrations   AuditEvent, AuditAction, record()
templates/accounts/*.html            login, forgot, set_password, change_password, confirm_error, users list/invite/edit, profile
templates/layouts/auth.html          centered card layout for auth pages
tests/core/test_permissions.py, tests/audit/*, tests/accounts/test_*.py
docs/06-deployment/supabase-auth.md  dashboard settings and e-mail templates
```

---

### Task 1: Roles and the permission policy

**Files:** Modify `masar/accounts/models.py` (+migration); create `masar/core/permissions.py`; Test `tests/core/test_permissions.py`, extend `tests/accounts/test_user_model.py`.

**Interfaces (Produces):**
```python
class Role(TextChoices): ADMIN, BCM, OWNER, TECH, VIEWER     # in masar/core/permissions.py, labels translated
class UserRole(Model): user FK(related_name="role_assignments", CASCADE), role CharField(choices=Role), created_at; unique (user, role)
User.roles -> frozenset[str]           # cached per instance
User.has_role(*roles) -> bool
class Action(StrEnum): MANAGE_USERS, VIEW_AUDIT_LOG, MANAGE_CONFIGURATION, VIEW_CONFIGURATION, VIEW_RESULTS
can(user, action: Action, obj=None) -> bool     # inactive/anonymous → False; superuser → True
require(action) -> view decorator (403 via PermissionDenied); PermissionRequiredMixin(required_action)
```
Policy (design §7, accounts-relevant rows now; later milestones extend the table): `MANAGE_USERS`: ADMIN; `VIEW_AUDIT_LOG`: ADMIN, BCM; `MANAGE_CONFIGURATION`: ADMIN; `VIEW_CONFIGURATION`, `VIEW_RESULTS`: every role.

- [ ] **Step 1: Failing tests** — `test_user_roles_and_has_role`, `test_role_assignment_unique`, table-driven `test_policy_matrix[role-action-expected]`, `test_anonymous_and_inactive_cannot`, `test_user_without_roles_can_nothing`, `test_multi_role_union`, `test_require_decorator_raises_permission_denied`.
- [ ] **Step 2:** FAIL. **Step 3:** Implement + migration. **Step 4:** PASS. **Step 5:** Commit `feat(accounts): add roles and the permission policy`.

### Task 2: Audit log

**Files:** Create app `masar/audit` (+migration, registered in settings); Test `tests/audit/test_audit.py`.

**Interfaces:**
```python
class AuditAction(TextChoices): LOGIN, LOGIN_FAILED, LOGOUT, PASSWORD_RESET_REQUESTED, PASSWORD_SET,
    PASSWORD_CHANGED, USER_INVITED, USER_UPDATED, USER_DEACTIVATED, USER_REACTIVATED
class AuditEvent(Model): actor FK User null SET_NULL, actor_email (copy), action, object_type, object_id, object_repr,
    changes JSON default dict, ip GenericIPAddress null, user_agent (≤255), created_at (indexed); ordering -created_at
    save(): refuse update of an existing row (AuditEvent.objects updates/deletes raise via custom QuerySet)
record(action, *, actor=None, obj=None, changes=None, request=None, object_repr="") -> AuditEvent
client_ip(request) -> str | None       # first X-Forwarded-For entry, else REMOTE_ADDR
```
Admin: read-only list (no add/change/delete permission).

- [ ] **Step 1: Failing tests** — `test_record_stores_actor_object_and_request_metadata`, `test_actor_email_kept_when_user_deleted`, `test_audit_events_cannot_be_updated_or_deleted` (save on existing pk, `queryset.update()`, `queryset.delete()`, `instance.delete()` all raise), `test_client_ip_prefers_forwarded_for`, `test_changes_must_be_json_serializable`, `test_admin_is_read_only`.
- [ ] **Step 2–4:** FAIL → implement → PASS. **Step 5:** Commit `feat(audit): add append-only audit log`.

### Task 3: Supabase Auth adapter

**Files:** Create `masar/accounts/auth_provider.py`; settings `MASAR_AUTH_PROVIDER` (`"supabase"` if `SUPABASE_URL` set, else `"fake"`; tests force `"fake"`); Test `tests/accounts/test_auth_provider.py` (respx).

**Interfaces:**
```python
@dataclass(frozen=True) AuthSession(user_id: UUID, email: str, access_token: str)
class AuthError(Exception)  → subclasses InvalidCredentials, InvalidToken, WeakPassword, RateLimited,
                             ProviderUnavailable, UserAlreadyRegistered
class AuthProvider(Protocol):
    sign_in(email, password) -> AuthSession
    send_password_reset(email, redirect_to) -> None
    invite(email, redirect_to, data: dict) -> UUID
    verify_email_token(token_hash, token_type: Literal["recovery","invite"]) -> AuthSession
    update_password(access_token, new_password) -> None
    set_banned(user_id: UUID, banned: bool) -> None
    sign_out(access_token) -> None              # best effort, never raises
class SupabaseAuthProvider(base_url, anon_key, service_key, timeout=8.0)
class FakeAuthProvider  # in-memory users, records sent e-mails (tokens) for tests and local dev
get_auth_provider() -> AuthProvider             # cached per process; reset_auth_provider() for tests
```
Supabase calls (all `POST`/`PUT` JSON, headers `apikey` + `Content-Type`):
`sign_in` → `POST /auth/v1/token?grant_type=password` {email,password} (anon key) → `user.id`, `user.email`, `access_token`;
`send_password_reset` → `POST /auth/v1/recover?redirect_to=…` {email} (anon);
`invite` → `POST /auth/v1/invite?redirect_to=…` {email, data} (service key) → `id`;
`verify_email_token` → `POST /auth/v1/verify` {type, token_hash} (anon) → session;
`update_password` → `PUT /auth/v1/user` {password} (anon + `Authorization: Bearer <access_token>`);
`set_banned` → `PUT /auth/v1/admin/users/{id}` {ban_duration: "876000h" | "none"} (service key);
`sign_out` → `POST /auth/v1/logout` (Bearer).
Error mapping: 400/401 with `invalid_credentials` or `invalid_grant` → `InvalidCredentials`; 403/`otp_expired`/`flow_state_not_found` on verify → `InvalidToken`; 422 `weak_password` → `WeakPassword`; 422 `email_exists`/`user_already_exists` → `UserAlreadyRegistered`; 429 → `RateLimited`; 5xx, timeouts, connection errors → `ProviderUnavailable`.

- [ ] **Step 1: Failing tests** (respx): one success test per method asserting URL, query, headers (`apikey` = anon or service as specified; Bearer only for user token; **no service key ever in Authorization**), body; one test per error mapping; `test_sign_out_swallows_errors`; `test_secrets_not_in_exception_messages`; FakeAuthProvider behaviour tests (sign-in, invite then verify then set password, reset e-mail captured, banned user cannot sign in).
- [ ] **Step 2–4:** FAIL → implement → PASS. **Step 5:** Commit `feat(accounts): add Supabase Auth adapter with fake provider`.

### Task 4: Login throttling

**Files:** `LoginAttempt` model (+migration) in accounts; `masar/accounts/throttle.py`; Test `tests/accounts/test_throttle.py`.

**Interfaces:** `LoginAttempt(key unique, failures int, first_failure_at, locked_until null)`; `is_locked(email, ip) -> bool`; `register_failure(email, ip) -> None`; `reset(email, ip) -> None`. Keys `email:<lowercased>` and `ip:<address>`; window 15 min; threshold 5; lock 15 min (constants in module).

- [ ] **Step 1: Failing tests** — `test_locks_after_five_failures_by_email`, `test_locks_after_five_failures_by_ip`, `test_window_expiry_resets_count` (freeze time via `django.utils.timezone.now` patch), `test_lock_expires`, `test_reset_clears_email_and_ip`.
- [ ] **Step 2–4.** **Step 5:** Commit `feat(accounts): add database-backed login throttling`.

### Task 5: Sign-in, sign-out and login-required by default

**Files:** `services.sign_in/sign_out`, `forms.LoginForm`, views/urls, `templates/layouts/auth.html`, `templates/accounts/login.html`; settings: add `django.contrib.auth.middleware.LoginRequiredMiddleware`, `LOGIN_URL="accounts:login"`, `LOGIN_REDIRECT_URL="core:home"`; mark `health`, `set_language`, `styleguide`, auth views `@login_not_required`; app shell user menu (name, profile, change password, sign out POST); update existing tests that fetch `/ar/` anonymously to use a logged-in client fixture (`tests/conftest.py`: `user_factory`, `logged_in_client`).

**Interfaces:**
```python
sign_in(request, email, password) -> User      # raises SignInError(code: "invalid"|"locked"|"unavailable")
    # throttle check → provider.sign_in → find active User by supabase_uid, else by e-mail when supabase_uid
    # is null (first sign-in after invitation accepted elsewhere) and store uid → django login(ModelBackend)
    # → set session language from preferred_language → audit LOGIN; failures audit LOGIN_FAILED {reason}
sign_out(request) -> None                       # provider.sign_out best effort, django logout, audit LOGOUT
URLs: /<lang>/auth/login/ (GET/POST), /<lang>/auth/logout/ (POST only)
```
- [ ] **Step 1: Failing tests** — `test_anonymous_page_redirects_to_login`, `test_health_and_static_stay_public`, `test_login_success_creates_session_and_audits`, `test_login_sets_preferred_language`, `test_login_wrong_password_generic_message`, `test_login_unknown_local_user_fails` (Review Focus 4), `test_login_inactive_user_fails`, `test_login_links_supabase_uid_on_first_login`, `test_login_locked_after_failures`, `test_login_provider_down_shows_friendly_error` (Review Focus 1), `test_login_rejects_external_next` (Review Focus 3), `test_logout_requires_post_and_audits`, `test_deactivated_user_session_is_rejected` (existing session stops working after `is_active=False`), existing i18n/layout/security tests updated to the logged-in client.
- [ ] **Step 2–4.** **Step 5:** Commit `feat(accounts): add Supabase sign-in, sign-out and login-required default`.

### Task 6: Password flows

**Files:** services `request_password_reset`, `confirm_email_token`, `set_password`, `change_password`; forms; views; templates `forgot_password.html`, `set_password.html`, `change_password.html`, `confirm_error.html`.

**Interfaces / URLs:**
```
/<lang>/auth/forgot-password/  → request_password_reset(email, redirect_to=<site>/auth/confirm) — same message always; audit PASSWORD_RESET_REQUESTED (no actor; changes {"email_hash": sha256})
/auth/confirm?token_hash=…&type=recovery|invite   (NOT language-prefixed: matches the Supabase template)
    → confirm_email_token(request, token_hash, type): provider.verify → local active user (by uid, or by e-mail for invite)
      → store {"uid","access_token","purpose","expires": now+15min} in session["masar_pending_password"] → redirect /<lang>/auth/set-password/
      errors → confirm_error page (Review Focus 2)
/<lang>/auth/set-password/     (login not required, needs pending session) → set_password(request, new_password)
      → provider.update_password → mark invite accepted (supabase_uid set) → clear pending → sign the user in → audit PASSWORD_SET
/<lang>/auth/change-password/  (login required) → change_password(request, current, new): provider.sign_in(email,current) then update_password; audit PASSWORD_CHANGED
```
Password rules shown and validated in the form: min 12 characters, at least one letter and one digit; confirmation must match; `WeakPassword` from Supabase shown as form error.

- [ ] **Step 1: Failing tests** — forgot: `test_forgot_password_same_message_for_unknown_email`, `test_forgot_password_sends_reset_with_confirm_redirect`; confirm: `test_confirm_valid_recovery_redirects_to_set_password`, `test_confirm_invalid_token_shows_error_and_stores_nothing`, `test_confirm_missing_params`, `test_confirm_unknown_type_rejected`, `test_confirm_for_inactive_user_rejected`; set: `test_set_password_requires_pending_state`, `test_set_password_expired_pending_state`, `test_set_password_success_signs_in_and_clears_token`, `test_set_password_mismatch_and_weak_rules`; change: `test_change_password_wrong_current`, `test_change_password_success_audits`; `test_pending_token_never_rendered_in_html`.
- [ ] **Step 2–4.** **Step 5:** Commit `feat(accounts): add forgot, reset, invitation and change password flows`.

### Task 7: User management and profile

**Files:** services `invite_user`, `update_user`, `deactivate_user`, `reactivate_user`, `update_profile`; forms; views; templates `users/list.html`, `users/invite.html`, `users/edit.html`, `profile.html`; navigation entry "Users" visible only with `MANAGE_USERS`.

**Interfaces:**
```python
invite_user(actor, *, email, full_name, roles: set[Role], language) -> User
    # can(MANAGE_USERS); e-mail unique (case-insensitive); ≥1 role; create local user (is_active=True, supabase_uid=None)
    # → provider.invite(redirect_to=<site>/auth/confirm, data={"full_name"}) → store returned uid → audit USER_INVITED
    # provider error → transaction rolled back and shown as a form error; UserAlreadyRegistered → message
    #   "already registered in the identity service; contact support" (no silent linking)
update_user(actor, user, *, full_name, roles, language) -> User          # audit USER_UPDATED {before, after}
deactivate_user(actor, user) -> None    # last-active-admin guard; provider.set_banned(True) if uid; audit
reactivate_user(actor, user) -> None    # provider.set_banned(False); audit
update_profile(user, *, full_name, language) -> User
LastAdminError, PermissionDenied
URLs: /<lang>/users/ (list, search by name/e-mail incl. Arabic, filter role/status), /<lang>/users/invite/,
      /<lang>/users/<id>/edit/, POST /<lang>/users/<id>/deactivate/, POST /<lang>/users/<id>/reactivate/,
      POST /<lang>/users/<id>/resend-invite/, /<lang>/profile/
```
- [ ] **Step 1: Failing tests** — `test_non_admin_gets_403_on_user_pages` (each role), `test_invite_creates_user_sends_invite_and_audits`, `test_invite_duplicate_email_rejected`, `test_invite_requires_a_role`, `test_invite_provider_failure_rolls_back`, `test_update_roles_audits_before_after`, `test_cannot_remove_last_admin_role` (Review Focus 5), `test_cannot_deactivate_last_admin`, `test_deactivate_bans_in_supabase_and_audits`, `test_reactivate_unbans`, `test_resend_invite`, `test_user_list_search_arabic_and_filters`, `test_profile_updates_language`, `test_users_nav_visible_only_to_admin`.
- [ ] **Step 2–4.** **Step 5:** Commit `feat(accounts): add administrator user management and profile`.

### Task 8: Bootstrap administrator, Supabase setup guide, translations

**Files:** `bootstrap_admin` command; `docs/06-deployment/supabase-auth.md`; update `docs/06-deployment/wasmer-supabase.md` (§5 new variables, §7 first administrator); Arabic translations for all new strings.

**Interfaces:** `python manage.py bootstrap_admin` — reads `MASAR_BOOTSTRAP_ADMIN_EMAIL` (+ optional `MASAR_BOOTSTRAP_ADMIN_NAME`); if no active ADMIN exists, invites that e-mail as ADMIN (idempotent: does nothing when an active admin exists or the variable is empty); exit code 0 in both cases; prints what it did. Deployment: Wasmer start command becomes `python manage.py bootstrap_admin && python -m uvicorn config.asgi:application --host 0.0.0.0 --port 8000`. `MASAR_SITE_URL` setting (e.g. `https://masar.wasmer.app`) used to build `redirect_to`.

- [ ] **Step 1: Failing tests** — `test_bootstrap_invites_first_admin`, `test_bootstrap_noop_when_admin_exists`, `test_bootstrap_noop_without_env`, `test_redirect_urls_use_site_url`.
- [ ] **Step 2–4.** Supabase guide: Authentication → Sign In / Providers: disable "Allow new users to sign up"; URL Configuration: Site URL `https://masar.wasmer.app`, redirect allow-list `https://masar.wasmer.app/auth/confirm`; Email templates *Invite user* and *Reset password* with `{{ .SiteURL }}/auth/confirm?token_hash={{ .TokenHash }}&type=invite|recovery` (bilingual template text provided); password policy min length 12 + letters and digits; custom SMTP before go-live. `makemessages` + Arabic `.po` + `compilemessages`. **Step 5:** Commit `feat(accounts): add bootstrap admin command and Supabase Auth setup guide`.

### Task 9: Review, deployment and PR

- [ ] Full suite + coverage ≥ 85 % (accounts/audit ≥ 95 %), lint, `check --deploy`; browser check of every auth page in ar/en (desktop + mobile).
- [ ] Final whole-branch review; Critical/Important fixed with RED→GREEN tests.
- [ ] `docs/04-development/m2-review.md`; docs index; push; PR → `develop`.
- [ ] After merge and release: stakeholder applies Supabase settings (guide) and Wasmer variables (`MASAR_SITE_URL`, `MASAR_BOOTSTRAP_ADMIN_EMAIL`, start command); verify invitation e-mail → set password → sign in on `https://masar.wasmer.app`.
