# 📘 Technical Report — Anicar: Complete Microservices Pipeline for Livestock Health & Vaccination Tracking

| Attribute | Details |
| :--- | :--- |
| **Institution** | Université M'Hamed Bougara de Boumerdès (UMBB) — Faculté des Sciences, Département d'Informatique |
| **Academic Level** | ING4 – Génie Logiciel (GL) — Semestre 7 |
| **Course / Module** | Web Applications & Microservices (**WAMS**) — *Projet : Pipeline Microservices Complet* |
| **Project Title** | **Anicar** — Livestock Health & Vaccination Campaign Management Platform |
| **Supervisor / Tutor** | **Dr. YAHIATENE** |
| **Team Leader** | **Bengriche Abdellah** |
| **Team Members** | Bengriche Abdellah · Chablaoui Salim · Benterkia Ilyes · Zorgani Abdelmoumen · Osmani Chaima · Obahia Ayoub |
| **Supported Languages** | English (`EN` — LTR) & Arabic (`عربي` — RTL) |
| **Repository Deliverables** | Source Code, Single-Host & Multi-Server Docker Compose Stacks, Automated Verifier, Technical Report (`MD` / `HTML` / `PDF`), Live Demo Script |

---

## Table of Contents

1. [Context, Problem Statement & Domain Justification](#1-context-problem-statement--domain-justification)
2. [Microservices Architecture & WAMS Compliance Matrix](#2-microservices-architecture--wams-compliance-matrix)
3. [Business REST APIs, Domain Model & Immutable Stock Ledger (`services/vet`)](#3-business-rest-apis-domain-model--immutable-stock-ledger-servicesvet)
4. [Authentication Microservice, Signed Tokens & RBAC Security (`services/accounts`)](#4-authentication-microservice-signed-tokens--rbac-security-servicesaccounts)
5. [Asynchronous Messaging Pipeline (`RabbitMQ` & `services/worker`)](#5-asynchronous-messaging-pipeline-rabbitmq--servicesworker)
6. [Service Discovery (`HashiCorp Consul`) & Reverse Proxy / Load Balancer (`Traefik v3`)](#6-service-discovery-hashicorp-consul--reverse-proxy--load-balancer-traefik-v3)
7. [Web UI/UX Workspaces, Bilingual Internationalization (`EN`/`AR`) & Offline Field Queue](#7-web-uiux-workspaces-bilingual-internationalization-enar--offline-field-queue)
8. [Multi-Server Deployment Guide & Automated Verification Proof (`infra/multi-server`)](#8-multi-server-deployment-guide--automated-verification-proof-inframulti-server)
9. [Automated Test Suite, Quality Assurance & Continuous Integration](#9-automated-test-suite-quality-assurance--continuous-integration)
10. [Evaluation Rubric Alignment, Team Contributions & Conclusion](#10-evaluation-rubric-alignment-team-contributions--conclusion)

---

## 1. Context, Problem Statement & Domain Justification

### 1.1 Background & Problem Statement

National livestock vaccination campaigns in Algeria (targeting Foot-and-Mouth Disease / *Fièvre Aphteuse*, Brucellosis / *Brucellose*, Sheep Pox / *Clavelée Ovine*, and *Peste des Petits Ruminants* across 58 wilayas) rely heavily on paper registers, manual vaccine vial handovers, and post-campaign spreadsheet aggregation. This legacy workflow leads to four critical operational pain points:

1. **Fragmented Livestock & Vaccination Records**: Farmers frequently lose paper vaccination cards (*carnets sanitaires*), preventing veterinary inspectors from verifying animal immunization status at livestock markets or during inter-wilaya movement.
2. **Opaque Vaccine Cold-Chain & Dose Accounting**: Multi-dose vaccine vials distributed to regional clinics suffer from untracked wastage, expired batch usage, and discrepancies between delivered vials, administered doses, and returned empty/unused/broken vials.
3. **Delayed Regulatory Reporting (Official FP6 Form)**: Compiling the official **FP6 Veterinary Vaccination Campaign Report** (*Bilan de Campagne de Vaccination*) by species coverage percentage and vial reconciliation takes weeks of manual calculation.
4. **Intermittent Rural Connectivity & Double-Submission Risks**: Veterinarians operating in rural holdings face unstable mobile networks, causing duplicate form submissions or lost vaccination entries.

### 1.2 Justification of the Application Domain for a Microservices Pipeline

The livestock health and vaccination domain is a natural fit for a **distributed microservices architecture**:

- **Strict Identity vs. Domain Separation**: Credential lifecycle management, registration approval (`pending` $\rightarrow$ `active` / `suspended`), and cryptographic token issuance belong to an isolated **Accounts & Identity Microservice** (`accounts`) with its own database (`db_accounts`), decoupled from veterinary clinical records.
- **High-Integrity Transactional Ledger & Clinic Multi-Tenancy**: Veterinary clinics, holdings, tagged animals, and the immutable vaccine stock ledger (`CampaignStock`, `VaccineBatch`, `Vaccination`, `VaccinationCorrection`, `VialReturn`) require strict relational integrity (`db_vet`) and clinic-scoped isolation.
- **Event-Driven Asynchronous Side Effects**: Booking veterinary visits, recording field vaccinations, low-stock threshold crossings, and account status changes trigger notifications and audit trails that must execute **asynchronously via RabbitMQ** (`worker`) without blocking HTTP response times.
- **Horizontal Scalability During National Campaigns**: Peak vaccination seasons place heavy read/write load on the Veterinary UI & REST API (`vet`), which can be horizontally scaled across multiple servers behind **Traefik** and **Consul** with automatic round-robin load balancing.

### 1.3 Target Users & Functional Actors

| Actor / Role | Code | Primary Responsibilities & Workspace |
| :--- | :--- | :--- |
| **Platform Administrator** | `ADMIN` | Reviews and approves/rejects registration requests (*UC-ADMIN-01*), manages user statuses (`active`/`suspended`, *UC-ADMIN-02*), manages the Veterinary Clinics directory across wilayas, and monitors live cluster health, Consul instances, and RabbitMQ streams (*UC-ADMIN-03* — `/admin-portal/`). |
| **Veterinarian** | `VET` | Manages clinic-scoped farmers and tagged animals (*UC-VET-02, UC-VET-03*), orchestrates vaccination campaigns (*UC-VET-04*), monitors vaccine batches & 30-day expiry warnings (*UC-VET-05*), records idempotent field vaccinations (*UC-VET-06*), logs vial returns/corrections (*UC-VET-07*), manages farmer appointment queues, and generates A4 PDF **FP6 Campaign Reports** (*UC-VET-08* — `/vet/`). |
| **Farmer / Livestock Holder** | `FARMER` | Consults and prints the bilingual **Digital Vaccination Booklet** (*Carnet de Vaccination Numérique* / دفتر التلقيح الخاص بي, *UC-FARM-01*), views holding census by species (`Bovin`, `Ovin`, `Caprin`, `Camelin`), registers herd animals, and requests veterinary visits or emergency consultations (`/farmer/`). |

---

## 2. Microservices Architecture & WAMS Compliance Matrix

### 2.1 WAMS Technical Requirements Traceability

The table below maps every mandatory technical requirement from the **WAMS Project Specification** (*Projet : Pipeline Microservices Complet*) to its concrete implementation in **Anicar**:

| WAMS Requirement | Specification Section | Anicar Implementation | Key Files & Endpoints |
| :--- | :--- | :--- | :--- |
| **Business REST Application** | **§2.1** Application REST métier | Django + DRF REST APIs exposing CRUD & domain endpoints for farmers, animals, campaigns, immutable stock ledger, and idempotent batch/vaccination operations. | `services/vet/registry/api.py`, `services/vet/vaccination/views.py`, `services/vet/mock_vet_api/views.py` (`/api/registry/*`, `/api/vet/*`, `/campaigns/*`) |
| **Authentication Service** | **§2.2** Service d'authentification | Dedicated `accounts` microservice managing roles (`ADMIN`, `VET`, `FARMER`), account lifecycle (`invited`, `pending`, `active`, `suspended`), and issuing HMAC-SHA256 signed bearer tokens. | `services/accounts/identity/` (`POST /register`, `POST /login`, `GET /verify`, `POST /accounts/<id>/status`) |
| **Web UI/UX Application** | **§2.3** Application UI/UX | Responsive HTML5 + HTMX + CSS3 web application with role-based workspaces (`Admin`, `Vet`, `Farmer`), bilingual `EN`/`AR` (LTR/RTL), and PWA offline field queue. | `services/vet/vetpages/`, `services/vet/templates/`, `services/vet/static/js/offline-queue.js` |
| **Asynchronous Communication** | **§2.4** Communication asynchrone | **RabbitMQ** (`rabbitmq:3-management-alpine`) durable queue `anicare.events` + dedicated **Async Worker** (`services/worker`) consuming domain events and generating notifications & stock alerts. | `services/vet/amqp_client.py`, `services/accounts/amqp_client.py`, `services/worker/worker_app.py` |
| **Service Registry / Discovery** | **§2.5** Service Registry/Discovery | **HashiCorp Consul 1.19** with automatic self-registration on startup, active 10s HTTP `/health` checks, `DeregisterCriticalServiceAfter: 1m`, and multi-instance discovery (`discover_all`). | `services/*/consul_client.py`, `GET /vet/call-accounts` |
| **Reverse Proxy / Load Balancer** | **§2.6** Reverse proxy / Load Balancer | **Traefik v3.1** watching Consul Catalog (`--providers.consulcatalog=true`), routing `/accounts/*`, `/vet/*`, `/worker/*` with prefix stripping and round-robin load balancing. | `docker-compose.yml`, `infra/multi-server/docker-compose.core.yml` |
| **Multi-Server Deployment** | **§2.7** Déploiement multi-serveurs | 4 modular Docker Compose stacks (`core`, `accounts`, `vet`, `worker`) running on distinct physical servers/VMs with LAN IP registration and automated verification (`verify_cluster.py`). | `infra/multi-server/*`, `docs/MULTI_SERVER_DEPLOYMENT.md` |

### 2.2 Global System Topology

```mermaid
flowchart TB
    Browser["Client Web Browser / Mobile PWA<br/>(EN LTR & AR RTL)"]

    subgraph CoreNode["Server 1 — Core Infrastructure Node (CORE_IP : 192.168.1.10)"]
        Traefik["Traefik v3.1 API Gateway & Load Balancer<br/>Public HTTP :8000 | Dashboard :8081"]
        Consul["HashiCorp Consul 1.19 Service Registry<br/>HTTP API & UI :8500 | Serf LAN :8301"]
        RabbitMQ["RabbitMQ 3 Message Broker<br/>AMQP :5672 | Management UI :15672<br/>Durable Queue: anicare.events"]
    end

    subgraph AccountsNode["Server 2 — Accounts Node (192.168.1.11)"]
        AccountsSvc["Accounts Microservice (:8001)<br/>Django + Gunicorn WSGI<br/>/register, /login, /verify, /health, /whoami"]
        DBAccounts[("db_accounts<br/>PostgreSQL 16<br/>(Isolated Private Network)")]
    end

    subgraph VetNode["Server 3 — Veterinary & UI Node (192.168.1.12)"]
        VetSvc["Vet Microservice (:8002)<br/>Registry DRF API + Vaccination Ledger +<br/>FP6 Reports + Admin/Vet/Farmer Web UI"]
        DBVet[("db_vet<br/>PostgreSQL 16<br/>(Isolated Private Network)")]
    end

    subgraph WorkerNode["Server 4 — Async Worker Node (192.168.1.13)"]
        WorkerSvc["Async Worker Microservice (:8003)<br/>AMQP Consumer Thread + HTTP Inspection API<br/>/health, /whoami, /events"]
    end

    Browser -->|"HTTP :8000"| Traefik
    Traefik -->|"/accounts/* (StripPrefix)"| AccountsSvc
    Traefik -->|"/vet/* (StripPrefix)"| VetSvc
    Traefik -->|"/worker/* (StripPrefix)"| WorkerSvc

    AccountsSvc -->|"SQL :5432"| DBAccounts
    VetSvc -->|"SQL :5432"| DBVet

    AccountsSvc -.->|"Register & /health (10s)"| Consul
    VetSvc -.->|"Register, /health & discover('accounts')"| Consul
    WorkerSvc -.->|"Register & /health (10s)"| Consul
    Traefik -.->|"Consul Catalog Provider (5s poll)"| Consul

    AccountsSvc ==>|"Publish AMQP Events"| RabbitMQ
    VetSvc ==>|"Publish AMQP Events"| RabbitMQ
    RabbitMQ ==>|"basic_consume (ack)"| WorkerSvc
```

---

## 3. Business REST APIs, Domain Model & Immutable Stock Ledger (`services/vet`)

### 3.1 Modular Architecture Inside `services/vet`

The Veterinary service (`services/vet`) is structured into five cohesive Django applications sharing the isolated `db_vet` PostgreSQL database:

1. **`registry`** — Core veterinary domain entities (`Clinic`, `VetProfile`, `Farmer`, `Animal`, `Campaign`, `RegistrationRequest`, `VetAppointment`), clinic-scoping queries (`registry/scope.py`),Accounts token authentication bridge (`registry/accounts_auth.py`), and Django REST Framework ViewSets (`/api/registry/*`).
2. **`vaccination`** — Immutable, constraint-enforced PostgreSQL vaccination stock ledger (`CampaignStock`, `VaccineBatch`, `Vaccination`, `VaccinationCorrection`, `VialReturn`) with atomic row-level locking (`select_for_update()`).
3. **`mock_vet_api`** — High-availability idempotent REST adapter (`/api/vet/*`) implementing the contract in `docs/VET_API_CONTRACT.md` and performing **two-way transactional synchronization** with the `vaccination` ledger.
4. **`reports`** — Official **FP6 Campaign Report** calculation engine (`reports/calculations.py`) and WeasyPrint/pure-Python A4 PDF generator (`reports/pdf.py`).
5. **`vetpages`** — Role-scoped Web UI controllers for the Public Landing Page, Administrator Portal (`/admin-portal/*`), Veterinarian Workspace (`/vet/*`), and Farmer Workspace (`/farmer/*`), backed by an idempotent `OperationLog` table.

### 3.2 Domain Entity-Relationship Diagram

```mermaid
erDiagram
    CLINIC ||--o{ VET_PROFILE : employs
    CLINIC ||--o{ FARMER : serves
    CLINIC ||--o{ CAMPAIGN : organizes
    CLINIC ||--o{ VET_APPOINTMENT : receives
    FARMER ||--o{ ANIMAL : owns
    FARMER ||--o{ VET_APPOINTMENT : books
    CAMPAIGN ||--o{ VET_APPOINTMENT : covers

    CAMPAIGN_STOCK ||--o{ VACCINE_BATCH : contains
    CAMPAIGN_STOCK ||--o{ VACCINATION : records
    VACCINE_BATCH ||--o{ VACCINATION : supplies
    VACCINE_BATCH ||--o| VIAL_RETURN : reconciles
    VACCINATION ||--o{ VACCINATION_CORRECTION : adjusts

    CLINIC {
        int id PK
        string name
        string wilaya
        string phone
    }
    FARMER {
        int id PK
        int clinic_id FK
        string full_name
        string phone
        string wilaya
        bool is_active
    }
    ANIMAL {
        int id PK
        int farmer_id FK
        string tag_number
        string species
        string breed
        date birth_date
    }
    CAMPAIGN_STOCK {
        int id PK
        bigint campaign_id UK
        string status "open | closed"
    }
    VACCINE_BATCH {
        int id PK
        int campaign_id FK
        string batch_number UK
        int vial_count
        int doses_per_vial
    }
    VACCINATION {
        int id PK
        int campaign_id FK
        int batch_id FK
        bigint farmer_id
        string animal_id
        datetime vaccinated_at
    }
    VACCINATION_CORRECTION {
        int id PK
        int vaccination_id FK
        smallint dose_delta "-1 | +1"
        string reason
    }
    VIAL_RETURN {
        int id PK
        int batch_id FK
        int empty_vials
        int unused_vials
        int broken_vials
        int lost_vials
    }
```

### 3.3 Immutable Vaccination Stock Ledger Invariants

A core requirement of veterinary campaign auditing is that **dose balances are never overwritten arbitrarily**; instead, they are derived from immutable ledger events protected by PostgreSQL constraints and `transaction.atomic()` + `select_for_update()`:

$$
\text{Doses Presented} = \text{Vial Count} \times \text{Doses per Vial}
$$

$$
\text{Doses Administered} = \left|\text{Vaccinations}\right| + \sum_{c \in \text{Corrections}} \Delta_{\text{dose}}(c) \quad \text{where } \Delta_{\text{dose}}(c) \in \{-1, +1\}
$$

$$
\text{Doses Remaining} = \text{Doses Presented} - \text{Doses Administered}
$$

- **Database-Level Integrity Constraints**:
  - `vaccine_batch_vial_count_positive`: $\text{vial\_count} > 0$
  - `vaccine_batch_doses_per_vial_positive`: $\text{doses\_per\_vial} > 0$
  - `one_vaccination_per_animal_per_campaign`: `UNIQUE(campaign, animal_id)` prevents vaccinating the same animal twice in the same campaign.
  - `vaccination_correction_is_one_dose`: `CHECK(dose_delta IN (-1, 1))` ensures every stock correction is an auditable $\pm 1$ dose adjustment with a mandatory reason.
- **Vial Reconciliation & Discrepancy Formula (Official FP6 Section C)**:
  When a batch is closed, the veterinarian records returned vials (`empty_vials`, `unused_vials`, `broken_vials`, `lost_vials`). The FP6 report engine automatically verifies whether $\text{Total Returned Vials} = \text{Delivered Vials}$ and flags any discrepancy.

### 3.4 Complete Business REST API Catalog

#### A. Registry REST API (`/api/registry/*` — DRF ViewSets & Service Lookups)

| Method & Endpoint | Auth / Scope | Description |
| :--- | :--- | :--- |
| `GET, POST /api/registry/clinics/` | Session / Bearer (`ADMIN` write) | List or create veterinary clinics across wilayas. |
| `GET, POST /api/registry/farmers/` | Clinic-scoped (`VET`, `ADMIN`) | List or register farmers assigned to the veterinarian's clinic (`?wilaya=&q=&is_active=`). |
| `GET, PATCH, DELETE /api/registry/farmers/<id>/` | Clinic-scoped (`VET`, `ADMIN`) | Retrieve, update, or deactivate a specific holding. |
| `GET, POST /api/registry/animals/` | Clinic-scoped (`VET`, `ADMIN`) | List or tag livestock (`Bovin`, `Ovin`, `Caprin`, `Camelin`) with per-farmer unique `tag_number`. |
| `GET, POST /api/registry/campaigns/` | Clinic-scoped (`VET`, `ADMIN`) | Create or filter vaccination campaigns (`planned`, `active`, `completed`, `cancelled`). |
| `GET /api/registry/lookup/farmers/<id>/` | `X-Service-Token` / Auth | Privacy-preserving inter-service lookup (`id`, `full_name`, `wilaya`, `clinic_id`, `is_active` — no PII). |
| `GET /api/registry/lookup/animals/<id>/` | `X-Service-Token` / Auth | Inter-service lookup returning `id`, `farmer_id`, `tag_number`, `species`. |
| `GET /api/registry/lookup/campaigns/<id>/` | `X-Service-Token` / Auth | Inter-service lookup returning campaign metadata and status. |

#### B. Vaccination Stock Ledger & Idempotent Vet API (`/api/vet/*` & `/campaigns/*`)

| Method & Endpoint | Headers | Request / Response Summary |
| :--- | :--- | :--- |
| `GET /api/vet/batches` | `Authorization: Bearer` | Filter batches by `?q=&status=(ok\|low\|expired)&campaign_id=`. Returns `balance_doses`, `doses_per_vial`, `status`. |
| `POST /api/vet/vaccinations` | `Idempotency-Key: <uuid>` | Records vaccination, deducts dose, syncs `vaccination` ledger. Returns `201 {id, batch_balance_after}` (`200` on replay). |
| `POST /api/vet/batches/<id>/returns` | `Idempotency-Key: <uuid>` | Logs returned vials (`vials`, `reason`) and updates batch balance. |
| `POST /api/vet/batches/<id>/corrections` | `Idempotency-Key: <uuid>` | Logs stock correction (`delta_doses`, `reason`) and syncs `VaccinationCorrection`. |
| `POST /campaigns/<id>/batches` | JSON API | Creates a `VaccineBatch` inside an open `CampaignStock`. |
| `POST /campaigns/<id>/vaccinations` | JSON API | Atomically locks batch row (`select_for_update()`), verifies `doses_remaining >= 1`, and records `Vaccination`. |
| `POST /campaigns/<id>/vial-returns` | JSON API | Records `VialReturn` (`empty`, `unused`, `broken`, `lost` vials) for a batch. |
| `POST /campaigns/<id>/close` | JSON API | Closes `CampaignStock` (`status="closed"`) and freezes further mutations. |
| `GET /campaigns/<id>/stock-summary` | JSON API | Complete stock ledger snapshot (`doses_presented`, `doses_administered`, `doses_remaining`, `vial_return`). |

---

## 4. Authentication Microservice, Signed Tokens & RBAC Security (`services/accounts`)

### 4.1 Dedicated Authentication & Identity Microservice (`services/accounts`)

Per **WAMS Section 2.2**, authentication and role management are handled by a dedicated microservice (`services/accounts`) owning its isolated PostgreSQL database (`db_accounts`).

- **Identity Model (`AccountProfile`)**:
  - **Roles**: `ADMIN` (Administrator), `VET` (Veterinarian), `FARMER` (Farmer).
  - **Account Lifecycle Statuses**: `invited` $\rightarrow$ `pending` $\rightarrow$ `active` $\leftrightarrow$ `suspended`.
  - **Security Rule**: Newly registered accounts start in `pending` status. Any attempt to call `POST /login` while `status != "active"` returns `403 Forbidden` with a clear status message until an Administrator approves the account.

### 4.2 Cryptographic Signed Bearer Tokens & Verification Flow

When an active user authenticates via `POST /login`, `accounts` generates a tamper-proof, timestamped HMAC-SHA256 token using `django.core.signing.dumps(claims, salt="anicar.accounts.token")`:

```json
{
  "user_id": 4,
  "username": "vet1",
  "role": "VET",
  "status": "active",
  "full_name": "Dr. Amine Benali",
  "wilaya": "Boumerdès",
  "clinic_id": 1
}
```

The `vet` service validates tokens and credentials through a **resilient two-tier verification bridge** (`services/vet/registry/accounts_auth.py`):
1. **Remote Microservice Discovery & Verification**: `vet` queries Consul (`consul_client.discover("accounts")`) to locate a healthy `accounts` instance and calls `POST /login` or `GET /verify` with `Authorization: Bearer <token>`.
2. **Cryptographic Shared-Secret Verification**: Using the shared `SECRET_KEY` and `TOKEN_MAX_AGE_SECONDS` (7 days default), `vet` can also verify the HMAC-SHA256 signature locally and automatically provision/synchronize the local `User`, `VetProfile`, or `Farmer` record.

```mermaid
sequenceDiagram
    autonumber
    actor User as Veterinarian / Farmer
    participant GW as Traefik Gateway (:8000)
    participant Vet as Vet Service (:8002)
    participant Consul as Consul Registry (:8500)
    participant Acc as Accounts Service (:8001)
    participant RMQ as RabbitMQ (:5672)

    User->>GW: POST /accounts/register (username, role, wilaya, license)
    GW->>Acc: Forward POST /register
    Acc->>Acc: Create User + AccountProfile (status="pending")
    Acc--)RMQ: Publish "account.registered" event
    Acc-->>User: 201 Created (status="pending")

    Note over Vet,Acc: Administrator approves registration in /admin-portal/registrations/
    Vet->>Consul: discover("accounts")
    Consul-->>Vet: ("192.168.1.11", 8001)
    Vet->>Acc: POST /accounts/<id>/status {"status": "active"}
    Acc--)RMQ: Publish "account.status_changed" event
    Acc-->>Vet: 200 OK (status="active")

    User->>GW: Login with username + password
    GW->>Vet: POST /vet/login/
    Vet->>Consul: discover("accounts")
    Vet->>Acc: POST /login {username, password}
    Acc-->>Vet: 200 OK {token: "<HMAC-SHA256 signed token>", account: {role: "VET", clinic_id: 1}}
    Vet->>Vet: Sync local VetProfile & establish session
    Vet-->>User: 302 Redirect -> /vet/farmers/ (Role-aware workspace redirect)
```

### 4.3 Defense-in-Depth Security Controls

- **Multi-Tenant Clinic Scoping (`registry/scope.py`)**: Every queryset in the Veterinarian Workspace (`scope_farmers`, `scope_animals`, `scope_campaigns`) filters data by `request.user.vet_profile.clinic_id`. A veterinarian at *Clinique Boumerdès* cannot view or modify holdings at *Clinique Blida Centre*.
- **Role-Aware Login Redirects & Guards**: `RoleAwareLoginView` ensures a stale `?next=/vet/...` query parameter never traps a newly logged-in Farmer on a `403` page, routing each actor directly to `/admin-portal/`, `/vet/farmers/`, or `/farmer/booklet/`.
- **Idempotency Keys (`Idempotency-Key` & `OperationLog`)**: All state-mutating operations record a SHA-256 payload hash against a client-generated UUID (`submission_id`). Retrying the same key returns the cached response without double-deducting vaccine doses.
- **Cross-Origin CSRF Protection for Multi-Server Gateways**: `CSRF_TRUSTED_ORIGINS` is dynamically configurable via environment variables so form submissions through the Traefik Gateway IP (`http://192.168.1.10:8000`) pass strict CSRF validation.

---

## 5. Asynchronous Messaging Pipeline (`RabbitMQ` & `services/worker`)

### 5.1 Event-Driven Architecture (WAMS Section 2.4)

To decouple user-facing HTTP requests from background processing (clinic/farmer notifications, low-stock alerts, and security audit logging), Anicar uses **RabbitMQ 3** (`rabbitmq:3-management-alpine`) with a durable queue named `anicare.events`.

```mermaid
sequenceDiagram
    autonumber
    actor Vet as Veterinarian (Dr. Amine)
    participant VetSvc as Vet Service (amqp_client.py)
    participant RMQ as RabbitMQ Broker (:5672)<br/>Queue: anicare.events
    participant Worker as Async Worker (:8003)<br/>(worker_app.py)
    actor Admin as Admin Status Dashboard<br/>(/admin-portal/status/)

    Vet->>VetSvc: POST /vet/vaccinations/new/ (Animal #0142, Batch LOT-A1)
    VetSvc->>VetSvc: Atomic dose deduction (balance_after = 8 doses)
    VetSvc->>RMQ: AMQP basic_publish(queue="anicare.events", delivery_mode=2)<br/>event_type="vaccination.recorded"
    VetSvc-->>Vet: 302 Redirect + Flash "Vaccination recorded (Balance: 8 doses)"

    RMQ->>Worker: Deliver persistent JSON message
    Worker->>Worker: process_domain_event()<br/>Detect balance_after <= 10 -> Trigger [ALERTE STOCK FAIBLE]
    Worker->>Worker: Append to PROCESSED_EVENTS ring buffer & basic_ack()

    Admin->>VetSvc: GET /admin-portal/status/
    VetSvc->>Worker: GET http://<worker_ip>:8003/events (via Consul discovery)
    Worker-->>VetSvc: Return processed events + broker metrics
    VetSvc-->>Admin: Render live RabbitMQ queue metrics & processed event stream
```

### 5.2 Domain Events Catalog

Both `services/accounts/amqp_client.py` and `services/vet/amqp_client.py` publish standardized JSON event envelopes containing `event_id` (UUIDv4), `event_type`, `source`, `queue` (`anicare.events`), `timestamp` (ISO-8601 UTC), and `payload`:

| Event Type | Publisher Service | Trigger Action | Async Worker (`services/worker`) Action |
| :--- | :--- | :--- | :--- |
| `appointment.requested` | `vet` | Farmer submits a visit or emergency request (`/farmer/appointments/`). | Dispatches clinic notification to the assigned veterinary clinic with farmer name, request type, and preferred date. |
| `appointment.scheduled` | `vet` | Veterinarian confirms a visit date (`/vet/appointments/`). | Dispatches confirmation notification to the farmer with the confirmed appointment date. |
| `appointment.completed` | `vet` | Veterinarian completes an appointment or records its vaccination. | Logs visit completion and notifies the farmer that their digital booklet is updated. |
| `appointment.cancelled` | `vet` | Veterinarian or farmer cancels a pending visit. | Dispatches cancellation notice to the farmer/clinic. |
| `vaccination.recorded` | `vet` | Veterinarian records a vaccination (`/vet/vaccinations/new/`). | Updates sanitary audit stream and checks `balance_after <= 10` to trigger an automatic **`[ALERTE STOCK FAIBLE]`** warning. |
| `account.registered` | `accounts` | New user registers via `POST /register`. | Appends security audit entry for pending registration review. |
| `account.status_changed` | `accounts` | Account status changes (`active` / `suspended`). | Logs security status transition in the asynchronous audit trail. |
| `registration.reviewed` | `vet` | Administrator approves or rejects a registration (`/admin-portal/registrations/`). | Dispatches onboarding/rejection notification and records reviewer audit log. |
| `pipeline.async_test` | `vet` | Administrator clicks **"Test Async Pipeline (RabbitMQ)"** on `/admin-portal/status/`. | End-to-end live verification probe from Web UI $\rightarrow$ RabbitMQ $\rightarrow$ Worker $\rightarrow$ Status Dashboard. |

### 5.3 Multi-Transport Resilience (`pika` $\rightarrow$ RabbitMQ HTTP API $\rightarrow$ Local Ring Buffer)

To guarantee zero downtime across full Docker clusters, multi-server LAN deployments, and standalone developer laptops:
1. **Primary Transport**: Native AMQP 0-9-1 persistent message publishing (`delivery_mode=2`) over TCP port `5672` using `pika`.
2. **Secondary Transport**: Standard-library HTTP basic-auth fallback against the RabbitMQ Management API (`POST /api/exchanges/%2F/amq.default/publish` on port `15672`).
3. **Standalone Dev Fallback**: Non-blocking in-memory deque (`RECENT_EVENTS`) so unit tests and offline demos never hang if RabbitMQ is not running locally.

---

## 6. Service Discovery (`HashiCorp Consul`) & Reverse Proxy / Load Balancer (`Traefik v3`)

### 6.1 Dynamic Self-Registration & Health Checks (`consul_client.py`)

Each microservice (`accounts`, `vet`, `worker`) includes a zero-dependency standard-library `consul_client.py` module executed during container startup (`entrypoint.sh`):

- **Unique Instance Identity**: `ID = "{name}-{address}-{port}"` (e.g., `vet-192.168.1.12-8002`), allowing multiple replicas of the same service across different physical servers to coexist in Consul without ID collisions.
- **Active Health Checks**: Consul polls `http://<SERVICE_ADDRESS>:<SERVICE_PORT>/health` every **10 seconds** (3-second timeout) and automatically deregisters dead instances after **1 minute** (`DeregisterCriticalServiceAfter: 1m`).
- **Multi-Instance Client-Side Load Balancing**:
  - `discover_all(name)` queries `GET /v1/health/service/<name>?passing=true` and returns all healthy `(address, port, meta)` tuples across the cluster.
  - `discover(name)` randomly selects a healthy instance (`random.choice`), distributing inter-service calls (such as `vet` calling `accounts`) across replicas.

### 6.2 Traefik v3 Consul Catalog Routing & Load Balancing

Traefik v3 (`traefik:v3.1`) is configured as the frontal reverse proxy and load balancer (`:8000` public entrypoint, `:8081` dashboard) with `--providers.consulcatalog=true` and `--providers.consulcatalog.refreshinterval=5s`. Services declare their own routing rules via Consul tags at registration time:

```python
"Tags": [
    "traefik.enable=true",
    f"traefik.http.routers.{name}.rule=PathPrefix(`/{name}`)",
    f"traefik.http.middlewares.{name}-strip.stripprefix.prefixes=/{name}",
    f"traefik.http.routers.{name}.middlewares={name}-strip",
]
```

When two or more `vet` or `accounts` nodes register in Consul (e.g., `192.168.1.12:8002` and `192.168.1.14:8002`), Traefik automatically constructs a round-robin load-balanced backend pool. Hitting `GET http://<CORE_IP>:8000/vet/whoami` alternates cleanly between `server-vet-1@192.168.1.12` and `server-vet-2@192.168.1.14`.

---

## 7. Web UI/UX Workspaces, Bilingual Internationalization (`EN`/`AR`) & Offline Field Queue

### 7.1 Role-Tailored Workspaces (WAMS Section 2.3)

1. **Public Landing Page (`/`) & 3-Card Role Registration (`/register/`)**:
   - Features a modern hero interface, live platform statistics, role cards (`Veterinarian`, `Farmer`, `Clinic`), dynamic role-specific fields (e.g., veterinary license number and certificate upload for vets), and instant `EN` / `عربي` switching.
2. **Administrator Portal (`/admin-portal/`)**:
   - **Dashboard**: Platform-wide KPIs, Wilaya-level distribution breakdown, and recent activity.
   - **Pending Registrations**: One-click **Approve** (automatically creating `User`, `VetProfile`/`Farmer`, and `Clinic` links) or **Reject** with a mandatory reason.
   - **Platform Status (`/admin-portal/status/`)**: Displays live Consul connectivity, all healthy cluster nodes with replica count badges (`×2`), database health, RabbitMQ queue metrics, a **"Test Async Pipeline (RabbitMQ)"** button, and the idempotent `OperationLog` table.
3. **Veterinarian Workspace (`/vet/`)**:
   - **Farmers & Holdings (`/vet/farmers/`)**: Searchable directory, holding detail pages, and animal tagging.
   - **Appointment Queue (`/vet/appointments/`)**: Filterable queue (`pending`, `scheduled`, `completed`, `cancelled`) where vets confirm visit dates or launch direct vaccination recording.
   - **Vaccine Batches (`/vet/batches/`)**: Color-coded operational banners for **Low Stock**, **Expiring Within 30 Days**, and **Expired Batches** (automatically blocked from selection in vaccination forms), plus vial return & stock correction forms.
   - **Record Vaccination (`/vet/vaccinations/new/`)**: Uses **HTMX** (`hx-get="/vet/vaccinations/animals/"`) to dynamically load the selected farmer's animals without page reload, paired with a hidden UUID `submission_id` (`Idempotency-Key`).
   - **Official FP6 Campaign Report (`/vet/campaigns/<id>/fp6/`)**: Printable A4 report and downloadable PDF (`?format=pdf`) computing quantitative coverage % by species and vial reconciliation.
4. **Farmer Workspace (`/farmer/`)**:
   - **Digital Vaccination Booklet (`/farmer/booklet/`)**: Displays holding census by species, individual animal vaccination status, batch lot numbers, next booster due dates, and A4 PDF export (`?format=pdf`).
   - **My Herd (`/farmer/animals/`) & Vet Visit Booking (`/farmer/appointments/`)**: Allows farmers to register new animals in their holding and request vaccination visits, health checkups, or emergency consultations.

### 7.2 Bilingual English (LTR) & Arabic (RTL) Architecture

- **Compiled Translation Catalogs**: `services/vet/scripts/build_translations.py` compiles 250+ domain strings into binary GNU gettext catalogs (`locale/en/LC_MESSAGES/django.mo` and `locale/ar/LC_MESSAGES/django.mo`).
- **Terminology Precision**: Arabic veterinary terminology uses official terminology such as **"دفعة لقاح / دفعات اللقاحات"** for vaccine batches and **"دفتر التلقيح الخاص بي"** for the Farmer Digital Vaccination Booklet.
- **Automatic Layout Mirroring**: Switching to `ar` sets `<html lang="ar" dir="rtl">`, flipping sidebar navigation, table alignment, form controls, and print layouts seamlessly.

### 7.3 Progressive Web App (PWA) Offline Field Queue (`static/js/offline-queue.js`)

When a veterinarian records vaccinations in a rural area without internet coverage:
1. The browser detects `navigator.onLine === false` (or a network timeout) and switches the top connectivity badge to **Offline (Local Queue)**.
2. Vaccination form submissions are serialized into `localStorage` (`anicar_offline_vaccinations_v1`) along with their unique `submission_id` (`Idempotency-Key`).
3. As soon as connectivity is restored (`window.addEventListener("online")` or clicking **Sync Now**), queued vaccinations are replayed sequentially to `/vet/vaccinations/new/` with their original `submission_id`, guaranteeing exactly-once dose deduction.

---

## 8. Multi-Server Deployment Guide & Automated Verification Proof (`infra/multi-server`)

### 8.1 4-Server Physical / VM Deployment Architecture (WAMS Sections 2.7 & 5)

To satisfy **Section 2.7 (*Chaque microservice doit être démarré sur un serveur distinct*)** and **Section 5 (*Guide de déploiement*)**, Anicar provides a complete turn-key **Multi-Server Deployment Kit** in `infra/multi-server/`:

| Server Node | Compose File | Services Hosted | Exposed LAN Ports | Internal Private Services |
| :--- | :--- | :--- | :--- | :--- |
| **Server 1 (`core`)** | `docker-compose.core.yml` | **Consul 1.19**, **Traefik v3.1**, **RabbitMQ 3** | `:8000` (Gateway), `:8081` (Traefik UI), `:8500` (Consul), `:5672` & `:15672` (RabbitMQ) | — |
| **Server 2 (`accounts`)** | `docker-compose.accounts.yml` | **`accounts`** (Gunicorn WSGI) | `:8001` (`ACCOUNTS_PORT`) | `db_accounts` (PostgreSQL 16 — port `5432` never exposed on LAN) |
| **Server 3 (`vet`)** | `docker-compose.vet.yml` | **`vet`** (Django UI, DRF API, Ledger, Reports) | `:8002` (`VET_PORT`) | `db_vet` (PostgreSQL 16 — port `5432` never exposed on LAN) |
| **Server 4 (`worker`)** | `docker-compose.worker.yml` | **`worker`** (AMQP consumer + HTTP inspection API) | `:8003` (`WORKER_PORT`) | — |

### 8.2 Step-by-Step Multi-Server Deployment Procedure

1. **Step 1 — Server Preparation & Firewall Configuration**:
   - Connect all servers to the same LAN / Wi-Fi network or cloud VPC (e.g., `192.168.1.10` to `192.168.1.13`).
   - Copy `infra/multi-server/.env.example` to `infra/multi-server/.env` on each machine and set `CORE_IP=192.168.1.10` and `NODE_IP=<this_server_lan_ip>`.
2. **Step 2 — Start Broker, Service Registry & Reverse Proxy on Server 1 (`192.168.1.10`)**:
   ```bash
   cd infra/multi-server
   ./start-node.sh core
   ```
3. **Step 3 — Deploy Microservices on Servers 2, 3 & 4**:
   ```bash
   # On Server 2 (192.168.1.11):
   ./start-node.sh accounts

   # On Server 3 (192.168.1.12):
   ./start-node.sh vet
   ./start-node.sh vet --seed

   # On Server 4 (192.168.1.13):
   ./start-node.sh worker
   ```
4. **Step 4 — Dynamic Reverse Proxy Routing**:
   - Each service registers `<NODE_IP>:<PORT>` in Server 1's Consul registry.
   - Traefik on Server 1 polls Consul Catalog every 5 seconds and automatically routes `http://192.168.1.10:8000/accounts/*`, `/vet/*`, and `/worker/*` to their respective physical servers.
5. **Step 5 — End-to-End Verification & Asynchronous Communication Test**:
   Run the zero-dependency cluster verifier from any machine on the network:
   ```bash
   python infra/multi-server/verify_cluster.py --core-ip 192.168.1.10 --lb-probes 6
   ```

### 8.3 Multi-Server Verification Output Proof (`verify_cluster.py`)

```text
Anicar Multi-Server Cluster Verification (CORE_IP=192.168.1.10)
==========================================================================
[PASS] Consul Leader                        leader="192.168.1.10:8300"
[PASS] Consul Service: accounts             1 healthy instance(s): 192.168.1.11:8001
[PASS] Consul Service: vet                  2 healthy instance(s): 192.168.1.12:8002, 192.168.1.14:8002
[PASS] Consul Service: worker               1 healthy instance(s): 192.168.1.13:8003
[PASS] Gateway -> /accounts/health          {"status": "ok", "service": "accounts"}
[PASS] Gateway -> /vet/health               {"status": "ok", "service": "vet"}
[PASS] Gateway -> /worker/health            {"status": "ok", "service": "worker", "broker_connected": true}
[PASS] Service Discovery (vet -> accounts)  vet discovered accounts at 192.168.1.11:8001 (container=accounts-node)
[PASS] Gateway WhoAmI (vet, 6x)             responded nodes=['server-vet-1@192.168.1.12', 'server-vet-2@192.168.1.14']
[PASS] Gateway WhoAmI (accounts, 6x)        responded nodes=['server-accounts@192.168.1.11']
[PASS] RabbitMQ Broker                      RabbitMQ 3.13.7 (node=rabbit@server-core)
[PASS] Worker Async Event Probe             processed by worker_node=server-worker
==========================================================================
Summary: 12/12 checks passed.
```

---

## 9. Automated Test Suite, Quality Assurance & Continuous Integration

### 9.1 Test Coverage Breakdown (80+ Automated Tests)

Anicar enforces strict regression testing across all microservices and infrastructure kits via GitHub Actions (`.github/workflows/ci.yml`):

| Test Suite | Location | Tests | Key Scenarios Verified |
| :--- | :--- | :---: | :--- |
| **Vaccination Stock Ledger Tests** | `services/vet/vaccination/tests.py` | **24** | CampaignStock creation/closing, VaccineBatch dose arithmetic, duplicate animal-per-campaign prevention, $\pm 1$ dose corrections, vial return reconciliation, negative balance protection. |
| **Registry DRF & Auth Bridge Tests** | `services/vet/registry/tests.py` | **16** | Multi-tenant clinic scoping, Farmer/Animal/Campaign CRUD APIs, privacy-preserving service lookups (`X-Service-Token`), Accounts signed token verification & auto-provisioning. |
| **Web UI, RBAC & Sync Tests** | `services/vet/vetpages/tests.py` | **14** | Public landing page, 3-card registration, Admin approval workflow, role-aware redirects, HTMX animal loading, idempotent vaccination & two-way ledger sync, batch expiry alerts, EN/AR i18n, Farmer booklet & appointments. |
| **Official FP6 Report & PDF Tests** | `services/vet/reports/tests.py` | **7** | Species coverage % math, dose discrepancy flags, live campaign FP6 view, and A4 PDF binary header (`%PDF-1.4`) generation. |
| **Vet Consul & AMQP Tests** | `services/vet/tests.py` | **6** | `/health`, `/whoami` node metadata, Consul registration tags, `/call-accounts` discovery, multi-instance `discover_all`, RabbitMQ fallback & worker event merging. |
| **Accounts Identity & AMQP Tests** | `services/accounts/identity/tests.py` & `tests.py` | **8** | `pending` registration blocking login until approved, signed token issuance & `/verify`, status transitions, Consul registration & `discover_all`, AMQP event publishing. |
| **Async Worker Microservice Tests** | `services/worker/tests.py` | **3** | Consul registration payload, domain event processing (`appointment.*`, `vaccination.recorded` low-stock alert, `account.registered`), HTTP `/health`, `/whoami`, and `GET/POST /events`. |
| **Multi-Server Deployment Kit Tests** | `infra/multi-server/tests.py` | **4** | Validation of all 4 multi-server Compose files & `.env.example`, `verify_cluster.py` multi-node load-balancing verification, failure reporting, and technical report deliverables. |

---

## 10. Evaluation Rubric Alignment, Team Contributions & Conclusion

### 10.1 Alignment with WAMS Evaluation Criteria (Section 6)

| Evaluation Criterion | Weight | How Anicar Satisfies & Exceeds the Criterion |
| :--- | :---: | :--- |
| **1. Conception** | **25%** | Clean decomposition into `accounts`, `vet` (`registry`, `vaccination`, `mock_vet_api`, `reports`, `vetpages`), and `worker` with isolated PostgreSQL databases (`db_accounts`, `db_vet`), formal REST contract (`docs/VET_API_CONTRACT.md`), and immutable stock ledger design. |
| **2. Implémentation** | **30%** | Full production-ready Django 5.2 + DRF + Gunicorn microservices, 3 role workspaces (`Admin`, `Vet`, `Farmer`), bilingual `EN`/`AR` (LTR/RTL) interface, official A4 PDF FP6 Campaign Report & Farmer Booklet exports, and PWA offline field queue. |
| **3. Déploiement multi-serveurs** | **20%** | Modular 4-server Docker Compose stacks (`infra/multi-server/docker-compose.{core,accounts,vet,worker}.yml`), cross-platform launcher scripts (`start-node.sh` / `.ps1`), multi-instance Consul discovery, Traefik round-robin load balancing, and `verify_cluster.py`. |
| **4. Asynchrone + sécurité** | **15%** | RabbitMQ durable queue (`anicare.events`) with persistent `worker` consumer, HMAC-SHA256 signed bearer tokens, `pending` $\rightarrow$ `active` account approval gate, multi-tenant clinic scoping, and `Idempotency-Key` protection. |
| **5. Présentation + documentation** | **10%** | Comprehensive `README.md`, `docs/TECHNICAL_REPORT.md` + `.pdf`, `docs/MULTI_SERVER_DEPLOYMENT.md`, `docs/LIVE_DEMO_SCRIPT.md`, `docs/VET_API_CONTRACT.md`, and 80+ automated CI tests. |

### 10.2 Team Contributions

- **Bengriche Abdellah (Team Leader)**: Overall microservices architecture, Traefik + Consul + RabbitMQ integration, Multi-Server Deployment Kit (`infra/multi-server`), Administrator Portal, Accounts<->Vet token bridge, Async Worker microservice, and Technical Report integration.
- **Chablaoui Salim**: Immutable Vaccination Stock Ledger (`services/vet/vaccination`), database constraints, atomic dose accounting, vial return reconciliation, and microservices containerization.
- **Zorgani Abdelmoumen**: Veterinary Registry (`services/vet/registry`), clinic-scoped DRF REST APIs, Vet Workspace (`services/vet/vetpages`), idempotent `OperationLog`, and `docs/VET_API_CONTRACT.md`.
- **Benterkia Ilyes**: Official FP6 Campaign Report calculation engine (`services/vet/reports`), species coverage analytics, and WeasyPrint / fallback A4 PDF export pipeline.
- **Osmani Chaima & Obahia Ayoub**: Accounts & Identity microservice (`services/accounts`), 3-card interactive registration & role workflows, Farmer Digital Vaccination Booklet & Visit Booking workspace, bilingual English/Arabic (`LTR`/`RTL`) localization, and UI/UX refinement.

### 10.3 Conclusion

**Anicar** delivers a complete, resilient, and verifiable microservices pipeline tailored to Algerian veterinary campaign operations. By combining **isolated PostgreSQL databases**, **Consul** dynamic service discovery, **Traefik v3** reverse proxy load balancing, **RabbitMQ** asynchronous event processing, **cryptographic role-based authentication**, and a **turn-key multi-server deployment kit**, the platform fulfills every functional and architectural requirement of the ING4-GL WAMS specification while remaining simple to deploy, test, and demonstrate live.
