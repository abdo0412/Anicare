# 🎬 AniCare — Live Presentation & Defense Script (Salim's 4-Microservice Pipeline)

**Project:** AniCare — Livestock Health & Vaccination Tracking Platform  
**Course:** UMBB · ING4 GL Semestre 7 · Web Avancé et Microservices (WAMS)  
**Supervisor:** Dr. YAHIATENE  

---

## ⚡ Pre-Demo Checklist (1 Minute Before Presentation)

```powershell
# 1. Start full 4-microservice + RabbitMQ + Consul + Traefik stack
docker compose up --build -d

# 2. Ensure fresh demo data (Dr. Meriem Khelifi in Pending state)
docker compose exec vet python manage.py seed_demo

# 3. Run automated pipeline & contract verification
powershell -ExecutionPolicy Bypass -File infra/verify_pipeline.ps1
```
Open **[http://localhost:8000/](http://localhost:8000/)** in your browser.

---

## 🌐 Step 0: Public Landing Page & Animated 3-Card Role Registration (1.5 mins)

1. Open the **Public Landing Page (`/`)**:
   - Highlight the **Warm Botanical Sage & Meadow Emerald** Bento command deck, live platform statistics, three workspace cards, and active vaccination campaigns board.
   - Toggle **`EN` / `عربي`** in the floating pill navbar to demonstrate instant English LTR ↔ Arabic RTL switching.
2. Click **Create Account (`/register/`)**:
   - Show the **Interactive 3-Card Role Chooser** (**Farmer / Breeder**, **Veterinary Clinic**, **Veterinarian**).
   - Click **Farmer / Breeder** — cards dock cleanly and farm-specific fields unfold (*Farm Address*, *Main Livestock Species*, *Approximate Herd Size*).
   - Click **Veterinarian** — form switches dynamically to professional credentials (*Veterinary License Number*, *Practice Clinic*, *Specialty*) with the **Interactive Scanned Certificate Upload Box**.

---

## 🧭 Step 1: Administrator Workspace & Certificate Scan Verification (2 mins)

1. Log in as **Administrator** at `/login/` (1-click **Admin** demo pill):
   - **Username:** `admin` · **Password:** `admin12345`
2. Open **Administrator Dashboard (`/admin-portal/`)**:
   - Show platform KPIs, Wilaya distribution bar chart, **Global Search**, **Export Summary CSV**, and **Sync Demo Data**.
3. Inspect & Approve a Veterinarian Registration (`/admin-portal/registrations/`) (*UC-ADMIN-01*):
   - Locate **Dr. Meriem Khelifi** (`dr_meriem`, License `DZ-VET-2025-142`, *Blida Central Veterinary Clinic*).
   - Click **View Certificate** — preview her scanned bilingual veterinary license in the modal, then click **Approve**.
4. Open **Platform Status & WAMS Pipeline (`/admin-portal/status/`)** (*UC-ADMIN-03*):
   - Show live Consul discovery for all **4 microservices** (`accounts`, `vet`, `reports`, `requests`) and isolated PostgreSQL databases (`accounts_db`, `vet_db`, `reports_db`, `requests_db`).
   - Trigger **Trigger Async PDF Job (RabbitMQ)** and **Publish Async Case Event (RabbitMQ)** on exchange `anicar.events` and show `reports-worker` (`reports.pdf_jobs`) and `requests-worker` (`requests.case_sync`) consuming and archiving jobs live.

---

## 🩺 Step 2: Veterinarian Workspace, Census & Stock Alerts (2 mins)

1. Log out and sign in as **Veterinarian**:
   - **Username:** `vet1` (Dr. Amine Benali — *Boumerdes Veterinary Clinic*) · **Password:** `vet12345`
2. Show **Veterinarian Home (`/vet/home/`)** → **Farmers (`/vet/farmers/`)** → **Karim Haddad (`/vet/farmers/1/`)**:
   - Highlight multi-tenant clinic scoping, **Export CSV**, **Official Livestock Censuses** (`Cattle`, `Sheep`), **Batch Herd Vaccination** (syncing to `requests.case_sync` via RabbitMQ), and **1-Click Accounts Invitation**.
3. Open **Vaccine Batches (`/vet/batches/`)** (*UC-VET-05*):
   - Show automatic cold-chain alerts: **Low Stock** (`LOT-B2` Brucellosis — 30 doses), **Expiring ≤ 30d** (`LOT-D4` Sheep Pox), and **Expired** (`LOT-C3` PPR).

---

## 💉 Step 3: Field Vaccination, Idempotency & Offline Queue (1.5 mins)

1. Open **Vaccination (`/vet/vaccinations/new/`)** (*UC-VET-06*):
   - Select **Karim Haddad** — **HTMX** dynamically loads Karim's ear-tagged animals (`#0142`, `#0143`).
   - Highlight **UUID `Idempotency-Key` anti-double-deduction** (retries return `HTTP 200 replayed=True` without deducting a second dose) and **PWA Offline Queue** (`localStorage` auto-sync in `offline-queue.js`).

---

## 📄 Step 4: Official FP6 + Annex 1 Campaign Report & Vial Reconciliation (1.5 mins)

1. Open **Campaigns (`/vet/campaigns/1/`)** (*Autumn FMD Campaign*):
   - Show the **Campaign Stock & Vial Returns** table (`Received = Empty + Unused + Broken + Lost`).
   - Click **FP6 HTML** / **FP6 PDF** (`/vet/campaigns/1/fp6/?format=pdf` or `/reports/campaigns/1?lang=ar`) — show **Section B** (species coverage %), **Section C** (vial reconciliation), and **Annex 1** (nominal holder list), rendered to A4 PDF via WeasyPrint.

---

## 🌾 Step 5: Farmer Digital Booklet & Animal Certificate (1.5 mins)

1. Log out and sign in as **Farmer**:
   - **Username:** `farmer1` (Karim Haddad) · **Password:** `farmer12345`
2. Open **My Vaccination Booklet (`/farmer/booklet/`)** (*UC-FARM-01*):
   - Show **100% Herd Immunity Coverage**, censuses, vaccination history, **Download (PDF)** (`/farmer/booklet/?format=pdf`), and individual **PDF Certificate** (`/farmer/animals/1/certificate/?format=pdf`).
   - Switch to **Arabic (`عربي`)** to show full RTL **دفتر التلقيح الخاص بي**.

---

## 🌐 Bonus: Live Infrastructure Dashboards & Multi-Server Proof (1 min)

- **Consul Registry (`:8500`)**: `accounts`, `vet`, `reports`, `requests` passing health probes.
- **RabbitMQ Management (`:15672`)**: `anicar.events` topic exchange + active consumers on `reports.pdf_jobs` and `requests.case_sync`.
- **Traefik Dashboard (`:8081`)**: Dynamic Consul Catalog HTTP routers & load balancing.
- **Automated Verification**: `python infra/verify_pipeline.py` or `powershell -ExecutionPolicy Bypass -File infra/verify_pipeline.ps1`.
