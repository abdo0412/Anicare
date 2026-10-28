# Vet vaccination API

The Vet service provides an append-only vaccination ledger for registry campaigns, vaccine batches and vial returns. Requests are JSON. Through the Traefik gateway, use the `/vet` prefix; paths below are relative to the Vet service (for example, `POST http://localhost:8000/vet/batches`).

Campaigns and farmers are owned by the Vet registry API, not by this vaccination module. The vaccination module stores their numeric IDs as external references; it does not create, edit, or query registry records or read another service's database. Create a registry campaign and farmer first, then pass their IDs to the vaccination endpoints. Until the registry API is integrated, batch creation accepts a campaign ID as an external reference and cannot verify that it exists.

## Dose accounting

A batch has a vial count and a fixed number of doses per vial:

```text
doses presented = vial count * doses per vial
doses administered = vaccination records + all correction dose deltas
doses remaining = doses presented - doses administered
```

Each vaccination record represents one dose for one animal. A campaign cannot record a second vaccination for the same animal, even if its first record was corrected. Corrections are new signed entries against the original vaccination: `dose_delta: -1` reverses its dose and `dose_delta: 1` reinstates a reversed dose. The effective dose count for one animal must remain either zero or one. Corrections require a reason and are accepted only while the campaign is open. Vaccination and correction records cannot be deleted by the API.

Example: a batch of 10 vials with 5 doses each presents 50 doses. After 12 vaccinations, its balance is `50 - 12 = 38`. Reversing one mistaken record appends a `-1` correction, so the computed balance becomes `50 - (12 - 1) = 39`. No balance value is stored; it is recalculated from the batch, vaccination records, and corrections when requested.

## Campaign and batch endpoints

Campaigns are created by the registry owner. `GET /campaigns` lists campaign IDs with local vaccination-stock status, batches, balances, and return summaries. `GET /campaigns/123` returns one campaign's local stock data. A `404` means no stock record exists yet for that campaign ID.

### Create a batch

`POST /batches`

```json
{
  "campaign_id": 1,
  "batch_number": "LOT-001",
  "vial_count": 10,
  "doses_per_vial": 5
}
```

Both counts must be positive integers. Batch numbers are unique. A batch can only be added to an open campaign. The response includes the presented, administered, and computed remaining doses.

`campaign_id` must be an ID issued by the registry. The first batch creates a local stock record for that external ID. `GET /batches` lists batches; optionally filter with `?campaign_id=1`. `GET /batches/1` returns one batch and its current dose balance.

### Record one vaccination

`POST /vaccinations`

```json
{"batch_id": 1, "farmer_id": 42, "animal_id": "animal-123"}
```

`farmer_id` is the registry's farmer ID; `animal_id` identifies the animal (or registry census-line ID) and is unique within a campaign. Returns `201` on success. It returns `400` if the batch has no doses left, the campaign is closed, or that animal already has a vaccination in the campaign. `GET /vaccinations` lists records; filter with `?batch_id=1` or `?campaign_id=1`.

### Append a correction

`POST /vaccinations/1/corrections`

```json
{"dose_delta": -1, "reason": "Entry was recorded for the wrong animal"}
```

Use `-1` to reverse the original dose or `1` to reinstate a reversed dose. Other values, a second reversal of an already reversed vaccination, or an increase beyond one effective dose are rejected with `400`. The response reports the recalculated batch balance.

## Close a campaign and return vials

`POST /campaigns/123/close`

Supply exactly one return summary per batch. The four categories must account for every vial in that batch:

```json
{
  "returns": [
    {
      "batch_id": 1,
      "empty_vials": 2,
      "unused_vials": 5,
      "broken_vials": 1,
      "lost_vials": 2
    }
  ]
}
```

The example accounts for all 10 vials. Empty, unused, broken, and lost counts are recorded as an immutable batch return summary. A campaign can only be closed once; a closed campaign rejects new batches, vaccinations, and corrections.

Vial disposition and dose usage are deliberately distinct ledgers: returning an unused, broken, or lost vial does not pretend that its doses were administered. Therefore the batch balance remains the computed `doses presented - net doses administered`; the return summary records where the physical vials ended up. This keeps the balance derivable only from the batch and vaccination/correction entries.

Validation errors return `400` as `{"error":"..."}`; missing campaign, batch, or vaccination IDs return `404`.

## Persistence and tests

Each service owns its data store: the Vet service uses a dedicated PostgreSQL database and Docker Compose persists it in the `vet-postgres-data` volume. The Vet service never reads the Accounts database or the Registry-owned campaign and farmer tables. It stores only external campaign/farmer IDs needed to associate its vaccination records. Database settings are provided through environment variables. Set `VET_DATABASE_NAME`, `VET_DATABASE_USER`, and `VET_DATABASE_PASSWORD` in the environment to override the local-development defaults used by Compose.

At process startup, Vet waits for its own PostgreSQL database to become healthy and applies its migrations before registering with Consul. For local tests without Docker, Django settings default to SQLite; run the automated API and accounting tests from this directory with:

```powershell
python manage.py test
```

With Docker running, build and start the complete platform from the repository root:

```powershell
docker compose up --build
```

The Compose PostgreSQL container is a database server for this development stack; Vet uses its own `anicar_vet` database and `anicar_vet` user. Other services must be given their own database and user rather than accessing Vet's schema.
