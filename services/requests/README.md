# Requests Service (`services/requests`)

Owner: **Ayoub (C)** — Phase 2 Requests microservice (`Case` and `CaseUpdate`).

## Responsibilities
- Standalone Django project and PostgreSQL database (`requests_db` / `requests_user`) registered in Consul as `requests` (`/requests`).
- Provides `Case` and `CaseUpdate` models and REST endpoints so a farmer can send a veterinary request and track its status and updates, and a veterinarian can respond and schedule visits.
- Enforces the shared token check (`token_auth.py`) so unauthenticated/suspended accounts are refused and a farmer can never read or modify another farmer's cases.

## Running Tests
```bash
cd services/requests
python manage.py test
```
