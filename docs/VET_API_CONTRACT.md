# Vet Service API Contract (`services/vet`)

Consul service name: `vet`  
Database: `vet_db` (`vet_user`)  
Gateway prefix: `/vet` (REST API & UI pages)

---

## 1. Authentication & Authorization

- **Bearer Token (`Authorization: Bearer <token>`)**: Issued by `services/accounts` (`POST /accounts/login` or `POST /accounts/invite`), verified via `GET /accounts/verify` (Consul discovery) with cryptographic shared-secret fallback (`TOKEN_SECRET`).
- **Internal Service Token**: `Authorization: Bearer <REGISTRY_SERVICE_TOKEN>` for service-to-service report aggregation (`/api/registry/campaign-report-data/<campaign_id>/`).
- **Role & Multi-Tenant Clinic Scoping**:
  - `administrator`: full cross-clinic read/write access.
  - `veterinarian`: scoped strictly to holdings, animals, censuses, and campaigns belonging to `user.vet_profile.clinic_id`.
  - `farmer`: read-only access to own digital booklet (`/api/registry/booklet/<farmer_id>/`); returns `403 Forbidden` for any other farmer's booklet.

---

## 2. Health & Discovery

| Method | Endpoint | Status Codes | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | `200 OK` | Consul health probe returning `{"status": "ok", "service": "vet"}`. |

---

## 3. Vaccination Stock & Ledger (`services/vet/vaccination` & `mock_vet_api`)

### Authoritative Stock & Campaign Reconciliation Endpoints
| Method | Endpoint | Status Codes | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/batches` | `201 Created`, `400 Bad Request`, `409 Conflict` | Create a `VaccineBatch` (`campaign_id`, `batch_number`, `vial_count`, `doses_per_vial`). |
| `POST` | `/vaccinations` | `201 Created`, `400 Bad Request`, `409 Conflict` | Record a vaccination (`batch_id`, `farmer_id`, `animal_id`). Enforces remaining batch doses, one dose per animal per campaign (`409`), and `vaccinated <= CensusLine.presented_count`. |
| `POST` | `/vaccinations/<id>/corrections` | `201 Created`, `400 Bad Request`, `404 Not Found` | Append a `+1` or `-1` `VaccinationCorrection` with mandatory `reason`. |
| `GET` | `/campaigns/<campaign_id>` | `200 OK`, `404 Not Found` | Return campaign stock status, batches, computed remaining doses, and vial returns. |
| `POST` | `/campaigns/<campaign_id>/close` | `200 OK`, `400 Bad Request`, `409 Conflict` | Record `empty_vials`, `unused_vials`, `broken_vials`, `lost_vials` (`received == empty + unused + broken + lost`) and close campaign stock. |

### Idempotent Ledger Endpoints (`/api/vet/` · Gateway `/vet/api/vet/`)
Write operations on the vaccination ledger enforce **strict idempotency** via the `Idempotency-Key: <uuid>` HTTP header (used by both the Django `OperationLog` and the offline PWA `localStorage` queue):

| Method | Endpoint | Status Codes | `Idempotency-Key` Behavior |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/vet/batches` | `200 OK` | List vaccine lots with computed status (`ok`, `low`, `expired`) and `expiring_soon` flag. |
| `GET` | `/api/vet/batches/<id>` | `200 OK`, `404 Not Found` | Inspect single batch balance and stock adjustment history. |
| `POST` | `/api/vet/vaccinations` | `201 Created` (first), `200 OK` (replay), `400`/`409` | Requires `Idempotency-Key` header. First submission deducts `doses_administered` and returns `201`; repeating the same `Idempotency-Key` returns the original record (`200`) **without double-deducting stock**. Rejects expired lots (`400`) or insufficient doses (`409`). |
| `POST` | `/api/vet/batches/<id>/returns` | `201 Created` (first), `200 OK` (replay), `400` | Idempotent vial return addition (`vials * doses_per_vial`) keyed by `Idempotency-Key`. |
| `POST` | `/api/vet/batches/<id>/corrections` | `201 Created` (first), `200 OK` (replay), `400`/`409` | Idempotent `+` / `-` dose stock adjustment with `reason`, keyed by `Idempotency-Key`. |
| `GET` | `/api/vet/vaccinations` | `200 OK` | Filter recorded vaccinations by `campaign_id`, `farmer_id`, `date_from`, `date_to`, `status`. |

---

## 4. Registry & Census REST API (`/api/registry/`)

| Method | Endpoint | Status Codes | Description |
| :--- | :--- | :--- | :--- |
| `GET`, `POST` | `/api/registry/clinics/` | `200 OK`, `201 Created` | List or register accredited veterinary clinics. |
| `GET`, `POST`, `PATCH` | `/api/registry/farmers/` | `200 OK`, `201 Created`, `403` | Clinic-scoped CRUD on farmer holdings (supports invited farmers without `accounts_user_id`). |
| `POST` | `/api/registry/farmers/<id>/link-account/` | `200 OK`, `400`, `404` | Link an invited farmer holding to an `accounts` `user_id`. |
| `GET`, `POST`, `PATCH` | `/api/registry/animals/` | `200 OK`, `201 Created` | Ear-tagged livestock CRUD (`Cattle`, `Sheep`, `Goat`, `Camel`). |
| `GET`, `POST`, `PATCH` | `/api/registry/campaigns/` | `200 OK`, `201 Created` | Prophylaxis vaccination campaigns (`planned`, `active`, `completed`, `cancelled`). |
| `GET`, `POST`, `PATCH` | `/api/registry/censuses/` | `200 OK`, `201 Created` | Official holding livestock censuses (`Census`). |
| `GET`, `POST`, `PATCH` | `/api/registry/census-lines/` | `200 OK`, `201 Created`, `400` | Per-species `target_count` and `presented_count` (`presented_count <= target_count`). |
| `GET` | `/api/registry/booklet/<farmer_id>/` | `200 OK`, `403 Forbidden`, `404` | Farmer digital sanitary booklet (holding info, animals, censuses, vaccinations). |
| `GET` | `/api/registry/campaign-report-data/<campaign_id>/` | `200 OK`, `403`, `404` | Aggregated species totals, batch vial returns, and Annex 1 nominal holder list consumed by `services/reports` and `reports-worker`. |
