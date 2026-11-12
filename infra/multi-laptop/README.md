# Multi-Laptop Run Guide (Week 4 Milestone)

This setup runs the Anicar microservices across **two physical laptops** connected to the same Wi-Fi/LAN network, joined to the same Consul registry and Traefik API gateway.

## Architecture Across Two Laptops

- **Laptop 1 (`LAPTOP1_IP`, e.g. `192.168.1.10`)**:
  - Runs `consul` (port `8500`), `gateway` (Traefik on port `8000`), `postgres`, `accounts`, and `vet`.
- **Laptop 2 (`LAPTOP2_IP`, e.g. `192.168.1.20`)**:
  - Runs `reports` (port `8003`) and `requests` (port `8004`) with its own local PostgreSQL container.
  - Registers both services in Laptop 1's Consul (`CONSUL_HOST=$LAPTOP1_IP`) advertising `SERVICE_ADDRESS=$LAPTOP2_IP`.
  - Traefik on Laptop 1 automatically discovers `reports` and `requests` from Consul and routes `/reports/*` and `/requests/*` to Laptop 2!

## Step-by-Step Commands

### 1. On Laptop 1
Find Laptop 1's LAN IP (`ipconfig` on Windows or `ip a` on Linux), then start the core services (stopping local `reports` and `requests` so Laptop 2 provides them):

```bash
docker compose up --build consul gateway postgres accounts vet
```

### 2. On Laptop 2
Set `LAPTOP1_IP` and `LAPTOP2_IP` and start the Laptop 2 Compose file:

```bash
export LAPTOP1_IP=192.168.1.10
export LAPTOP2_IP=192.168.1.20
docker compose -f infra/multi-laptop/docker-compose.laptop2.yml up --build
```

### 3. Verify Discovery & Failover
1. Open `http://<LAPTOP1_IP>:8500` — Consul shows all 4 services (`accounts`, `vet`, `reports`, `requests`) healthy across both laptops.
2. Open `http://<LAPTOP1_IP>:8000/reports/health` and `http://<LAPTOP1_IP>:8000/requests/health` — Traefik on Laptop 1 routes the request transparently to Laptop 2.
