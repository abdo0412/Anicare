# Multi-Laptop Run Guide (WAMS Multi-Server Deployment)

This setup runs the Anicar microservices pipeline across **two physical laptops** (or 2 VMs) connected to the same Wi-Fi/LAN network, sharing one **Consul** registry, one **RabbitMQ** broker, and one **Traefik** API Gateway.

## Architecture Across Two Laptops

- **Laptop 1 (`LAPTOP1_IP`, e.g. `192.168.1.10`)**:
  - Runs `consul` (`:8500`), `rabbitmq` (`:5672` / UI `:15672`), `gateway` (Traefik `:8000` / Dashboard `:8081`), `postgres_laptop1`, `accounts` (`:8001`), and `vet` (`:8002`).
- **Laptop 2 (`LAPTOP2_IP`, e.g. `192.168.1.20`)**:
  - Runs `reports` (`:8003`), `reports-worker`, `requests` (`:8004`), `requests-worker`, and `postgres_laptop2`.
  - Registers `reports` and `requests` in Laptop 1's Consul (`CONSUL_HOST=$LAPTOP1_IP`) advertising `SERVICE_ADDRESS=$LAPTOP2_IP`.
  - Connects both background workers (`reports-worker`, `requests-worker`) to Laptop 1's RabbitMQ broker (`RABBITMQ_HOST=$LAPTOP1_IP`).
  - Traefik on Laptop 1 automatically discovers `reports` and `requests` from Consul and routes `/reports/*` and `/requests/*` to Laptop 2.

## Step-by-Step Commands

### 1. On Laptop 1 (Core + Gateway + Broker + Vet + Accounts)
Find Laptop 1's LAN IP (`ipconfig` on Windows or `ip a` on Linux), then start Laptop 1:

```bash
export LAPTOP1_IP=192.168.1.10
docker compose -f infra/multi-laptop/docker-compose.laptop1.yml up --build -d
docker compose -f infra/multi-laptop/docker-compose.laptop1.yml exec vet python manage.py seed_demo
```

### 2. On Laptop 2 (Reports + Requests + RabbitMQ Workers)
Set `LAPTOP1_IP` and `LAPTOP2_IP` and start Laptop 2:

```bash
export LAPTOP1_IP=192.168.1.10
export LAPTOP2_IP=192.168.1.20
docker compose -f infra/multi-laptop/docker-compose.laptop2.yml up --build -d
```

### 3. Verify Discovery, Routing & Asynchronous RabbitMQ Pipeline
Run the automated verification script from either machine:

```bash
python infra/verify_pipeline.py --host 192.168.1.10
```

Or inspect live dashboards:
- **AniCare Web App (Traefik Gateway)**: `http://<LAPTOP1_IP>:8000/`
- **Traefik Dashboard**: `http://<LAPTOP1_IP>:8081/dashboard/`
- **Consul Service Registry**: `http://<LAPTOP1_IP>:8500/`
- **RabbitMQ Management UI**: `http://<LAPTOP1_IP>:15672/` (`anicar` / `anicar_mq_2026`)
