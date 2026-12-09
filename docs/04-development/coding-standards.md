# Coding Standards

## Architecture rules (from the design document §4.1)

- **Views are thin**: parse input, call an application service, render. No business rules in
  views or templates.
- **Application services** (`<app>/services.py`) are the only code that writes data. Each
  public function validates input, checks permissions, runs in one transaction and records
  an audit event.
- **Selectors** (`<app>/selectors.py`) hold read queries (select_related/prefetch in one
  place).
- **Domain engine** (`masar/domain/tdrp`) imports nothing from Django. Inputs and outputs
  are frozen dataclasses. Each rule function is named after its rule ID
  (`_tdrp_05_mtpd`).
- **External services** sit behind interfaces with a fake implementation for tests.
- **Permissions** go through one policy module (`core/permissions.py`, from M2).

## Python

- Formatting and linting: `ruff format`, `ruff check` (rules `E,F,I,B,UP,DJ,S`), line length
  100.
- Type hints on public functions; docstrings explain *why*, not *what*.
- Never hard-code organization-specific values; configuration lives in the database or in
  environment variables.
- Raise domain-specific exceptions from services; views convert them to user messages.
- Comments and identifiers in English.

## Django

- Custom user model: `accounts.User` (`settings.AUTH_USER_MODEL`).
- Every model: `__str__`, `Meta.verbose_name(_plural)` translated, explicit `on_delete`.
- Migrations are committed and reviewed; never edit an applied migration.
- All user-facing strings wrapped with `gettext`/`{% translate %}`; both `.po` files updated.

## Templates and front end

- Extend `layouts/app_shell.html` for application pages.
- Logical direction utilities only; `dir="auto"` for user text (component `user_text.html`).
- Reuse components in `templates/components/`; add new ones there.
- No inline scripts or styles (CSP). Alpine components registered in `static/js/app.js`.
- Colour is never the only carrier of meaning: badges always include a text label.

## Tests

- Test-driven: write the failing test first.
- `tests/` mirrors the package layout; test names describe behaviour.
- Domain engine: 100 % coverage, table-driven tests per rule, Hypothesis invariants, golden
  scenarios.
- Views: test each role's allowed/forbidden access and both languages.
- Coverage gate: 85 % overall (CI).

## Security checklist for every change

- Authorization checked in the service (not only hidden in the template).
- No raw SQL with string formatting; ORM or parameterized queries only.
- No secrets in code, logs or error messages.
- User input validated by forms/serializers; uploaded files checked for type and size.
