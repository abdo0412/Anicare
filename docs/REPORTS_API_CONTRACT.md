# Report Service API (`services/reports`)

Consul service name: `reports`  
Database: `reports_db` (`reports_user`)

## Endpoints

- `GET /health`: health check for Consul.
- `GET /campaigns/<campaign_id>`: discovers `vet` through Consul, fetches campaign totals and Annex 1 holder list from `/api/registry/campaign-report-data/<campaign_id>/`, renders the PDF report (`lang=ar` or `lang=en`), saves a `StoredReport` in `reports_db`, and returns `application/pdf`. Returns `503` if `vet` is unreachable.
- `GET /stored`: list stored PDF reports in `reports_db`.
- `GET /stored/<report_id>`: download a stored PDF report.
