# AniCare — Registry service + veterinarian-side pages (Momen)

Django 5 + Django REST Framework, plain Django templates + HTMX + CSS, French/Arabic (RTL).
**Important:** this was built without access to the team's existing AniCare repository. It is a self-contained
project with the same responsibilities; see "Merging into the team repo" at the bottom.

## Run it
```bash
python -m venv .venv && .venv\Scripts\activate        # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo          # demo clinic, vet, farmers, campaigns + stand-in ledger batches
python manage.py runserver
python manage.py test               # 44 tests
python scripts/compile_messages.py  # only if you edit locale/ar/LC_MESSAGES/django.po (no gettext needed)
```
Log in at http://127.0.0.1:8000/login/ — vet: `vet1 / vet12345`, admin: `admin / admin12345` (demo data only).

## What is implemented
| Responsibility | Where |
|---|---|
| Registry API (farmers, animals, campaigns, clinics + service lookups) | `registry/` → `/api/registry/` |
| Farmers pages (list/search/filter/sort/paginate, detail, create/edit, add animal) | `/vet/farmers/` |
| Campaigns pages (list/filter, detail + progress, create/edit) | `/vet/campaigns/` |
| Vaccination form (farmer → animals via HTMX, campaign, batch, dates, doses; idempotent) | `/vet/vaccinations/new/` |
| Vaccine batches (balances read from the ledger API, alerts, vial returns, corrections) | `/vet/batches/` |
| Report download (filters, preview, CSV) | `/vet/reports/` |
| Vet API client (timeouts, GET retry once, POST never retried, idempotency keys) | `vetpages/vetapi.py` |
| Stand-in ledger for local dev/tests ONLY | `mock_vet_api/` (delete in production) |

## Registry API (session login; vets see only their clinic's farmers; admins see all)
`GET/POST /api/registry/farmers/` · `GET/PUT/PATCH /api/registry/farmers/{id}/` (`?q=&wilaya=&active=&ordering=`)
`GET/POST /api/registry/animals/` · `.../animals/{id}/` (`?farmer=&species=&q=`)
`GET/POST /api/registry/campaigns/` · `.../campaigns/{id}/` (`?status=&date_from=&date_to=&q=`)
`GET /api/registry/clinics/` (create/update: admin only)
`GET /api/registry/lookup/{farmers|animals|campaigns}/{id}/` — service token, minimal fields, no private data.
Lists are paginated (`count/next/previous/results`, 20 per page). There is no DELETE: farmers are deactivated, campaigns cancelled.
Errors: 400 validation · 403 not a vet/admin or CSRF · 404 unknown **or out-of-scope** id (does not reveal other clinics' records).

## Vet API / ledger integration
Contract + open questions for the teammate: `docs/VET_API_CONTRACT.md` (**proposed, not yet approved**).
The registry never stores or computes stock. `OperationLog` only records who sent which operation and how it ended
(audit + duplicate-submission guard). On timeout the form keeps the same idempotency key, so a manual re-send is safe
only if the real API honours `Idempotency-Key`.

## Configuration (environment variables)
`VET_API_MODE` (`mock` default | `http`), `VET_API_BASE_URL`, `VET_API_TOKEN`, `VET_API_TIMEOUT` (seconds, default 5),
`REGISTRY_SERVICE_TOKEN` (empty = lookups disabled), `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`.

## Rules I applied (please confirm with the team)
* A vet = user with a `VetProfile` (clinic). A vet sees farmers/animals of **their clinic**; admins (staff/superuser) see all.
* Campaigns are readable by all vets; editable by the owning clinic's vets or admins.
* Vaccination validation uses only project data: animal belongs to farmer, date not in the future, next date after the
  vaccination date, campaign active on that date, campaign target species matches the animal. No clinical/dose rules invented.
* `veterinarian_id` is taken from the session, never from the form.

## Not done / depends on others
* Real Vet API endpoints, field names and auth (contract above must be approved; then set `VET_API_MODE=http`).
* Mapping to the team's real models (this project defines its own Farmer/Animal/Campaign/Clinic tables).
* PDF reports (CSV only — the spec did not define a format). No file attachments on vaccinations.

## Merging into the team repo
Copy `registry/` and `vetpages/` (+ `templates/vetpages`, `static/css/vetpages.css`, locale strings), add them to
`INSTALLED_APPS`, include the two URLconfs, and replace the model definitions with the team's existing models
(only `registry/models.py`, `registry/scope.py` and the forms depend on them). Do not copy `mock_vet_api/`.
