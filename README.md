# 🐄 Anicar — Livestock Health & Vaccination Tracking Platform

**Anicar** is a microservices-based livestock health and vaccination campaign management platform designed for Algerian veterinary services, clinics, and livestock holders.

| Field | Details |
| :--- | :--- |
| **Project Title** | Anicar — Livestock Health & Vaccination Tracking Platform |
| **Supervisor / Tutor** | Dr. YAHIATENE |
| **Team Leader** | Bengriche Abdellah |
| **Team Members** | Bengriche Abdellah · Chablaoui Salim · Benterkia Ilyes · Zorgani Abdelmoumen · Osmani Chaima · Obahia Ayoub |
| **Supported Languages** | English (`EN` — LTR) & Arabic (`عربي` — RTL) |

---

## 🏗️ 1. System Architecture & Microservices Topology

Anicar follows a containerized microservices architecture where each backend service owns an isolated PostgreSQL database, registers dynamically in **HashiCorp Consul** with active health checks, and is exposed through a single **Traefik API Gateway** entry point.

```
                         ┌──────────────────────┐
                         │     Web Browser      │
                         └──────────┬───────────┘
                                    │ http://localhost:8000
                                    ▼
                    ┌───────────────────────────────┐
                    │  Traefik API Gateway (:8000)  │
                    │      Dashboard (:8081)        │
                    └───────┬───────────────┬───────┘
                            │               │
             /accounts/*    │               │    /vet/*
                            ▼               ▼
                 ┌─────────────────┐ ┌─────────────────┐
                 │ Accounts Svc    │ │   Vet Service   │
                 │ (Auth & Roles)  │ │ (Registry, UI,  │
                 │                 │ │ Ledger, Report) │
                 └────────┬────────┘ └────────┬────────┘
                          │                   │
                          ▼                   ▼
                 ┌─────────────────┐ ┌─────────────────┐
                 │  db_accounts    │ │     db_vet      │
                 │ (PostgreSQL 16) │ │ (PostgreSQL 16) │
                 └─────────────────┘ └─────────────────┘
                          ▲                   ▲
                          └─────────┬─────────┘
                                    │ Service Registration & Discovery
                         ┌──────────┴───────────┐
                         │  Consul Registry     │
                         │  UI (:8500)          │
                         └──────────────────────┘
```

---

## 🖥️ 2. Workspaces & Key Features

### 🔐 Public Area
- **Sign In (`/login/`)** & **Registration Request (`/register/`)** (*UC-AUTH-01, UC-AUTH-02*):
  - Veterinarians, farmers, and clinics can submit registration requests.
  - New accounts remain in `pending` status until reviewed and approved by an Administrator.
- **Language Switcher (`EN | عربي`)**:
  - Instant switch between English (LTR) and Arabic (RTL) across all workspaces.

### 🛡️ Administrator Workspace (`/admin-portal/`)
- **Admin Dashboard (`/admin-portal/`)**: Platform-wide KPIs (pending registrations, clinics, active veterinarians, registered farmers, active campaigns, vaccine batches) and recent activity.
- **Validate Registrations (`/admin-portal/registrations/`)** (*UC-ADMIN-01*): Approve or reject pending veterinarian, farmer, and clinic registration requests with rejection reasons and audit timestamps.
- **Users & Account Status (`/admin-portal/users/`)** (*UC-ADMIN-02*): Inspect user roles (`Administrator`, `Veterinarian`, `Farmer`), clinic affiliations, and suspend or reactivate accounts.
- **Veterinary Clinics Directory (`/admin-portal/clinics/`)**: View and register veterinary clinics across wilayas.
- **Platform Operational Status (`/admin-portal/status/`)** (*UC-ADMIN-03*): Live health checks for Consul, microservices (`vet`, `accounts`), isolated databases (`db_vet`), and the idempotent operations log.

### 🩺 Veterinarian Workspace (`/vet/`)
- **Farmers & Livestock Directory (`/vet/farmers/`)** (*UC-VET-02, UC-VET-03*): Clinic-scoped farmer management and animal identification tagging (`Bovin`, `Ovin`, `Caprin`, `Camelin`).
- **Vaccination Campaigns (`/vet/campaigns/`)** (*UC-VET-04*): Create and track vaccination campaigns (`planned`, `active`, `completed`, `cancelled`).
- **Record a Vaccination (`/vet/vaccinations/new/`)** (*UC-VET-06*): Dynamic HTMX animal loading by farmer, double-submission prevention (`OperationLog`), and automatic batch dose deduction.
- **Vaccine Batches & Vial Returns (`/vet/batches/`)** (*UC-VET-05, UC-VET-07*): Real-time dose balances, low-stock and expiration alerts, vial returns, and stock corrections with reasons.
- **Reports & Official FP6 Campaign Report (`/vet/reports/`, `/vet/campaigns/<id>/fp6/`)** (*UC-VET-08*): Filterable vaccination reports with CSV export and printable A4 FP6 Campaign Report (species coverage %, dose balance, and vial reconciliation).

---

## 🚀 3. Quick Start

### Option A: Run with Docker Compose (Full Microservices Stack)

```bash
git clone https://github.com/abdo0412/Anicar.git
cd Anicar
docker compose up --build -d
docker compose exec vet python manage.py seed_demo
```

| Service | URL | Description |
| :--- | :--- | :--- |
| **Consul UI** | [http://localhost:8500](http://localhost:8500) | Service registry & health checks (`accounts`, `vet`) |
| **Traefik Dashboard** | [http://localhost:8081](http://localhost:8081) | API Gateway routers & middlewares |
| **Accounts Health** | [http://localhost:8000/accounts/health](http://localhost:8000/accounts/health) | `{"status": "ok", "service": "accounts"}` |
| **Vet Health** | [http://localhost:8000/vet/health](http://localhost:8000/vet/health) | `{"status": "ok", "service": "vet"}` |
| **Discovery Proof** | [http://localhost:8000/vet/call-accounts](http://localhost:8000/vet/call-accounts) | `vet` discovers `accounts` dynamically via Consul |

---

### Option B: Run Locally (Python Virtual Environment)

```powershell
cd services/vet
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8088
```

Then open **[http://127.0.0.1:8088/login/](http://127.0.0.1:8088/login/)** in your browser.

---

## 🔑 4. Demo Credentials (from `seed_demo`)

| Role | Username | Password | Default Workspace |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin` | `admin12345` | `/admin-portal/` (Administrator Dashboard) |
| **Veterinarian** | `vet1` | `vet12345` | `/vet/farmers/` (Clinique Boumerdès) |

---

## 🧪 5. Running the Automated Test Suite

The platform includes **61 automated unit & integration tests** covering the Vaccination Ledger API, Registry DRF API, Clinic Scoping, Idempotent Operations, English/Arabic Translations, Administrator Workflows, FP6 Report Calculations, and Consul Service Discovery:

```powershell
# Vet service (59 tests)
cd services/vet
python manage.py test

# Accounts service (2 tests)
cd ../accounts
python manage.py test
```

---

## 📁 6. Repository Structure

```text
Anicar/
├── docker-compose.yml              # Consul + Traefik Gateway + PostgreSQL DBs + Microservices
├── README.md                       # Project documentation
├── docs/
│   └── VET_API_CONTRACT.md         # REST contract between Web UI, Registry, and Vaccination Ledger
└── services/
    ├── accounts/                   # Accounts & Identity microservice
    │   ├── config/                 # Django settings & URL routing (/health, /whoami)
    │   ├── consul_client.py        # Consul registration & service discovery client
    │   ├── Dockerfile
    │   ├── entrypoint.sh
    │   └── tests.py
    └── vet/                        # Veterinary, Registry, Stock Ledger, Web UI & Reports service
        ├── config/                 # Settings (PostgreSQL/SQLite, EN/AR i18n) & root URLs
        ├── registry/               # Clinics, VetProfiles, Farmers, Animals, Campaigns, Registrations
        ├── vaccination/            # Immutable CampaignStock, VaccineBatch, Vaccination & VialReturn ledger
        ├── vetpages/               # Administrator Workspace (/admin-portal/*) & Vet UI (/vet/*)
        ├── mock_vet_api/           # In-process idempotent ledger adapter
        ├── reports/                # Official FP6 Campaign Report calculations & A4 template
        ├── templates/              # HTML5 + HTMX templates (Admin, Vet, Auth)
        ├── static/css/             # Responsive LTR/RTL stylesheet
        └── locale/                 # Compiled English (en) & Arabic (ar) translation catalogs
```
