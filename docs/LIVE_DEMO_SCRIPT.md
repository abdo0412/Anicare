# 🎬 Anicar — Live Presentation & Defense Script

**Project:** Anicar — Livestock Health & Vaccination Tracking Platform  
**Supervisor:** Dr. YAHIATENE  
**Team Leader:** Bengriche Abdellah  
**Team:** Bengriche Abdellah · Chablaoui Salim · Benterkia Ilyes · Zorgani Abdelmoumen · Osmani Chaima · Obahia Ayoub  

---

## ⚡ Pre-Demo Checklist (1 Minute Before Presentation)

### Option A — Full Docker Compose Microservices Stack (Recommended)
```powershell
docker compose up -d
```
Open **[http://localhost:8000/](http://localhost:8000/)** in your browser.

### Option B — Local Python Server
```powershell
cd services/vet
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8088
```
Open **[http://127.0.0.1:8088/](http://127.0.0.1:8088/)** in your browser.

---

## 🌐 Step 0: Public Landing Page & Animated 3-Card Role Registration (2 mins)

1. Open the **Public Landing Page (`/`)**:
   - Show the hero section, live platform statistics, role overview cards, and active vaccination campaigns board.
   - Toggle **`EN` / `عربي`** in the navbar to show instant English LTR ↔ Arabic RTL switching.
2. Click **Create Account (`/register/`)**:
   - Highlight the **Interactive 3-Card Role Chooser** (**Farmer / Breeder**, **Veterinary Clinic**, **Veterinarian**) displayed side by side before any text input appears.
   - Click **Farmer / Breeder** — show how the cards dock at the top and the form unfolds with farm-specific fields (*Farm Address*, *Main Livestock Species*, *Approximate Herd Size*).
   - Click **Veterinarian** — show how the form dynamically switches to professional credentials (*Veterinary License Number*, *Practice Clinic*, *Specialty*) and displays the **Interactive Certificate Scan Upload Box** (`+ Add File (Browse Computer)` with live preview).

---

## 🧭 Step 1: Administrator Workspace & Certificate Scan Verification (2 mins)

1. Log in as **Administrator** at `/login/` (or click the **Administrator** quick-fill demo card):
   - **Username:** `admin`
   - **Password:** `admin12345`
2. Show the **Administrator Dashboard (`/admin-portal/`)**:
   - Highlight the platform-wide KPIs, **Global Search bar**, **Export Summary CSV**, and **Sync Demo Data** button.
3. Inspect & Approve a Veterinarian Registration (`/admin-portal/` or `/admin-portal/registrations/`) (*UC-ADMIN-01*):
   - Point out the pending request from **Dr. Meriem Khelifi** (`dr_meriem`, License `DZ-VET-2025-142`, *Clinique Blida Centre*).
   - Click **View Certificate** — show the **inline modal preview** of her scanned veterinary certificate right next to the **Approve** and **Reject** buttons.
   - Click **Approve** — Anicar activates her account, links her `VetProfile` to *Clinique Blida Centre*, and records the administrator review timestamp.
4. Navigate to **Platform Status (`/admin-portal/status/`)** (*UC-ADMIN-03*):
   - Show live health checks for all **4 microservices** (`vet`, `accounts`, `reports`, `requests`), **Consul Service Registry**, isolated PostgreSQL databases (`accounts_db`, `vet_db`, `reports_db`, `requests_db`), archived PDF reports from the `reports` service, and active cases from the `requests` service.

---

## 🩺 Step 2: Veterinarian Workspace, Census, & Batch Herd Vaccination (2 mins)

1. Log out and sign in as **Veterinarian**:
   - **Username:** `vet1` (Dr. Amine Benali — *Clinique Boumerdès*)
   - **Password:** `vet12345`
2. Show **Farmers (`/vet/farmers/`)** & **Holding Detail (`/vet/farmers/1/`)** (*UC-VET-02, UC-VET-03*):
   - Point out the **Export CSV** button on the farmers list.
   - Open **Karim Haddad**’s holding in *Boumerdès*:
     - Show the **Livestock Censuses (`Census` & `CensusLine`)** recording target vs. presented headcount per species.
     - Show the **Batch Herd Vaccination** toolbar: select multiple animals with checkboxes, pick a vaccine batch, and vaccinate the selected herd in one click.
     - Show the **1-Click Farmer Invitation** integration with the `accounts` microservice for invited farmers.
3. Navigate to **Vaccine Batches (`/vet/batches/`)** (*UC-VET-05*):
   - Highlight the three automatic stock alert banners:
     - **Low Stock Warning** (`LOT-B2` Brucellose — 30 doses remaining)
     - **Expiring Within 30 Days Warning** (`LOT-D4` Clavelée ovine — ≤ 30 days)
     - **Expired Batch Alert** (`LOT-C3` PPR — blocked from selection in vaccination forms)

---

## 💉 Step 3: Recording a Field Vaccination & Offline Queue (1.5 mins)

1. Go to **Vaccination (`/vet/vaccinations/new/`)** (*UC-VET-06*):
   - Select Farmer **Karim Haddad** — **HTMX** dynamically loads only Karim’s animals.
   - Select Animal `#0142`, Campaign **Campagne FMD automne**, and Batch **FMD — LOT-A1**.
   - Highlight **Census & Stock Enforcement** (cannot exceed presented animals or remaining batch doses) and the **PWA Offline Queue** (`localStorage` sync when rural connectivity drops).

---

## 📄 Step 4: Official FP6 + Annex 1 Campaign Report & Vial Reconciliation (1.5 mins)

1. Go to **Campaigns (`/vet/campaigns/1/`)**:
   - Show the **Campaign Stock & Vial Returns** table and the **Close Campaign with Vial Returns** reconciliation form.
   - Click **FP6** to open the official A4 **Veterinary Vaccination Campaign Report** (`/vet/campaigns/1/fp6/`) (*UC-VET-08*), including **Section B** (species coverage), **Section C** (vial reconciliation), and **Annex 1** (nominal list of livestock holders).
   - Click **Download PDF** (`/vet/campaigns/1/fp6/?format=pdf`) to download the A4 PDF document.

---

## 🌾 Step 5: Farmer Digital Vaccination Booklet & Individual Animal Certificate (1.5 mins)

1. Log out and sign in as **Farmer**:
   - **Username:** `farmer1` (Karim Haddad)
   - **Password:** `farmer12345`
2. Show **My Vaccination Booklet (`/farmer/booklet/`)** (*UC-FARM-01*):
   - Point out the **Herd Vaccination Coverage %**, **Upcoming 30-Day Booster Alerts**, **Official Livestock Censuses**, and **Holding Animals**.
   - Click **PDF Certificate** next to animal `#0142` (`/farmer/animals/1/certificate/`) to view or download the **Individual Animal Health & Vaccination Certificate PDF**.
   - Switch to **Arabic (`عربي`)** to show how farmers can read and download their official **دفتر التلقيح الخاص بي** in Arabic.
