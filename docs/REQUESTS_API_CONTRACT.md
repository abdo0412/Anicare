# Requests Service API (`services/requests`)

Consul service name: `requests`  
Database: `requests_db` (`requests_user`)

## Endpoints

- `GET /health`: health check for Consul.
- `GET /cases`: list cases (`Case`) scoped by role (`farmer`, `veterinarian`, `administrator`).
- `POST /cases`: create a new `Case` (`farmer_id`, `clinic_id`, `animal_id`, `campaign_id`, `case_type`, `priority`, `preferred_date`, `symptoms`).
- `GET /cases/<case_id>`: retrieve a case and its `CaseUpdate` entries.
- `POST /cases/<case_id>/updates`: append a `CaseUpdate` (`note`, `new_status`, `scheduled_date`).
