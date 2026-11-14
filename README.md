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

## 🏗️ 1. System Architecture & 4-Microservice Topology

Anicar follows a containerized microservices architecture where each backend service owns an isolated PostgreSQL database (`accounts_db`, `vet_db`, `reports_db`, `requests_db`), registers dynamically in **HashiCorp Consul** with active health checks, and is exposed through a single **Traefik API Gateway** entry point (`http://localhost:8000`).

```text
                                  ┌──────────────────────┐
                                  │     Web Browser      │
                                  └──────────┬───────────┘
                                             │ http://localhost:8000
                                             ▼
                             ┌───────────────────────────────┐
                             │  Traefik API Gateway (:8000)  │
                             │      Dashboard (:8081)        │
                             └───┬───────────┬───────────┬───┘
                                 │           │           │
         ┌───────────────────────┘           │           └───────────────────────┐
         │ /accounts/*          /vet/* & /   │   /reports/*         /requests/*  │
         ▼                                   ▼                   ▼               ▼
┌─────────────────┐               ┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐
│  Accounts Svc   │               │   Vet Service   │ │  Reports Svc    │ │  Requests Svc   │
│ (Auth & Roles)  │               │ (Registry, UI,  │ │ (WeasyPrint PDF │ │ (Cases & Status │
│                 │               │  Census, Stock) │ │  & Archives)    │ │  Tracking)      │
└────────┬────────┘               └────────┬────────┘ └────────┬────────┘ └────────┬────────┘
         │                                 │                   │                   │
         ▼                                 ▼                   ▼                   ▼
┌─────────────────┐               ┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐
│   accounts_db   │               │     vet_db      │ │   reports_db    │ │   requests_db   │
│ (PostgreSQL 16) │               │ (PostgreSQL 16) │ │ (PostgreSQL 16) │ │ (PostgreSQL 16) │
└─────────────────┘               └─────────────────┘ └─────────────────┘ └─────────────────┘
         ▲                                 ▲                   ▲                   ▲
         └─────────────────────────────────┴─────────┬─────────┴───────────────────┘
                                                     │ Service Registration & Discovery
                                          ┌──────────┴───────────┐
                                          │   Consul Registry    │
                                          │      UI (:8500)      │
                                          └──────────────────────┘
```

---

## 🖥️ 2. Workspaces & Key Features

### 🌐 Public Area & Role-Based Registration
- **Public Landing Page (`/`)**: Hero showcase, live platform metrics, role cards, and active campaign board.
- **Sign In (`/login/`)** & **Quick Demo Account Switcher** (*UC-AUTH-01*):
  - One-click demo credential autofill for **Farmer**, **Veterinarian**, and **Administrator**.
- **Animated 3-Card Role Registration (`/register/`)** (*UC-AUTH-02*):
  - Users first choose their role from **3 interactive side-by-side cards** (**Farmer / Breeder**, **Veterinary Clinic**, **Veterinarian**).
  - Clicking a card triggers a 3D transition and unfolds a role-specific registration form:
    - **Veterinarians & Clinics**: License/authorization number, clinic affiliation, specialty, and an **Interactive Certificate Scan Upload Box** (`+ Add File`, drag-and-drop, and live image preview).
    - **Farmers**: Farm address, main livestock species raised, approximate herd size, and preferred clinic.
- **Language Switcher (`EN | عربي`)**:
  - Instant switch between English (LTR) and Arabic (RTL) across all workspaces and PDF exports.

### 🛡️ Administrator Workspace (`/admin-portal/`)
- **Admin Dashboard (`/admin-portal/`)**: Platform-wide KPIs, **Global Search** across farmers/clinics/campaigns/users, **Export Summary CSV**, **1-Click Demo Data Sync**, Wilaya breakdown, and recent activity.
- **Validate Registrations & Certificate Scan Review (`/admin-portal/registrations/`)** (*UC-ADMIN-01*):
  - Inspect pending registration requests, click **View Certificate** to preview the veterinarian's scanned diploma/license in an inline modal, and **Approve** or **Reject** with audit timestamps.
- **Users & Account Status (`/admin-portal/users/`)** (*UC-ADMIN-02*): Inspect user roles, clinic affiliations, and suspend or reactivate accounts.
- **Veterinary Clinics Directory (`/admin-portal/clinics/`)**: View and register veterinary clinics across wilayas.
- **Platform Operational Status (`/admin-portal/status/`)** (*UC-ADMIN-03*): Live health checks for Consul, all 4 microservices (`vet`, `accounts`, `reports`, `requests`), isolated databases, archived PDF reports from `reports`, and active cases from `requests`.

### 🩺 Veterinarian Workspace (`/vet/`)
- **Appointments & Farmer Visit Requests (`/vet/appointments/`)**: Review, schedule, complete, or cancel farmer veterinary visit requests.
- **Farmers, Census & Batch Herd Vaccination (`/vet/farmers/`)** (*UC-VET-02, UC-VET-03*):
  - Clinic-scoped farmer directory with **CSV Export**.
  - Record official **Livestock Censuses (`Census` & `CensusLine`)** with target vs. presented headcount per species.
  - **Batch Herd Vaccination**: Select multiple animals with checkboxes and vaccinate them in one click.
  - **1-Click Farmer Invitation**: Invite farmers without an account via the `accounts` microservice (`POST /invite`).
- **Campaigns, Stock & Vial Reconciliation (`/vet/campaigns/`, `/vet/batches/`)** (*UC-VET-05, UC-VET-06, UC-VET-08*):
  - Manage `CampaignStock`, `VaccineBatch`, low-stock/30-day expiry warnings, vial returns (`VialReturn`), dose corrections (`VaccinationCorrection`), and **Official FP6 + Annex 1 PDF Reports**.
  - **PWA Offline Queue**: Field vaccinations queue locally in `localStorage` when offline and synchronize idempotently via `Idempotency-Key`.

### 🌾 Farmer Workspace (`/farmer/`)
- **Digital Vaccination Booklet (`/farmer/booklet/`)** (*UC-FARM-01*):
  - Herd vaccination coverage percentage, **30-day upcoming booster alerts**, official livestock census summary, and downloadable **Booklet PDF** (`?format=pdf`).
  - **Individual Animal Health Certificate PDF (`/farmer/animals/<id>/certificate/?format=pdf`)**: Printable A4 certificate for livestock market transport or sanitary inspection.
- **Request a Veterinarian (`/farmer/appointments/`)** & **My Herd (`/farmer/animals/`)**:
  - Add tagged animals and book vaccination, consultation, or emergency farm visits with local clinics.

---

## 🚀 3. Quick Start

### Option A: Run with Docker Compose (Full 4-Microservice Stack)

```bash
docker compose up --build -d
docker compose exec vet python manage.py seed_demo
```

| Service | URL | Description |
| :--- | :--- | :--- |
| **Main Web App (Gateway)** | [http://localhost:8000](http://localhost:8000) | Public Home, Auth, Farmer, Vet & Admin Workspaces |
| **Consul UI** | [http://localhost:8500](http://localhost:8500) | Service registry & health checks (`accounts`, `vet`, `reports`, `requests`) |
| **Traefik Dashboard** | [http://localhost:8081](http://localhost:8081) | API Gateway routers & middlewares |
| **Accounts Health** | [http://localhost:8000/accounts/health](http://localhost:8000/accounts/health) | `{"status": "ok", "service": "accounts"}` |
| **Vet Health** | [http://localhost:8000/vet/health](http://localhost:8000/vet/health) | `{"status": "ok", "service": "vet"}` |
| **Reports Health** | [http://localhost:8000/reports/health](http://localhost:8000/reports/health) | `{"status": "ok", "service": "reports"}` |
| **Requests Health** | [http://localhost:8000/requests/health](http://localhost:8000/requests/health) | `{"status": "ok", "service": "requests"}` |

### Option B: Run Locally (Python Virtual Environment)

```powershell
cd services/vet
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8088
```

---

## 🔑 4. Demo Credentials (from `seed_demo`)

| Role | Username | Password | Default Workspace |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin` | `admin12345` | `/admin-portal/` (Administrator Dashboard) |
| **Veterinarian** | `vet1` | `vet12345` | `/vet/farmers/` (Clinique Boumerdès) |
| **Farmer** | `farmer1` | `farmer12345` | `/farmer/booklet/` (Karim Haddad — Digital Vaccination Booklet) |

---

## 🧪 5. Running the Automated Test Suite across All 4 Microservices

```powershell
# 1. Vet service (52 tests)
cd services/vet && python manage.py test

# 2. Reports service (14 tests)
cd ../reports && python manage.py test

# 3. Accounts service (4 tests)
cd ../accounts && python manage.py test

# 4. Requests service (3 tests)
cd ../requests && python manage.py test
```
