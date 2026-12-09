# Local Development Setup

## Prerequisites

| Tool | Version | Purpose |
|---|---|---|
| Python | 3.12 or 3.13 (Wasmer runs 3.13) | Application |
| [uv](https://docs.astral.sh/uv/) | ≥ 0.5 | Environment and dependency management |
| PostgreSQL | ≥ 14 (16 recommended) | Database (same engine as Supabase) |
| GNU gettext | ≥ 0.19 | `makemessages` / `compilemessages` |
| Node.js | ≥ 20 (optional) | Rebuilding Tailwind CSS and vendored assets only |

## 1. Install

```bash
git clone https://github.com/Mahmood-Anaam/masar.git
cd masar
git switch develop
uv sync                       # creates .venv with runtime + dev dependencies
uv run pre-commit install     # optional: lint/format on every commit
cp .env.example .env
```

## 2. Database

```bash
sudo -u postgres createuser -P masar      # enter password: masar
sudo -u postgres createdb -O masar masar
sudo -u postgres psql -c "ALTER ROLE masar CREATEDB;"   # lets the test runner create test_masar
```

The default `DATABASE_URL` in `.env.example` is
`postgresql://masar:masar@localhost:5432/masar`.

## 3. Run

```bash
uv run python manage.py migrate
uv run python manage.py runserver
```

Open <http://127.0.0.1:8000/> (redirects to `/ar/`). The design-system reference is at
`/ar/styleguide/` and `/en/styleguide/` (only when `DJANGO_DEBUG=true`).
Health endpoint: <http://127.0.0.1:8000/health/>.

## 4. Tests and quality checks

```bash
uv run pytest                          # all tests
uv run pytest --cov                    # with coverage (CI requires ≥ 85 %)
uv run ruff check . && uv run ruff format --check .
uv run python manage.py makemigrations --check --dry-run
```

## 5. Translations

```bash
uv run python manage.py makemessages -l ar -l en --ignore=.venv --ignore=node_modules --no-obsolete
# edit locale/ar/LC_MESSAGES/django.po (msgstr values)
uv run python manage.py compilemessages --ignore=.venv
```

Commit both `.po` and `.mo` files; CI fails if the compiled files are out of date.

## 6. Front-end assets

Compiled CSS and vendored libraries are committed, so Node.js is not needed to run Masar.
After changing templates, Tailwind classes or `static/src/tailwind.css`:

```bash
npm install
npm run build          # vendor JS/fonts into static/ and rebuild static/css/app.css
npm run watch:css      # rebuild CSS on change while developing
```

Rules:
- Use logical direction utilities (`ms-`, `me-`, `ps-`, `pe-`, `start-`, `end-`,
  `text-start`) — never `ml-`, `mr-`, `left-`, `right-`, `text-left` (a test enforces it).
- Render user-entered text with `{% include "components/user_text.html" with text=… %}`
  (`dir="auto"`).
- No inline `<script>` or `style=""`: the Content Security Policy blocks them. Register
  Alpine components in `static/js/app.js`.

## 7. Settings modules

| Module | Use |
|---|---|
| `config.settings.dev` | Local development (default for `manage.py`) |
| `config.settings.test` | Test suite (set in `pyproject.toml`) |
| `config.settings.prod` | Wasmer Edge (default for `config/wsgi.py`) |

All deployment-specific values come from environment variables listed in `.env.example`.
