# Vet Service API (`services/vet`)

Consul service name: `vet`  
Database: `vet_db` (`vet_user`)

## Vaccination & Stock (`services/vet/vaccination`)

- `POST /batches`: create a `VaccineBatch` (`campaign_id`, `batch_number`, `vial_count`, `doses_per_vial`).
- `POST /vaccinations`: record a vaccination (`batch_id`, `farmer_id`, `animal_id`). Checks that doses remain, one dose per animal per campaign, and vaccinated count does not exceed `CensusLine.presented_count`.
- `POST /vaccinations/<id>/corrections`: add a `+1` or `-1` `VaccinationCorrection` with `reason`.
- `GET /campaigns/<campaign_id>`: get campaign batches, computed balances, and vial returns.
- `POST /campaigns/<campaign_id>/close`: record vial returns (`empty_vials`, `unused_vials`, `broken_vials`, `lost_vials`) and close campaign stock.

## Registry & Census (`/api/registry/`)

- `GET/POST /api/registry/clinics/`
- `GET/POST/PATCH /api/registry/farmers/`
- `POST /api/registry/farmers/<id>/link-account/`
- `GET/POST/PATCH /api/registry/animals/`
- `GET/POST/PATCH /api/registry/campaigns/`
- `GET/POST/PATCH /api/registry/censuses/`
- `GET/POST/PATCH /api/registry/census-lines/`
- `GET /api/registry/booklet/<farmer_id>/`
- `GET /api/registry/campaign-report-data/<campaign_id>/`
