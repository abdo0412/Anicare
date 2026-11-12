# 🤝 Contributing to Anicar

Welcome to the **Anicar** development guide for all team members (**Abdellah, Salim, Ilyes, Momen, Chaima, Ayoub**). Follow these rules so our branches merge cleanly without overwriting anyone's work.

---

## 1. Repository Layout (Keep Root Flat!)

All files live directly under the repository root — **never** create a nested `anicar-platform/` folder inside the repo:

- `services/vet/` — Veterinary Web UI (`vetpages`), Registry (`registry`), Vaccination Ledger (`vaccination`), In-process Ledger Bridge (`mock_vet_api`), and FP6 Reports (`reports`).
- `services/accounts/` — Accounts & Identity Microservice (`identity`).
- `docs/` — API contracts & live demo script.
- `.github/workflows/ci.yml` — Automated GitHub Actions test pipeline.

---

## 2. Branching & Pull Request Workflow

1. **Always pull the latest `develop` before starting work:**
   ```bash
   git checkout develop
   git pull origin develop
   ```
2. **Create a feature branch named after your feature:**
   ```bash
   git checkout -b feat/<your-name>-<short-description>
   ```
3. **Never commit:**
   - Virtual environments (`.venv/`, `venv/`)
   - Local SQLite databases (`db.sqlite3`)
   - `__pycache__/` or `.pyc` files

---

## 3. Running Checks Before Opening a Pull Request

GitHub Actions automatically runs these exact checks on every PR. Run them locally before pushing:

```powershell
# 1. Compile English & Arabic translations
cd services/vet
python scripts/build_translations.py

# 2. Verify no missing migrations
python manage.py makemigrations --check --dry-run

# 3. Run Vet Service test suite (63+ tests)
python manage.py test

# 4. Run Accounts Service test suite (5+ tests)
cd ../accounts
python manage.py makemigrations --check --dry-run
python manage.py test
```

---

## 4. Translation & Localization Rules (`EN` + `AR`)

- Only **English (`en`)** and **Arabic (`ar`)** are supported in the UI.
- In Arabic, always use **"دفعة لقاح / دفعات اللقاحات"** for vaccine batches (never use *"لوط / لوطات"*).
- When adding new `{% trans "..." %}` or `_("...")` strings, add their English and Arabic entries to `services/vet/scripts/build_translations.py` and run `python scripts/build_translations.py`.
