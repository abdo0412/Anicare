# Vet API contract — PROPOSED by the registry side (needs the Vet API owner's approval)

The registry only needs these calls. Every field below is what the pages already send/read
(see `vetpages/vetapi.py`). Anything the real API names differently is a one-line change there.

**Rule agreed in the assignment:** the ledger is the single source of truth for dose counts, batch balances,
corrections and vial returns. The registry never stores or computes a balance; it only displays what the API returns.

Auth: `Authorization: Bearer <VET_API_TOKEN>` (service token). Writes carry `Idempotency-Key: <uuid>`.
Errors: `4xx` = nothing happened, body `{"error": "<code>", "errors": {"<field>": ["msg"]}}`. `5xx`/timeout = outcome unknown.

| Method + path | Request | Success response |
|---|---|---|
| `GET /batches?q=&status=&campaign_id=` | – | `200 {"results":[Batch]}` |
| `GET /batches/{id}` | – | `200 Batch` / `404` |
| `POST /vaccinations` | `{farmer_id, animal_id, campaign_id\|null, batch_id, vaccination_date (ISO), doses_administered (int>=1), next_due_date\|null, notes, veterinarian_id}` | `201 {id, ..., batch_balance_after}`; replay of same key → `200` same body |
| `GET /vaccinations?campaign_id=&farmer_id=&date_from=&date_to=&status=` | – | `200 {"results":[Vaccination]}` |
| `POST /batches/{id}/returns` | `{vials (int>=1), reason}` | `201 {"batch": Batch}` |
| `POST /batches/{id}/corrections` | `{delta_doses (int != 0), reason}` | `201 {"batch": Batch}` |

`Batch` = `{id, vaccine_name, lot_number, expiration_date, balance_doses, doses_per_vial, low_stock_threshold, status ("ok"|"low"|"expired"), campaign_id|null}`

`Vaccination` = `{id, farmer_id, animal_id, campaign_id, batch_id, lot_number, vaccine_name, vaccination_date, doses_administered, next_due_date, status, veterinarian_id, notes}`

Conflict/validation codes used by the UI: `409 {"error":"insufficient_stock","balance_doses":N}`, `400 {"error":"validation","errors":{...}}`.

Questions for the Vet API owner:
1. What is a "batch" exactly (lot of one vaccine? per clinic?) and who may see which batches?
2. Does a vial return add `vials x doses_per_vial` doses, or something else?
3. Which vaccination statuses exist (the report filter passes `status` through unchanged)?
4. Does the API honour `Idempotency-Key` on all three POSTs (replay = same answer, no second deduction)?
5. Will the API validate IDs against the registry lookups below?

## Registry lookups the Vet API can call (service token `REGISTRY_SERVICE_TOKEN`)
`GET /api/registry/lookup/farmers/{id}/` → `{id, full_name, wilaya, clinic_id, is_active}`
`GET /api/registry/lookup/animals/{id}/` → `{id, farmer_id, tag_number, species}`
`GET /api/registry/lookup/campaigns/{id}/` → `{id, name, status, target_species, start_date, end_date}`
No phone, e-mail or address is ever returned by these endpoints.
