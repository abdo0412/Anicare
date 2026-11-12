# Anicar

Animal vaccination and registry platform built with Django microservices, Consul service discovery, Traefik gateway, and PostgreSQL.

## Services

- `services/accounts`: user registration, farmer invitations, login, and token verification (`accounts_db`).
- `services/vet`: clinic/farmer/animal registry, herd census (`Census` and `CensusLine`), vaccination & stock management, and web interface (`vet_db`).
- `services/reports`: campaign PDF report generator (Arabic RTL and English with Annex 1) using WeasyPrint, storing generated PDFs in `reports_db`.
- `services/requests`: farmer veterinary case requests (`Case` and `CaseUpdate`) in `requests_db`.
- `infra/`: PostgreSQL multi-database init script and multi-laptop compose file.

## Run with Docker

```bash
docker compose up --build
```

Main endpoints:
- Application UI: http://localhost:8000
- Consul UI: http://localhost:8500
- Traefik dashboard: http://localhost:8081
- Health checks:
  - http://localhost:8000/accounts/health
  - http://localhost:8000/vet/health
  - http://localhost:8000/reports/health
  - http://localhost:8000/requests/health

Demo accounts (created automatically by `seed_demo`):
- Admin: `admin` / `admin12345`
- Veterinarian: `vet1` / `vet12345`
- Farmer: `farmer1` / `farmer12345`

## Run tests locally

```bash
cd services/accounts && python manage.py test
cd ../vet && python manage.py test
cd ../reports && python manage.py test
cd ../requests && python manage.py test
```
