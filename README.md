# 🐄 AniCare — Livestock Sanitary Registry & Microservices Pipeline

**AniCare** is an enterprise-grade, microservices-based livestock sanitary registry and vaccination campaign management platform designed for Algerian veterinary services, clinics, and livestock holders, built to fulfill the **WAMS 2026 ("Pipeline Microservices Complet")** university curriculum at **UMBB (Faculté des Sciences, Département d'Informatique, Ingéniorat 4ème Année GL, Semestre 7)** under the supervision of **Dr. YAHIATENE**.

| Field | Details |
| :--- | :--- |
| **Project Title** | AniCare — Microservices Pipeline for Livestock Health & Traceability |
| **Course** | Web Avancé et Microservices (WAMS) — Semestre 7 |
| **Institution** | Université M'Hamed Bougara de Boumerdès (UMBB) |
| **Supervisor / Tutor** | Dr. YAHIATENE |
| **Team Leader** | Bengriche Abdellah |
| **Team Members** | Bengriche Abdellah · Chablaoui Salim · Benterkia Ilyes · Zorgani Abdelmoumen · Osmani Chaima · Obahia Ayoub |
| **Supported Languages** | English (`EN` — LTR) & Arabic (`عربي` — RTL) |
| **Technical Report** | [`docs/RAPPORT_TECHNIQUE_WAMS.md`](docs/RAPPORT_TECHNIQUE_WAMS.md) |

---

## 🏗️ 1. System Architecture & 4-Microservice Topology

AniCare implements an observable, resilient microservices pipeline:
- **4 Autonomous REST Microservices** (`accounts`, `vet`, `reports`, `requests`), each with its own isolated PostgreSQL database schema.
- **Asynchronous Message Broker (RabbitMQ 3.13)** with topic exchange `anicar.events` for background PDF generation (WeasyPrint) and event-driven updates.
- **Service Registry & Discovery (HashiCorp Consul)** for dynamic registration (`/agent/service/register`) and periodic HTTP health probes (`/health/`).
- **Reverse Proxy & Load Balancer (Traefik v3)** for path-based routing, round-robin load distribution, and gateway termination.
- **Warm Botanical Sage & Meadow Emerald Design System**: Unified Bento card & floating pill UI (`Plus Jakarta Sans` + `Cairo` + `JetBrains Mono`), botanical sage canvas (`#F5F7F2`), deep forest ink (`#143325`), meadow emerald primary actions (`#15803D`), and 100% English (LTR) / Arabic (RTL) parity with zero French leaks.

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
│     (:8001)     │               │  Stock, Census) │ │  & Archives)    │ │  Tracking)      │
└────────┬────────┘               └────────┬────────┘ └────────┬────────┘ └────────┬────────┘
         │                                 │                   │                   │
         ▼                                 ▼                   ▼                   ▼
┌─────────────────┐               ┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐
│   accounts_db   │               │     vet_db      │ │   reports_db    │ │   requests_db   │
│ (PostgreSQL 16) │               │ (PostgreSQL 16) │ │ (PostgreSQL 16) │ │ (PostgreSQL 16) │
└─────────────────┘               └─────────────────┘ └─────────────────┘ └─────────────────┘
         ▲                                 ▲                   ▲                   ▲
         └─────────────────────────────────┴─────────┬─────────┴───────────────────┘
                                                     │ Service Registration & Health Probes
                                          ┌──────────┴───────────┐
                                          │   Consul Registry    │
                                          │      UI (:8500)      │
                                          └──────────────────────┘

                                      Asynchronous AMQP Event Bus
                                          ┌──────────────────────┐
                                          │ RabbitMQ Topic Exch. │
                                          │   (:5672 / :15672)   │
                                          └──────────┬───────────┘
                                                     │
                             ┌───────────────────────┴───────────────────────┐
                             ▼                                               ▼
                  ┌─────────────────────┐                         ┌─────────────────────┐
                  │   reports-worker    │                         │   requests-worker   │
                  │ (Consumes PDF Jobs) │                         │ (Consumes Events)   │
                  └─────────────────────┘                         └─────────────────────┘
```

---

## 🖥️ 2. Workspaces & Key Features

### 🌐 Public Landing & Interactive Registration
- **Unslopped Landing Page (`/`)**: National Livestock Sanitary Registry showcase, live metrics counter, three-workspace overview, microservices pipeline flow, and bilingual switcher.
- **Sign In (`/login/`)**: Quick demo account switcher with 1-click login for Administrator, Veterinarian, and Farmer.
- **Role Registration (`/register/`)**: Interactive 3-card role selector (`Farmer`, `Veterinarian`, `Clinic Administrator`) with certificate diploma scan upload and instant validation.
- **Full Arabic RTL Parity (`EN | عربي`)**: Instant language toggle with complete layout mirroring, font adaptation, and localized dates.

### 🛡️ Administrator Portal (`/admin-portal/`)
- **Dashboard (`/admin-portal/`)**: Platform-wide KPIs, global search, CSV exports, demo data seeding.
- **Platform Status & Interactive RabbitMQ Test Bench (`/admin-portal/status/`)**: Live Consul service discovery status, RabbitMQ queue depth indicators, real-time message publishing test bench, and worker health.
- **Registrations Review (`/admin-portal/registrations/`)**: Diploma scan review modal with approve/reject workflow.
- **Users Management (`/admin-portal/users/`)**: RBAC role assignment and account state management.
- **Clinics Directory (`/admin-portal/clinics/`)**: Accredited veterinary clinic directory.

### 🩺 Veterinarian Workspace (`/vet/`)
- **Farmer Directory & Batch Vaccination (`/vet/farmers/`)**: Search by wilaya, view holdings, batch vaccinate multiple animals in a single click, record official censuses.
- **Campaigns & Vial Balances (`/vet/campaigns/`, `/vet/batches/`)**: Track remaining doses, expiry alerts, dose corrections, official FP6 coverage reports, and Annex 1 summaries.
- **Appointments (`/vet/appointments/`)**: Schedule, confirm, and complete field visit requests.
- **Offline Mode**: IndexedDB local queue (`offline-queue.js`) with automatic idempotent sync once connectivity is restored.

### 🌾 Farmer Portal (`/farmer/`)
- **Digital Health Booklet (`/farmer/booklet/`)**: Herd vaccination coverage gauge, 30-day booster alerts, downloadable WeasyPrint PDF booklet.
- **Sanitary Animal Certificate (`/farmer/animals/<id>/certificate/?format=pdf`)**: Individual A4 travel/market certificate.
- **My Animals & Request a Visit (`/farmer/animals/`, `/farmer/appointments/`)**: Ear-tag animal registration and clinic appointment booking.

---

## 🚀 3. Quick Start (Single Machine)

```bash
# 1. Start full containerized stack (RabbitMQ, Consul, Traefik, 4 microservices + 2 workers)
docker compose up --build -d

# 2. Seed initial demonstration data
docker compose exec vet python manage.py seed_demo

# 3. Verify entire pipeline health
python infra/verify_pipeline.py
```

### Access URLs:
| Service | URL | Credentials |
| :--- | :--- | :--- |
| **AniCare Web Application (Traefik Gateway)** | [http://localhost:8000](http://localhost:8000) | `admin` / `admin12345` |
| **Traefik Dashboard** | [http://localhost:8081](http://localhost:8081) | Public |
| **Consul UI** | [http://localhost:8500](http://localhost:8500) | Public |
| **RabbitMQ Management Console** | [http://localhost:15672](http://localhost:15672) | `anicar` / `anicar_mq_2026` |

---

## 💻 4. Multi-Server / Multi-Laptop Deployment (WAMS Requirement 2.7)

Deploy AniCare either across **5 distinct servers** (`infra/multi-server/README.md`) or across **2 laptops / VMs** connected via LAN:

### Machine 1 (Laptop Principal - Core: 192.168.1.10):
```bash
export LAPTOP1_IP=192.168.1.10
docker compose -f infra/multi-laptop/docker-compose.laptop1.yml up --build -d
docker compose -f infra/multi-laptop/docker-compose.laptop1.yml exec vet python manage.py seed_demo
```
Hosts: `consul`, `rabbitmq`, `traefik` (`:8000` / `:8081`), `accounts`, `vet`, `postgres_laptop1`.

### Machine 2 (Laptop Satellite - Reports, Requests & Workers: 192.168.1.20):
```bash
export LAPTOP1_IP=192.168.1.10
export LAPTOP2_IP=192.168.1.20
docker compose -f infra/multi-laptop/docker-compose.laptop2.yml up --build -d
```
Hosts: `reports`, `requests`, `reports-worker`, `requests-worker`, and `postgres_laptop2`.

### Verification Script:
```bash
python infra/verify_pipeline.py --host 192.168.1.10
```

---

## 🔑 5. Demo Credentials (from `seed_demo`)

| Role | Username | Password | Default Workspace |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin` | `admin12345` | `/admin-portal/` (Admin Dashboard & Pipeline Status) |
| **Veterinarian** | `vet1` | `vet12345` | `/vet/home/` (Boumerdes Veterinary Clinic) |
| **Farmer** | `farmer1` | `farmer12345` | `/farmer/` (Karim Haddad — Digital Booklet) |

---

## 🧪 6. Automated Test Suite (92/92 Tests Passing)

```powershell
# 1. Accounts service (4 tests)
cd services/accounts && python manage.py test

# 2. Reports service (15 tests)
cd ../reports && python manage.py test

# 3. Requests service (3 tests)
cd ../requests && python manage.py test

# 4. Vet service (70 tests)
cd ../vet && python manage.py test
```
**Total: 92 tests passing (100% pass rate) with zero failures.**

---

## 📖 7. Documentation Index
- [WAMS 2026 Technical Report](docs/RAPPORT_TECHNIQUE_WAMS.md)
- [Live Demonstration Presentation Script](docs/LIVE_DEMO_SCRIPT.md)
- [Accounts Microservice API Contract](docs/ACCOUNTS_API_CONTRACT.md)
- [Vet Microservice API Contract](docs/VET_API_CONTRACT.md)
- [Reports Microservice API Contract](docs/REPORTS_API_CONTRACT.md)
- [Requests Microservice API Contract](docs/REQUESTS_API_CONTRACT.md)
