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

Anicar follows a containerized microservices architecture where each backend service owns an isolated PostgreSQL database, registers dynamically in **HashiCorp Consul** with active health checks, publishes asynchronous domain events via **RabbitMQ** to an **Async Worker** microservice, and is exposed through a single **Traefik API Gateway** entry point.

```
                         ┌──────────────────────┐
                         │     Web Browser      │
                         └──────────┬───────────┘
                                    │ http://localhost:8000
                                    ▼
                    ┌───────────────────────────────┐
                    │  Traefik API Gateway (:8000)  │
                    │      Dashboard (:8081)        │
                    └───────┬──────────┬────────┬───┘
                            │          │        │
             /accounts/*    │  /vet/*  │        │ /worker/*
                            ▼          ▼        ▼
                 ┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐
                 │ Accounts Svc    │ │   Vet Service   │ │  Async Worker   │
                 │ (Auth & Roles)  │ │ (Registry, UI,  │ │ (Notifications  │
                 │                 │ │ Ledger, Report) │ │  & Audit Log)   │
                 └────┬───────┬────┘ └────┬───────┬────┘ └────────▲────────┘
                      │       │           │       │               │
                      ▼       │           ▼       │               │ consume
                 ┌──────────┐ │      ┌──────────┐ │               │
                 │db_account│ │      │  db_vet  │ │               │
                 │(PG 16)   │ │      │ (PG 16)  │ │               │
                 └──────────┘ │      └──────────┘ │               │
                              │   publish AMQP    │               │
                              └─────────┬─────────┘               │
                                        ▼                         │
                           ┌────────────────────────┐             │
                           │ RabbitMQ (:5672/:15672)├─────────────┘
                           │ Queue: anicare.events  │
                           └────────────────────────┘
                                        │ Service Registration & Discovery
                           ┌────────────┴───────────┐
                           │  Consul Registry       │
                           │  UI (:8500)            │
                           └────────────────────────┘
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

### 🌾 Farmer Workspace (`/farmer/`)
- **Digital Vaccination Booklet (`/farmer/booklet/`)** (*UC-FARM-01*):
  - View registered holding livestock census by species (`Bovin`, `Ovin`, `Caprin`, `Camelin`).
  - Inspect individual tagged animals, full vaccination history, batch numbers, and next booster due dates.
  - One-click **Print Booklet** (`window.print()`) for official field inspection.
- **Holding & Clinic Profile (`/farmer/profile/`)**:
  - View holding registration details and assigned veterinary clinic contact information.

### 🔑 Accounts & Identity Microservice (`services/accounts/`)
- **Role & Account Status Lifecycle** (*UML Section 4.1*):
  - Roles: `ADMIN`, `VET`, `FARMER`
  - Account statuses: `invited`, `pending`, `active`, `suspended`
- **Authentication & Verification Endpoints**:
  - `POST /register` — Submit registration (created in `pending` status)
  - `POST /login` — Authenticate active accounts and issue signed bearer token containing `user_id`, `role`, `status`, and `clinic_id`
  - `GET /verify` — Validate bearer token and return active identity claims
  - `POST /accounts/<user_id>/status` — Approve, suspend, or reactivate user accounts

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
| **Consul UI** | [http://localhost:8500](http://localhost:8500) | Service registry & health checks (`accounts`, `vet`, `worker`) |
| **Traefik Dashboard** | [http://localhost:8081](http://localhost:8081) | API Gateway routers & middlewares |
| **RabbitMQ UI** | [http://localhost:15672](http://localhost:15672) | AMQP Management UI (`anicare` / `anicare_mq`, queue `anicare.events`) |
| **Accounts Health** | [http://localhost:8000/accounts/health](http://localhost:8000/accounts/health) | `{"status": "ok", "service": "accounts"}` |
| **Vet Health** | [http://localhost:8000/vet/health](http://localhost:8000/vet/health) | `{"status": "ok", "service": "vet"}` |
| **Worker Health & Events** | [http://localhost:8000/worker/events](http://localhost:8000/worker/events) | Async worker processed RabbitMQ events log |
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
| **Farmer** | `farmer1` | `farmer12345` | `/farmer/booklet/` (Karim Haddad — Digital Vaccination Booklet) |

---

## 🧪 5. Running the Automated Test Suite

The platform includes **66 automated unit & integration tests** covering the Vaccination Ledger API, Two-Way Ledger Synchronization, Registry DRF API, Clinic Scoping, Idempotent Operations, English/Arabic Translations, Administrator Workflows, Farmer Digital Booklet, FP6 Report Calculations, Accounts Token Authentication, and Consul Service Discovery:

```powershell
# Vet service
cd services/vet
python manage.py test

# Accounts service
cd ../accounts
python manage.py test

# Async Worker service
cd ../worker
python -m unittest tests -v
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
