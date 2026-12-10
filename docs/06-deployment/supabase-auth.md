# Supabase Auth Setup for Masar

| Item | Value |
|---|---|
| Applies to | Masar ≥ M2 (accounts and sign-in) |
| Project | `masar` — `https://blyyesxuoevwztkarbfq.supabase.co` |
| Who | Project owner, in the Supabase dashboard (one-time per environment) |
| Last updated | 2026-12-10 |

Masar uses Supabase Auth only for credentials: sign-in, invitations and password reset. Roles,
permissions and everything else stay in Masar. These dashboard settings make Supabase behave the
way Masar expects. Menu names can differ slightly between dashboard versions.

## 1. Disable public sign-up

**Authentication → Sign In / Providers → User Signups**: turn **off** "Allow new users to sign
up". Accounts are created only when a Masar administrator sends an invitation.

Keep the **Email** provider enabled.

## 2. URL configuration

**Authentication → URL Configuration**:

| Setting | Value |
|---|---|
| Site URL | `https://masar.wasmer.app` |
| Redirect URLs | `https://masar.wasmer.app/auth/confirm` |

`{{ .SiteURL }}` in the e-mail templates uses the Site URL. It must match Masar's
`MASAR_SITE_URL` variable.

## 3. E-mail templates

**Authentication → Emails → Templates**. Masar verifies links on the server through
`/auth/confirm` with a `token_hash`, so the **links** must have exactly the form below. The text
around them can be adjusted.

### Invite user

Subject: `دعوة للانضمام إلى مسار | Invitation to Masar`

```html
<div dir="rtl" style="font-family: Tahoma, Arial, sans-serif">
  <h2>مرحبًا بك في مسار</h2>
  <p>تمت دعوتك لاستخدام نظام مسار لدعم قرارات استمرارية الأعمال.</p>
  <p>لتفعيل حسابك وتعيين كلمة المرور، اضغط الرابط التالي:</p>
  <p><a href="{{ .SiteURL }}/auth/confirm?token_hash={{ .TokenHash }}&type=invite">تفعيل الحساب</a></p>
  <p>إذا لم تكن تتوقع هذه الدعوة، تجاهل هذه الرسالة.</p>
</div>
<hr>
<div dir="ltr" style="font-family: Arial, sans-serif">
  <h2>Welcome to Masar</h2>
  <p>You have been invited to Masar, the business continuity decision support system.</p>
  <p><a href="{{ .SiteURL }}/auth/confirm?token_hash={{ .TokenHash }}&type=invite">Activate your account</a></p>
  <p>If you were not expecting this invitation, you can ignore this e-mail.</p>
</div>
```

### Reset password

Subject: `إعادة تعيين كلمة المرور | Reset your Masar password`

```html
<div dir="rtl" style="font-family: Tahoma, Arial, sans-serif">
  <h2>إعادة تعيين كلمة المرور</h2>
  <p>تلقّينا طلبًا لإعادة تعيين كلمة مرور حسابك في مسار.</p>
  <p><a href="{{ .SiteURL }}/auth/confirm?token_hash={{ .TokenHash }}&type=recovery">تعيين كلمة مرور جديدة</a></p>
  <p>إذا لم تطلب ذلك، تجاهل هذه الرسالة؛ ستبقى كلمة مرورك كما هي.</p>
</div>
<hr>
<div dir="ltr" style="font-family: Arial, sans-serif">
  <h2>Reset your password</h2>
  <p>We received a request to reset the password of your Masar account.</p>
  <p><a href="{{ .SiteURL }}/auth/confirm?token_hash={{ .TokenHash }}&type=recovery">Set a new password</a></p>
  <p>If you did not ask for this, ignore this e-mail; your password stays the same.</p>
</div>
```

The links expire after Supabase's configured OTP expiry (default 1 hour) and can be used once.

## 4. Password policy

**Authentication → Sign In / Providers → Email** (or **Auth → Policies**, depending on the
dashboard version):

| Setting | Value |
|---|---|
| Minimum password length | 12 |
| Password requirements | Letters and digits |
| Secure password change | Optional (Masar re-checks the current password itself) |

Masar enforces the same rules in its forms.

## 5. E-mail delivery (before go-live)

Supabase's built-in e-mail sender is rate-limited (a few e-mails per hour) and intended for
testing only. Before real users are invited, configure **Authentication → Emails → SMTP
Settings** with the organization's mail server (host, port, user, password, sender address such
as `masar@organization.example`). Use an SPF/DKIM-aligned sender so that invitations do not land
in spam.

Gmail (quick start, used for the first deployment): host `smtp.gmail.com`, **port `587`**
(STARTTLS), user = the Gmail address, password = a Google *App Password* (requires 2-step
verification; never the account password). Port `465` did not deliver invitations from Supabase
in our deployment; `587` did. Gmail limits daily sending and shows the Gmail address as sender,
so move to the organization's mail server before go-live.

## 6. Keys used by Masar

| Wasmer variable | Supabase value | Notes |
|---|---|---|
| `SUPABASE_URL` | Project URL | |
| `SUPABASE_ANON_KEY` | Publishable key (`sb_publishable_…`) | Sign-in, verify, password reset |
| `SUPABASE_SERVICE_ROLE_KEY` | Secret key (`sb_secret_…`) | Invitations and deactivation (ban). Server only. |

Masar sends both keys in the `apikey` header and never to the browser.

## 7. Verification checklist

| # | Check | Expected |
|---|---|---|
| 1 | Bootstrap: deploy with `MASAR_BOOTSTRAP_ADMIN_EMAIL` set | Invitation e-mail arrives; link opens `https://masar.wasmer.app/auth/confirm?...` and redirects to "Set your password" |
| 2 | Set a password, then sign out and sign in again | Signed in; dashboard shown in the preferred language |
| 3 | Forgot password with the admin e-mail | Reset e-mail arrives; new password works |
| 4 | Forgot password with an unknown e-mail | Same on-screen message; no e-mail sent |
| 5 | Supabase → Authentication → Users | Only invited users; public sign-up disabled |
| 6 | Deactivate a test user in Masar | The user appears as banned in Supabase and cannot sign in |
