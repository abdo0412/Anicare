# Accounts Service (`services/accounts`)

Owner: **Shaima (E)** — Accounts service, administrator approval through the Django admin, and security tests.

## Responsibilities
- Manages user accounts with a **role** (`administrator`, `veterinarian`, `farmer`) and a **status** (`invited`, `pending`, `active`, `suspended`).
- Handles registration (`POST /register`), invited farmer creation (`POST /invite`), login & signed token issuing (`POST /login`), and token verification (`GET /verify`).
- Provides administrator approval and suspension actions directly in the **Django Admin** (`/accounts/admin/`), plus REST status management (`POST /accounts/<user_id>/status`).
- Issues tokens with the agreed shared payload (`user_id`, `role`, `clinic_id`, `status`).

## Database Settings
Configured via environment variables (`DATABASE_ENGINE=postgres`, `DATABASE_NAME=accounts_db`, `DATABASE_USER=accounts_user`, `DATABASE_PASSWORD`, `DATABASE_HOST`, `DATABASE_PORT`), with SQLite fallback for local unit tests.

## Running Tests
```bash
cd services/accounts
python manage.py test
```
