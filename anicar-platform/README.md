# Anicar platform: week 1 walking skeleton

What this proves (what the microservices teacher grades):

1. Two separate services (accounts, vet), each its own container.
2. Each service registers itself in **Consul** when it starts, with a health check.
3. A **gateway (Traefik)** is the single public entry point and builds its routes from Consul.
4. One service finds another **through Consul**, not by a fixed address (`/vet/call-accounts`).

## 1. Install (once per laptop)

- Docker Desktop (Windows or Mac) or Docker Engine with the Compose plugin (Linux). Check: `docker compose version`.
- Git.

## 2. Start everything

```bash
git clone <repo-url> && cd <repo>
docker compose up --build
```

The first start downloads images and takes a few minutes. When the logs show
`registered in Consul as accounts-...` and `registered in Consul as vet-...`, it is up.
Stop with `Ctrl+C`, then `docker compose down`.

## 3. Check each piece (do these in order)

| Open in the browser | What you should see |
|---|---|
| http://localhost:8500 | Consul interface. Under Services: `accounts` and `vet`, both green (passing). |
| http://localhost:8000/accounts/health | `{"status": "ok", "service": "accounts"}` |
| http://localhost:8000/vet/health | `{"status": "ok", "service": "vet"}` |
| http://localhost:8000/vet/call-accounts | JSON saying the vet service **found accounts at some address** and got an answer. This is the discovery proof. |
| http://localhost:8081 | Traefik dashboard. Under HTTP Routers: `accounts` and `vet`. |

If the first start gives a 404 on `/accounts/health`, wait 15 seconds and reload: the gateway refreshes its routes from Consul every few seconds.

## 4. The demo for the teacher: kill a service

```bash
docker compose stop accounts
```

Wait about 15 seconds. In Consul, `accounts` turns red (critical). `/vet/call-accounts` now answers
`accounts is not registered or not healthy` (HTTP 503). Then:

```bash
docker compose start accounts
```

It registers again and turns green. Practice this until you can do it without looking at notes.

## 5. Run the tests (no Docker needed)

```bash
cd services/accounts && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && python manage.py test
```

## 6. Layout

```
docker-compose.yml        Consul, gateway, services (start everything)
services/<name>/          one folder per service
  config/                 Django settings and URLs
  consul_client.py        registers in Consul, finds other services
  entrypoint.sh           registers, then starts the web server
  tests.py                tests
```

Add a new service by copying `services/accounts`, changing `SERVICE_NAME`, and adding a block to `docker-compose.yml`.

## 7. Known limits of this skeleton

- No database yet. In week 2 each service gets its own PostgreSQL database.
- No login token check yet (week 2).
- Image versions (`hashicorp/consul:1.19`, `traefik:v3.1`) and the Traefik-reads-Consul settings were written from documentation and **not run by the author**. If they fail, send the exact error.
- Running on two laptops (week 4) is not set up here. In outline: one laptop runs Consul; the other starts its services with `CONSUL_HOST` set to the first laptop's IP and `SERVICE_ADDRESS` set to its own IP, with the service port published in Compose.

## 8. If something fails

| Symptom | Likely cause |
|---|---|
| `docker: command not found` | Docker is not installed or not running. |
| Port already in use (8000, 8081, 8500) | Another program uses it. Change the left number of the port in `docker-compose.yml`. |
| Service restarts again and again | `docker compose logs <service>`: usually Consul was not ready; it retries 30 times. |
| `/accounts/health` gives 404 after a minute | Open the Traefik dashboard. If the router is missing, check the tags in Consul (click the service, then Tags). |
| Consul shows the service red from the start | The health URL is not reachable from the Consul container. Check `SERVICE_ADDRESS` equals the Compose service name. |
