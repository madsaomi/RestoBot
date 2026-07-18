# RestoBot MVP

Telegram-bot template for restaurants/cafes. One codebase, per-client via `.env` + DB rows.

## Architecture

- **`core/`** — Django 5+ / DRF backend. Models, API, admin, permissions, Celery tasks. Shared across all clients.
- **`bot/`** — Aiogram 3 bot. Communicates with backend via HTTP (`api_client.py` using httpx). Completely decoupled from Django ORM. Supports ru/uz i18n based on `Restaurant.language`.
- **`config/`** — Django settings, root urls, Celery app.

Bot does NOT import Django. It calls `http://localhost:8000/api/...` defined in `API_BASE_URL` env var.

## Run locally

```bash
pip install -r requirements.txt
cp .env.example .env    # fill BOT_TOKEN, RESTAURANT_ID, API_TOKEN

python manage.py migrate
python manage.py createsuperuser

# Terminal 1: backend
python manage.py runserver

# Terminal 2: bot (must be run from project root, not bot/)
python bot/bot.py

# Terminal 3 (optional): Celery worker for async notifications
celery -A config worker -l info
```

Docker: `docker compose up -d` (runs web + bot + celery + PostgreSQL + Redis).

## Tests

```bash
python manage.py test core
```

14 tests covering menu, customers, orders, bookings, validation, status transitions, and Celery task dispatch.

## Adding a new client

No code changes. Only:
1. New `BOT_TOKEN` from @BotFather
2. Set `RESTAURANT_ID=1` in `.env` (each client gets its own DB, so always id=1)
3. Generate `API_TOKEN` (random string for API auth)
4. Create `Restaurant`, `Category`, `MenuItem` rows via `/admin/` (set `language` to `ru` or `uz`)

## Key gotchas

- **`bot/bot.py` must run from project root** (`python bot/bot.py`), not from inside `bot/`. It does `import api_client` which expects `bot/` on sys.path.
- **`RESTAURANT_ID` defaults to `1`** in `bot/api_client.py` via env var. The bot uses this for all API calls — it's hardcoded per deployment, not per-user.
- **API auth**: Set `API_TOKEN` in `.env` to enable Bearer token auth. Both the bot (`api_client.py`) and external callers must send `Authorization: Bearer <token>`. Leave empty for dev mode (no auth).
- **SQLite in dev, PostgreSQL in prod.** `DB_ENGINE` env var switches between them. Docker compose sets PostgreSQL automatically.
- **`DEFAULT_AUTO_FIELD`** is set to `BigAutoField` in settings.
- **Celery is optional.** Order/booking status notifications fire async via Redis. Without Redis, tasks fail silently (logs only). Set `CELERY_BROKER_URL` in `.env` to enable.
- **`api_client.py`** has timeout (10s) on all requests. Bot handlers have try/except — API errors show user-friendly messages instead of crashing.
- **`create_with_items`** wraps in `transaction.atomic()` + `bulk_create` — partial failures roll back cleanly.
- **Callback data delimiter** is `|` (not `:`) — avoids breaking on item names containing colons.
- **Duplicate order protection** — cart is cleared immediately before the API call in `finalize_order`, so double-taps don't create duplicate orders.
- **Bot i18n** — all user-facing strings in `bot.py` use `STRINGS[lang]` keyed on `Restaurant.language` (ru/uz). Adding a new language means adding a new key to the `STRINGS` dict.
- **DB indexes** — composite indexes on `(restaurant, status)`, `(restaurant, telegram_id)`, `(customer, -created_at)`, etc. See `core/migrations/0002_add_indexes.py`.
- **Whitenoise** serves static files in production. Run `collectstatic` before deploy.
- **Pagination** — DRF `PageNumberPagination` with `PAGE_SIZE=20` on all list endpoints.

## API endpoints (core/urls.py)

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/restaurants/{id}/` | Full menu tree (categories + items) |
| POST | `/api/customers/get_or_create/` | Get or create customer by telegram_id |
| GET | `/api/orders/` | List orders (paginated) |
| POST | `/api/orders/create_with_items/` | Create order with items in one call |
| GET | `/api/orders/{id}/` | Get order details |
| POST | `/api/orders/{id}/set_status/` | Change order status (validated, fires Celery task) |
| GET | `/api/bookings/` | List bookings (paginated) |
| POST | `/api/bookings/` | Create table booking |
| GET | `/api/bookings/{id}/` | Get booking details |
| POST | `/api/bookings/{id}/set_status/` | Change booking status (validated, fires Celery task) |

## Models (core/models.py)

`Restaurant` → `Category` → `MenuItem` (menu tree)
`Restaurant` → `Customer` → `Order` → `OrderItem` (orders, with price snapshot)
`Restaurant` → `Customer` → `Booking` (table reservations)

Order statuses: new → confirmed → cooking → delivering → done (or cancelled).
Booking statuses: pending → confirmed / cancelled.
