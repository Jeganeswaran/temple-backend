# OurTemples API

Django REST Framework backend for **OurTemples**, a multilingual (English / हिन्दी / తెలుగు / தமிழ்) directory of
Hindu temples. It serves the catalogue the Next.js frontend currently keeps as static TypeScript data, and adds
accounts, favourites, community temple submissions with moderation, a contact inbox, and Elasticsearch-powered search.

- **API docs:** `/api/docs/` (Swagger UI), `/api/redoc/` (ReDoc), `/api/schema/` (OpenAPI 3)
- **Admin:** `/admin/` (path configurable with `DJANGO_ADMIN_URL`)

---

## Technology stack

| Concern | Choice | Version |
|---|---|---|
| Language | Python | 3.12 – 3.14 (developed on 3.14.11) |
| Framework | Django + Django REST Framework | 6.1.4 / 3.18.3 |
| Database | PostgreSQL (psycopg 3) | 18 |
| Search | Elasticsearch + official Python client | 9.6.0 / 9.6.2 |
| Auth | Simple JWT (rotation + blacklist) | 5.5.1 |
| Filtering | django-filter | 26.2 |
| API docs | drf-spectacular | 0.30.0 |
| Config | django-environ | 0.14.0 |
| CORS | django-cors-headers | 4.9.0 |
| Images | Pillow | 13.0.0 |
| Passwords | Argon2 (argon2-cffi) | 25.1.0 |
| Cache / throttling (prod) | Redis | 8 |
| Background tasks | Django's built-in `django.tasks` | — |
| App server | Gunicorn (gthread) + WhiteNoise for static | 27.0.1 / 6.12.0 |
| Tests / lint | pytest, pytest-django, Factory Boy, Ruff | 9.2 / 4.14 / 3.3 / 0.17 |

Exact pins are in [requirements/](requirements/). Simple JWT 5.5.1 doesn't list Django 6.x in its package classifiers
yet. The full auth test suite passes against Django 6.1.4, but re-check this when upgrading.

**No Celery.** Django 6's built-in tasks framework runs search indexing and email in-process today
(`ImmediateBackend`). To move them to a worker, point `TASKS_BACKEND` at a worker backend (for example the
`django-tasks` database backend). Task code doesn't change.

---

## Architecture

### Apps (bounded contexts)

| App | Responsibility |
|---|---|
| `common` | Base models, localized-field validators, response envelope, exception handler, pagination, role permissions, request-ID middleware, health checks |
| `accounts` | Custom `User` (email login, UUID pk, roles), registration and activation, JWT login/refresh/logout, password change and reset, profile |
| `temples` | Catalogue: deities, regions, architecture styles, temples (opening windows, ritual schedule), temple groups and yatra circuits, nearby queries, seed import |
| `festivals` | Dated festival calendar (upcoming first) |
| `favorites` | A user's saved temples |
| `contributions` | "Suggest a temple" submissions with photos and a moderation workflow; contact messages |
| `search` | Elasticsearch index definition, sync, zero-downtime rebuilds, multilingual search and autocomplete, database fallback |

### Layers inside each app

```
request → View (HTTP, auth, permissions, serializer, response)
            ├─ Serializer (validate input / shape output; no business logic)
            ├─ Service    (writes + business rules, transactions)          ← services/
            └─ Selector   (reads, query optimisation, no side effects)     ← selectors/
                         → Models (schema, constraints)
```

Dependencies point one way: `search` depends on `temples`, and `temples` knows nothing about search. Index syncing is
wired through Django signals inside the `search` app.

### Project layout

```
temple-backend/
├── config/
│   ├── settings/{base,development,production,test}.py
│   ├── urls.py  asgi.py  wsgi.py  gunicorn.conf.py
├── apps/
│   ├── common/        models.py validators.py fields.py renderers.py exceptions.py pagination.py
│   │                  permissions.py middleware.py schema.py views.py
│   ├── accounts/      models/ serializers/ services/ selectors/ views/ urls/ tokens.py tasks.py tests/
│   ├── temples/       models/ serializers/ services/ selectors/ views/ filters.py urls.py
│   │                  fixtures/catalog_seed.json management/commands/seed_catalog.py tests/
│   ├── festivals/     models.py selectors.py services.py serializers.py filters.py views.py tests/
│   ├── favorites/     models.py selectors.py services.py serializers.py views.py tests/
│   ├── contributions/ models.py images.py selectors.py services.py serializers.py views.py tests/
│   └── search/        client.py documents.py indexing.py queries.py services.py tasks.py signals.py
│                      views.py management/commands/search_index.py tests/
├── requirements/{base,development,production}.txt
├── scripts/{backup_db.sh,restore_db.sh}
├── .env.example  .env.production.example  pyproject.toml  manage.py
└── .github/workflows/ci.yml
```

### Data model (ER diagram)

Localized text is stored as JSON keyed by locale (`{"en": "...", "hi": "...", "te": "...", "ta": "..."}`). English is
required and validated. That matches the frontend's `Localized` type and keeps one row per entity.

```mermaid
erDiagram
    USER ||--o{ FAVORITE : saves
    USER ||--o{ TEMPLE_SUBMISSION : submits
    TEMPLE ||--o{ FAVORITE : "favorited by"
    DEITY ||--o{ TEMPLE : "presides over"
    REGION ||--o{ TEMPLE : contains
    ARCHITECTURE_STYLE ||--o{ TEMPLE : "built in"
    REGION |o--o| TEMPLE : "represented by"
    TEMPLE ||--o{ OPENING_WINDOW : "open during"
    TEMPLE ||--o{ SCHEDULE_ENTRY : "ritual schedule"
    TEMPLE_GROUP }o--o{ TEMPLE : members
    TEMPLE |o--o{ FESTIVAL : "associated with"
    TEMPLE_SUBMISSION ||--o{ SUBMISSION_PHOTO : has
    DEITY |o--o{ TEMPLE_SUBMISSION : suggested
    REGION |o--o{ TEMPLE_SUBMISSION : suggested

    USER { uuid id PK; string email UK "case-insensitive"; string role "member|moderator|admin"; string preferred_language; bool is_active }
    DEITY { bigint id PK; string code UK "Shiva"; json label; string icon }
    REGION { bigint id PK; string code UK "south"; json label; uuid representative_temple_id FK }
    ARCHITECTURE_STYLE { bigint id PK; string code UK; json label }
    TEMPLE { uuid id PK; slug slug UK; json name; json location; json description; json history; decimal latitude; decimal longitude; string era_kind; int era_year; int best_month_from; int best_month_to; bool is_published }
    OPENING_WINDOW { bigint id PK; uuid temple_id FK; string opens_at "HH:MM"; string closes_at; int position }
    SCHEDULE_ENTRY { bigint id PK; uuid temple_id FK; string event; string time; int position }
    TEMPLE_GROUP { uuid id PK; slug slug UK; json name; int total }
    FESTIVAL { uuid id PK; date date; slug slug; uuid temple_id FK; json name; json place }
    FAVORITE { bigint id PK; uuid user_id FK; uuid temple_id FK }
    TEMPLE_SUBMISSION { uuid id PK; string temple_name; string status "pending|approved|rejected"; uuid submitted_by FK; uuid reviewed_by FK }
    SUBMISSION_PHOTO { uuid id PK; uuid submission_id FK; image image; string content_type }
    CONTACT_MESSAGE { uuid id PK; string email; string subject; text message; bool is_resolved }
```

Integrity rules enforced in the database, not only in code:

- A dated era needs a year and an ancient era must not have one. Best months fall in 1–12, silhouette in 0–2, and coordinates stay within range.
- An opening window must open before it closes. Windows that cross midnight are stored as two windows, as in the frontend.
- Unique: temple and group slugs, reference `code`s, `(user, temple)` favourites, `(date, slug)` festivals, a case-insensitive user email, and `(temple, position)` for list items.
- A submission's `reviewed_at` is set exactly when its status is no longer `pending`.
- Reference data is `PROTECT`ed: you can't delete a deity that still has temples.

---

## API

All endpoints are under `/api/v1/`. Public reads need no auth. Writes need `Authorization: Bearer <access token>`.

### Response format

```json
{ "success": true,  "message": "Data retrieved successfully.", "data": { }, "meta": { } }
{ "success": false, "message": "Validation failed.", "code": "validation_error", "errors": { "email": ["Enter a valid email address."] } }
```

Paginated lists put `meta.pagination = {page, page_size, total_items, total_pages, next, previous}` on the envelope
(`?page=`, `?page_size=` up to 100). Stack traces and internal errors never reach clients: unexpected errors are logged
with the request ID (also returned in the `X-Request-ID` header) and come back as a generic `server_error`.

### Endpoints

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `auth/register/` | public, throttled | Create an inactive account and email an activation link |
| POST | `auth/activate/` · `auth/activate/resend/` | public | Activate from `{uid, token}` / resend the link |
| POST | `auth/login/` | public, throttled | `{email, password}` → `{access, refresh}` |
| POST | `auth/token/refresh/` | public | Rotate the refresh token (the old one is blacklisted) |
| POST | `auth/logout/` | user | Blacklist a refresh token |
| POST | `auth/password/change/` | user | Change the password and revoke every refresh token |
| POST | `auth/password/reset/` · `…/confirm/` | public, throttled | Email a reset link / set a new password |
| GET, PATCH | `accounts/me/` | user | Profile (`full_name`, `preferred_language`) |
| GET, POST | `accounts/me/favorites/` | user | List / add a favourite (`{temple: slug}`, idempotent) |
| DELETE | `accounts/me/favorites/{slug}/` | user | Remove a favourite (idempotent) |
| GET | `deities/` · `regions/` · `architecture-styles/` (`/{code}/`) | public | Reference data with temple counts |
| GET | `temple-groups/` (`/{slug}/`) | public | Groups and yatra circuits (detail includes member temple cards) |
| GET | `temples/` | public | Filters: `q`, `deity`, `region`, `architecture`, `group`; `ordering` |
| GET | `temples/{slug}/` | public | Full temple: era, schedule, opening hours, groups… |
| POST, PUT, PATCH, DELETE | `temples/` · `temples/{slug}/` | moderator | Maintain the catalogue |
| GET | `temples/{slug}/nearby/?limit=` | public | Nearest temples to a temple |
| GET | `temples/near/?lat=&lng=&radius_km=&limit=` | public | Nearest temples to a point ("near you") |
| GET | `festivals/` | public | Calendar, upcoming first. Filters: `when=upcoming\|past`, `temple`, `date_from`, `date_to`, `year` |
| GET | `festivals/next/` | public | Next upcoming festival |
| POST, PUT, PATCH, DELETE | `festivals/…` | moderator | Maintain the calendar |
| GET | `search/temples/` | public, throttled | Elasticsearch search: `q`, filters, `lat`/`lng`/`radius_km`, `sort=relevance\|distance\|name` |
| GET | `search/suggest/?q=` | public, throttled | Autocomplete |
| POST | `submissions/` | public, throttled | Suggest a temple (`multipart/form-data`, up to 5 photos) |
| GET | `submissions/` (`/{id}/`) | owner / moderator | Members see their own; moderators see all (`?status=`) |
| POST | `submissions/{id}/review/` | moderator | `{decision: approved\|rejected, notes}` (409 if already reviewed) |
| GET | `submissions/{id}/photos/{photo_id}/` | owner / moderator | Photo download (never public media) |
| POST | `contact-messages/` | public, throttled | Contact form |
| GET, PATCH | `contact-messages/` (`/{id}/`) | moderator | Read the inbox / mark resolved |
| GET | `/api/health/` · `/api/health/live/` | public | Readiness (DB + search) / liveness |

Temple responses mirror the frontend's `Temple` type in snake_case: `coordinates: {lat, lng}`,
`era: {kind, year, circa}`, `tint: [from, to]`, `open_hours: [["05:00", "12:30"], …]`, `best_months: [9, 2]`.

### Roles

| Role | Can |
|---|---|
| anonymous | Read the catalogue, search, submit temples, send contact messages |
| `member` | The above, plus manage their profile and favourites and view their own submissions |
| `moderator` | The above, plus write the catalogue and festivals, see unpublished temples, review submissions, read the contact inbox |
| `admin` | Everything, including the Django admin (superusers get this role) |

Roles are assigned in the Django admin. Every check runs on the backend: permission classes for roles, object-level
checks for ownership, and visibility-scoped querysets, so another user's submission is a 404, not a 403.

---

## Search (Elasticsearch)

- **Index:** one versioned index (`ourtemples_temples_<timestamp>`) behind the alias `ourtemples_temples`, with `dynamic: strict` mappings.
- **Multilingual analysis:** English gets possessive handling, ASCII folding ("Kashi" matches "Kāshī"), stopwords and stemming. Hindi gets Indic and Hindi normalization, stopwords and stemming. Telugu and Tamil get Indic normalization, since Elasticsearch ships no stemmers for them.
- **Query:** typo-tolerant `best_fields` across name, tag, place, deity, region, group, festival, architecture and description in every language, boosted in that order. A `bool_prefix` clause on a `search_as_you_type` field makes partial words like "tiru" find Tirupati. Optional filters cover deity, region, architecture, group, and a `geo_distance` radius. Sorting is by relevance, distance or name.
- **Source of truth:** Elasticsearch returns only IDs. Rows are loaded from PostgreSQL in relevance order, so results are never stale and unpublished temples never leak.
- **Sync:** saving a temple, a deity/region/style label or a group membership queues a re-index *after the transaction commits*. If Elasticsearch is down, the write still succeeds, the failure is logged, and a rebuild repairs the index.
- **Zero-downtime rebuild:** `python manage.py search_index rebuild` builds a fresh index, swaps the alias atomically, and drops the old index. Other actions are `ensure` and `status`.
- **Graceful degradation:** if the cluster is unreachable, search and suggest fall back to a substring match in the database across all locales. `meta.backend` reports `elasticsearch` or `database`, and `/api/health/` reports `degraded`.

---

## Local development

Prerequisites: PostgreSQL 18 and (optionally) Elasticsearch 9.6 running locally. Without `DATABASE_URL` the app
falls back to SQLite for tests; without Elasticsearch, search uses the database fallback.

```bash
python -m venv .venv && . .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements/development.txt
cp .env.example .env                                   # set DATABASE_URL (PostgreSQL) and ELASTICSEARCH_URL
python manage.py migrate
python manage.py seed_catalog                          # works without Elasticsearch (prints a warning)
python manage.py createsuperuser
python manage.py runserver
```

Emails (activation, password reset, review outcomes) print to the console in development (`EMAIL_URL=consolemail://`).

### Seed data

[apps/temples/fixtures/catalog_seed.json](apps/temples/fixtures/catalog_seed.json) is an export of the frontend's
`src/features/*/data/*.ts`: 18 temples, 8 deities, 4 regions, 6 styles, 10 groups and 4 festivals. `seed_catalog` is
idempotent. Re-run it after editing the JSON, or pass `--file other.json`.

### Tests and quality

```bash
pytest                          # 187 tests; uses DATABASE_URL if set, else in-memory SQLite
ruff check . && ruff format --check .
python manage.py makemigrations --check --dry-run
python manage.py spectacular --validate --fail-on-warn --file schema.yml
```

Tests marked `elasticsearch` run end to end against a live cluster when `ELASTICSEARCH_URL` is reachable, and are
skipped otherwise. CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs the full suite against PostgreSQL 18
and Elasticsearch 9.6.

---

## Production deployment

1. `cp .env.production.example .env.production`, then fill in every value. Generate secrets with
   `python -c "import secrets; print(secrets.token_urlsafe(64))"`.
2. Provision PostgreSQL 18, Redis 8 and Elasticsearch 9.6, then install the app on the host:
   ```bash
   python -m venv .venv && . .venv/bin/activate
   pip install -r requirements/production.txt
   set -a && . ./.env.production && set +a       # or load the variables via your process manager
   python manage.py migrate --noinput
   python manage.py collectstatic --noinput
   python manage.py search_index ensure
   ```
3. Run Gunicorn (gthread) as a non-root user under a process manager such as systemd:
   `gunicorn config.wsgi:application -c config/gunicorn.conf.py` (binds `127.0.0.1:8000` by default; override with
   `GUNICORN_BIND`).
4. Put a TLS-terminating reverse proxy in front, such as nginx, Caddy or a cloud load balancer. Set `NUM_PROXIES` so
   throttling sees real client IPs.
5. `python manage.py seed_catalog` (first deploy only), then `createsuperuser`.

What the production settings enforce: `DEBUG=False`, mandatory `ALLOWED_HOSTS`/`CORS_ALLOWED_ORIGINS`/`CACHE_URL`,
SSL redirect (health checks exempt), HSTS, secure and HttpOnly cookies, `X-Frame-Options: DENY`, nosniff, and a strict
referrer policy. Static files are served by WhiteNoise with hashed names. Redis is required so throttling state is
shared across workers.

**Media:** submission photos are stored under `MEDIA_ROOT` and served only through the authenticated photo endpoint.
For multiple hosts, switch `STORAGES["default"]` to S3 or GCS (django-storages).

**Backups:** run `scripts/backup_db.sh` on a daily timer (needs `pg_dump` and `DATABASE_URL`). It writes a compressed `pg_dump` to `./backups/` and prunes
dumps older than `KEEP_DAYS` (default 14). Copy the dumps off-host. `scripts/restore_db.sh <dump>` restores a dump and
rebuilds the search index. The index is derived data and doesn't need backing up. Also give the app a least-privilege
database role (DML only), and run migrations with a separate owner role if your platform allows it.

**Elasticsearch:** enable security on the cluster (the `elastic` user and password). Across hosts, use TLS
(`ELASTICSEARCH_CA_CERTS`) or a managed cluster with an API key (`ELASTICSEARCH_API_KEY`), and set
`ELASTICSEARCH_REPLICAS ≥ 1` on multi-node clusters.

---

## Assumptions and decisions

- **Bearer JWT, not cookies.** The frontend is mostly server-rendered public pages with no auth yet, so tokens travel
  in the `Authorization` header. CSRF doesn't apply to these endpoints. If you later move to HttpOnly cookies, add a
  cookie-reading authentication class and enable CSRF on the auth endpoints.
- **Localized JSON fields** rather than per-language columns or translation tables: 4 fixed locales, read as whole
  objects, and the same shape as the frontend.
- **Approving a submission doesn't create a temple.** Submissions lack most catalogue fields (coordinates, schedule,
  era…), so a moderator creates the listing through `POST /temples/` after review.
- **The sample panchang** stays frontend-only. It's labelled sample data and there's no real source to serve yet.
- **Email bodies are English.** Localizing them by `preferred_language` is a natural next step.
