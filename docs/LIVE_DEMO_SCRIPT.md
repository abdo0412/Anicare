# 🎬 Anicar — 5-Step Live Presentation & Defense Script

**Project:** Anicar — Livestock Health & Vaccination Tracking Platform  
**Supervisor:** Dr. YAHIATENE  
**Team Leader:** Bengriche Abdellah  
**Team:** Bengriche Abdellah · Chablaoui Salim · Benterkia Ilyes · Zorgani Abdelmoumen · Osmani Chaima · Obahia Ayoub  

---

## ⚡ Pre-Demo Checklist (1 Minute Before Presentation)

```powershell
cd services/vet
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8088
```

Open **[http://127.0.0.1:8088/login/](http://127.0.0.1:8088/login/)** in your browser.

---

## 🧭 Step 1: Administrator Workspace & Registration Validation (2 mins)

1. Log in as **Administrator**:
   - **Username:** `admin`
   - **Password:** `admin12345`
2. Show the **Administrator Dashboard (`/admin-portal/`)**:
   - Highlight the platform-wide KPIs: Pending Registrations, Veterinary Clinics, Active Veterinarians, Registered Farmers, Animals, Active Campaigns, and Vaccine Batches.
   - Click the **Language Toggle (`EN` / `عربي`)** in the top bar to demonstrate instant English LTR ↔ Arabic RTL switching across the entire interface.
3. Navigate to **Pending Registrations (`/admin-portal/registrations/`)** (*UC-ADMIN-01*):
   - Point out the pending request from **Dr. Meriem Khelifi** (`dr_meriem`, License `DZ-VET-2025-142`, *Clinique Blida Centre*).
   - Click **Approve** — explain that Anicar automatically activates her account, links her `VetProfile` to *Clinique Blida Centre*, and records the administrator review timestamp.
4. Navigate to **Platform Status (`/admin-portal/status/`)** (*UC-ADMIN-03*):
   - Show the live health status of the microservices (`vet`, `accounts`), Consul Service Registry, PostgreSQL database connection, and the idempotent `OperationLog` audit trail.

---

## 🩺 Step 2: Veterinarian Workspace & Clinic-Scoped Operations (2 mins)

1. Log out and sign in as **Veterinarian**:
   - **Username:** `vet1` (Dr. Amine Benali — *Clinique Boumerdès*)
   - **Password:** `vet12345`
2. Show **Farmers (`/vet/farmers/`)** & **Holding Detail (`/vet/farmers/1/`)** (*UC-VET-02, UC-VET-03*):
   - Open **Karim Haddad**’s holding in *Boumerdès* and show his tagged animals (`#0142` Bovin, `#0143` Ovin).
   - Explain **Multi-Tenant Clinic Scoping**: Dr. Amine only sees farmers and animals belonging to *Clinique Boumerdès*.
3. Navigate to **Vaccine Batches (`/vet/batches/`)** (*UC-VET-05*):
   - Highlight the three automatic stock alert banners:
     - **Low Stock Warning** (`LOT-B2` Brucellose — 30 doses remaining)
     - **Expiring Within 30 Days Warning** (`LOT-D4` Clavelée ovine — ≤ 30 days)
     - **Expired Batch Alert** (`LOT-C3` PPR — blocked from selection in vaccination forms)

---

## 💉 Step 3: Recording a Field Vaccination & Offline Queue (2 mins)

1. Go to **Vaccination (`/vet/vaccinations/new/`)** (*UC-VET-06*):
   - Select Farmer **Karim Haddad** — point out how **HTMX** dynamically loads only Karim’s animals without reloading the page.
   - Select Animal `#0142`, Campaign **Campagne FMD automne**, and Batch **FMD — LOT-A1**.
   - Explain the **Idempotency & Offline Field Queue**:
     - Every form carries a hidden UUID `submission_id` (`Idempotency-Key`) preventing double dose deduction on double-click or flaky rural 3G/4G retries.
     - If the veterinarian loses connectivity in the field, the top badge switches to **Offline (Local Queue)** and stores vaccinations in `localStorage` until connectivity returns.
   - Click **Record vaccination** and show the flash confirmation with the updated batch balance.

---

## 📄 Step 4: Official FP6 Campaign Report & Vial Reconciliation (1.5 mins)

1. Go to **Campaigns (`/vet/campaigns/1/`)**:
   - Click **FP6** to open the official A4 **Veterinary Vaccination Campaign Report** (`/vet/campaigns/1/fp6/`) (*UC-VET-08*).
   - Point out:
     - **Section B:** Quantitative results by species and automatic vaccination coverage percentage.
     - **Section C:** Vaccine delivery, doses used, vial returns, and automatic discrepancy calculation.
   - Click **Download PDF** (`/vet/campaigns/1/fp6/?format=pdf`) to download the A4 PDF document.

---

## 🌾 Step 5: Farmer Digital Vaccination Booklet (1.5 mins)

1. Log out and sign in as **Farmer**:
   - **Username:** `farmer1` (Karim Haddad)
   - **Password:** `farmer12345`
2. Show **My Vaccination Booklet (`/farmer/booklet/`)** (*UC-FARM-01*):
   - Show the holding KPIs, **Livestock Census by Species**, **Holding Animals**, and the **Vaccination History** table showing batch `LOT-A1` and the next booster due date.
   - Switch to **Arabic (`عربي`)** to show how farmers can read and print their official **دفتر التلقيح الخاص بي** in Arabic, or click **Download (PDF)** (`?format=pdf`).
