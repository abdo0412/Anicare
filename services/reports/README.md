# Report Service (`services/reports`)

Owner: **Ilyes (B)** — Standalone Report Microservice (Arabic/English PDF, Consul discovery, Annex 1, Stored Reports).

## Responsibilities
- Runs inside its own Docker container with WeasyPrint and Arabic fonts (`fonts-hosny-amiri`, `fonts-noto-core`, `fonts-dejavu-core`) and its own PostgreSQL database (`reports_db` / `reports_user`).
- Registers in Consul as `reports` (`/reports`).
- Receives a `campaign_id` (`GET /campaigns/<campaign_id>`), discovers the `vet` service through Consul, fetches the campaign species totals, batch stock/return balances, and the **holder list (Annex 1)**, renders the bilingual Arabic (RTL) & English PDF report with Annex 1 (leaving room for the official stamp and signature, black-and-white printable), stores a copy (`StoredReport`) in `reports_db`, and returns the PDF.
- Returns a clear HTTP `503 Service Unavailable` error message when the `vet` service is down or unreachable in Consul.

## Running Tests
```bash
cd services/reports
python manage.py test
```
