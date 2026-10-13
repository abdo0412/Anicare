# Anicar

Livestock health tracking for veterinarians and farmers (Django 5.2, Python 3.12).

## Run it locally

```bash
git clone <repo-url> && cd anicar
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo       # creates vet_demo and farmer_demo (password: demo12345)
python manage.py createsuperuser # your own admin account
python manage.py runserver
```

Open http://127.0.0.1:8000/ and log in as `vet_demo` or `farmer_demo`.
Admin: http://127.0.0.1:8000/admin/

Run the tests before every pull request:

```bash
python manage.py test
```

## Project layout

| Path | What it is |
|---|---|
| `config/` | Django settings and root URLs |
| `accounts/` | Custom `User` with a `role` (vet or farmer), login, role-based dashboards, `RoleRequiredMixin` |
| `templates/` | Shared templates. `base.html` is the layout everyone extends |
| `locale/` | Translation files (French and Arabic) |

New features go in their own app (`python manage.py startapp farmers`), added to `INSTALLED_APPS`.

## Rules for everyone

1. Never push to `main`. Create a branch `feature/<short-name>` from `develop`.
2. Open a pull request into `develop`. At least one other person reviews it.
3. Run `python manage.py test` first. A pull request with failing tests is not merged.
4. Every view that shows data of a role uses `RoleRequiredMixin` (see `accounts/views.py`),
   and every query is filtered on the logged-in user. Add a test for it.
5. Never commit `.env`, `db.sqlite3` or passwords. Use environment variables (see `.env.example`).
6. You must be able to explain every line you submit, even if AI wrote it.

## Environment variables

See `.env.example`. Without `DB_NAME` the project uses SQLite; with it, PostgreSQL.
