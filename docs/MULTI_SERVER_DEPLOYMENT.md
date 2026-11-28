# Multi-Server & 2-Laptop Deployment Guide — AniCare 4-Microservice Pipeline (WAMS 2.7)

This guide documents deploying **AniCare's 4 autonomous microservices** (`accounts`, `vet`, `reports` + `reports-worker`, `requests` + `requests-worker`) across distinct machines using **Consul** (`:8500`) for service discovery, **RabbitMQ** (`:5672` / `:15672`) for asynchronous messaging, **Traefik v3.1** (`:8000` / `:8081`) for reverse-proxy routing & load balancing, and **private isolated PostgreSQL 16 databases**.

---

## 1. Network & Firewall Pre-Flight Check

1. Obtain each machine's LAN IP (`ipconfig` on Windows, `ip a` on Linux) on the shared Wi-Fi / hotspot.
2. Verify reachability before starting containers:
   ```powershell
   ping <LAPTOP1_IP>
   Test-NetConnection <LAPTOP1_IP> -Port 8500
   Test-NetConnection <LAPTOP1_IP> -Port 5672
   Test-NetConnection <LAPTOP1_IP> -Port 8000
   ```
3. Open required inbound TCP ports on Windows Firewall:
   ```powershell
   New-NetFirewallRule -DisplayName "AniCare WAMS Multi-Server" -Direction Inbound -Protocol TCP -LocalPort 8000,8001,8002,8003,8004,8081,8500,5672,15672 -Action Allow
   ```
4. **Strict Database Isolation**: Port `5432` is never published to the host network; each service communicates exclusively with its own private PostgreSQL database inside its Docker network.

---

## 2. Two-Laptop Cluster Topology (`infra/multi-laptop/`)

- **Laptop 1 (`LAPTOP1_IP`, e.g. `192.168.1.10`)** — `infra/multi-laptop/docker-compose.laptop1.yml`:
  - Runs `consul` (`:8500`), `rabbitmq` (`:5672` / `:15672`), `gateway` (Traefik `:8000` / `:8081`), `accounts` (`:8001`), `vet` (`:8002`), and private `postgres_laptop1` (`accounts_db`, `vet_db`).
- **Laptop 2 (`LAPTOP2_IP`, e.g. `192.168.1.20`)** — `infra/multi-laptop/docker-compose.laptop2.yml`:
  - Runs `reports` (`:8003`), `reports-worker`, `requests` (`:8004`), `requests-worker`, and private `postgres_laptop2` (`reports_db`, `requests_db`).
  - Dynamically registers `reports` and `requests` in Laptop 1's Consul (`CONSUL_HOST=$LAPTOP1_IP`) and consumes `reports.pdf_jobs` & `requests.case_sync` from Laptop 1's RabbitMQ (`RABBITMQ_HOST=$LAPTOP1_IP`).

### Launch Commands

**On Laptop 1:**
```powershell
$env:LAPTOP1_IP = "192.168.1.10"
docker compose -f infra/multi-laptop/docker-compose.laptop1.yml up --build -d
docker compose -f infra/multi-laptop/docker-compose.laptop1.yml exec vet python manage.py seed_demo
```

**On Laptop 2:**
```powershell
$env:LAPTOP1_IP = "192.168.1.10"
$env:LAPTOP2_IP = "192.168.1.20"
docker compose -f infra/multi-laptop/docker-compose.laptop2.yml up --build -d
```

---

## 3. Five-Server Full Topology (`infra/multi-server/`)

Every microservice runs on its own separate server/VM (`infra/multi-server/.env.example` → `.env`):

| Server | IP Variable | Compose File | Components | Exposed Ports |
| :--- | :--- | :--- | :--- | :--- |
| **Server 1** | `INFRA_IP` | `docker-compose.infra.yml` | Traefik + Consul + RabbitMQ | `8000`, `8081`, `8500`, `5672`, `15672` |
| **Server 2** | `ACCOUNTS_IP` | `docker-compose.accounts.yml` | `accounts` + `accounts_db` | `8001` |
| **Server 3** | `VET_IP` | `docker-compose.vet.yml` | `vet` + `vet_db` | `8002` |
| **Server 4** | `REPORTS_IP` | `docker-compose.reports.yml` | `reports` + `reports-worker` + `reports_db` | `8003` |
| **Server 5** | `REQUESTS_IP` | `docker-compose.requests.yml` | `requests` + `requests-worker` + `requests_db` | `8004` |

---

## 4. End-to-End Cluster Verification

From either laptop/server:
```powershell
powershell -ExecutionPolicy Bypass -File infra/verify_pipeline.ps1 -HostIp <LAPTOP1_IP>
# or
python infra/verify_pipeline.py --host <LAPTOP1_IP>
```
