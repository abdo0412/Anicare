# 🌐 Anicar — Multi-Server Deployment Kit (Phase 2)

This guide explains how to deploy **Anicar** across **multiple physical machines, VMs, or laptops** on a local network (LAN / Wi-Fi) or private cloud VPC, using **HashiCorp Consul** for dynamic cross-server service discovery, **Traefik v3** as the single API Gateway & load balancer, and **RabbitMQ** for asynchronous cross-server messaging.

All multi-server deployment files live in [`infra/multi-server/`](../infra/multi-server/).

---

## 1. Multi-Server Topology

### Recommended 4-Server Production / Lab Layout

```
                        ┌─────────────────────────────┐
                        │   Client Browser / Mobile   │
                        └──────────────┬──────────────┘
                                       │ http://192.168.1.10:8000
                                       ▼
          ┌──────────────────────────────────────────────────────────┐
          │         SERVER 1 — CORE INFRASTRUCTURE (192.168.1.10)    │
          │  • Traefik API Gateway  (:8000 public, :8081 dashboard)  │
          │  • HashiCorp Consul     (:8500 HTTP/UI)                  │
          │  • RabbitMQ Broker      (:5672 AMQP, :15672 UI)          │
          └───────┬────────────────────┬─────────────────────┬───────┘
                  │ /accounts/*        │ /vet/*              │ /worker/*
                  │ (Consul + AMQP)    │ (Consul + AMQP)     │ (Consul + AMQP)
                  ▼                    ▼                     ▼
     ┌─────────────────────┐ ┌─────────────────────┐ ┌─────────────────────┐
     │ SERVER 2: ACCOUNTS  │ │ SERVER 3: VET & UI  │ │ SERVER 4: WORKER    │
     │ 192.168.1.11:8001   │ │ 192.168.1.12:8002   │ │ 192.168.1.13:8003   │
     │ ┌─────────────────┐ │ │ ┌─────────────────┐ │ │ ┌─────────────────┐ │
     │ │ accounts (WSGI) │ │ │ │ vet (Django UI) │ │ │ │ worker (AMQP    │ │
     │ │ db_accounts(PG) │ │ │ │ db_vet (PG 16)  │ │ │ │ consumer + API) │ │
     │ └─────────────────┘ │ │ └─────────────────┘ │ │ └─────────────────┘ │
     └─────────────────────┘ └─────────────────────┘ └─────────────────────┘
```

### Compact 2-Laptop Defense Layout (Same Wi-Fi / Hotspot)

Because each service uses a distinct default port (`8000/8081/8500/5672/15672`, `8001`, `8002`, `8003`), you can also split the stack across **2 laptops**:
- **Laptop A (`192.168.1.10`)**: Run `core` + `accounts` + `worker`
- **Laptop B (`192.168.1.12`)**: Run `vet` (pointing `CORE_IP=192.168.1.10` and `NODE_IP=192.168.1.12`)

---

## 2. Required Firewall Ports

Ensure machines can reach each other on the LAN (`ping <CORE_IP>`):

| Server | Role | Inbound Ports | Purpose |
| :--- | :--- | :--- | :--- |
| **Server 1** | `core` | `8000/tcp`, `8081/tcp` | Traefik API Gateway & Dashboard |
| **Server 1** | `core` | `8500/tcp`, `8300/tcp`, `8301/tcp+udp` | Consul Service Registry & Health Checks |
| **Server 1** | `core` | `5672/tcp`, `15672/tcp` | RabbitMQ AMQP Broker & Management UI |
| **Server 2** | `accounts` | `8001/tcp` | Accounts HTTP API (called by Traefik, Consul, Vet) |
| **Server 3** | `vet` | `8002/tcp` | Vet Web UI & API (called by Traefik & Consul) |
| **Server 4** | `worker` | `8003/tcp` | Worker HTTP status API (called by Traefik, Consul, Vet) |

> **Database Isolation:** `db_accounts` and `db_vet` stay **private inside their host's Docker network** (`5432` is never exposed on the LAN).

### Quick Firewall Commands

**Ubuntu / Debian (`ufw`):**
```bash
# On Server 1 (Core):
sudo ufw allow 8000,8081,8500,8300,8301,5672,15672/tcp
sudo ufw allow 8301/udp

# On Server 2 (Accounts):
sudo ufw allow 8001/tcp

# On Server 3 (Vet):
sudo ufw allow 8002/tcp

# On Server 4 (Worker):
sudo ufw allow 8003/tcp
```

**Windows (PowerShell as Administrator):**
```powershell
# On Server 1 (Core):
New-NetFirewallRule -DisplayName "Anicar Core" -Direction Inbound -Protocol TCP -LocalPort 8000,8081,8500,8300,8301,5672,15672 -Action Allow

# On Service Nodes (pick the matching port: 8001, 8002, or 8003):
New-NetFirewallRule -DisplayName "Anicar Service Node" -Direction Inbound -Protocol TCP -LocalPort 8001,8002,8003 -Action Allow
```

---

## 3. Step-by-Step Deployment

Clone the repository on each server and enter `infra/multi-server/`:

```bash
git clone https://github.com/abdo0412/Anicar.git
cd Anicar/infra/multi-server
cp .env.example .env
```

### Step 1 — Start Server 1 (`core`: Consul + Traefik + RabbitMQ)

Edit `.env` on **Server 1**:
```ini
CORE_IP=192.168.1.10
NODE_IP=192.168.1.10
NODE_NAME=server-core
```

Launch:
```bash
# Linux / macOS:
./start-node.sh core

# Windows PowerShell:
.\start-node.ps1 -Role core
```

Verify Consul UI at `http://192.168.1.10:8500`, Traefik Dashboard at `http://192.168.1.10:8081`, and RabbitMQ UI at `http://192.168.1.10:15672`.

---

### Step 2 — Start Server 2 (`accounts` + `db_accounts`)

Edit `.env` on **Server 2**:
```ini
CORE_IP=192.168.1.10
NODE_IP=192.168.1.11
NODE_NAME=server-accounts
ACCOUNTS_PORT=8001
SECRET_KEY=anicar-shared-microservice-signing-key
```

Launch:
```bash
./start-node.sh accounts
# or on Windows: .\start-node.ps1 -Role accounts
```

Within ~10 seconds, `accounts` appears **green (passing)** in Consul (`http://192.168.1.10:8500`) with endpoint `192.168.1.11:8001`.

---

### Step 3 — Start Server 3 (`vet` + `db_vet`)

Edit `.env` on **Server 3**:
```ini
CORE_IP=192.168.1.10
NODE_IP=192.168.1.12
NODE_NAME=server-vet-1
VET_PORT=8002
SECRET_KEY=anicar-shared-microservice-signing-key
CSRF_TRUSTED_ORIGINS=http://192.168.1.10:8000,http://192.168.1.12:8002
```

Launch and seed demo data:
```bash
./start-node.sh vet
./start-node.sh vet --seed
# or on Windows:
# .\start-node.ps1 -Role vet
# .\start-node.ps1 -Role vet -Action seed
```

---

### Step 4 — Start Server 4 (`worker`)

Edit `.env` on **Server 4**:
```ini
CORE_IP=192.168.1.10
NODE_IP=192.168.1.13
NODE_NAME=server-worker
WORKER_PORT=8003
```

Launch:
```bash
./start-node.sh worker
# or on Windows: .\start-node.ps1 -Role worker
```

---

## 4. Automated End-to-End Cluster Verification

From **any machine** on the network (with Python 3 installed — no extra packages required), run:

```bash
python infra/multi-server/verify_cluster.py --core-ip 192.168.1.10
```

This verifies:
1. Consul leader election and healthy registrations for `accounts`, `vet`, and `worker` with their LAN IPs.
2. Traefik API Gateway routing to `/accounts/health`, `/vet/health`, and `/worker/health`.
3. Live cross-server service discovery (`GET http://192.168.1.10:8000/vet/call-accounts` -> `vet` on Server 3 discovers and calls `accounts` on Server 2 via Consul on Server 1).
4. Load-balancing & node identity via `/vet/whoami` and `/accounts/whoami`.
5. RabbitMQ Management API health and live async event dispatch to `worker`.

You can also open **Administrator -> Platform Status (`/admin-portal/status/`)** in the Vet UI to see every registered node IP, replica badge (`×2`), Consul host, and live RabbitMQ event stream.

---

## 5. Horizontal Scaling & Load-Balancing Demo

To demonstrate live **Traefik round-robin load balancing** across multiple servers:

1. On a **second Vet server** (e.g., `192.168.1.14`), set:
   ```ini
   CORE_IP=192.168.1.10
   NODE_IP=192.168.1.14
   NODE_NAME=server-vet-2
   VET_PORT=8002
   ```
   and run `./start-node.sh vet`.
2. Consul automatically registers both `vet-192.168.1.12-8002` and `vet-192.168.1.14-8002`.
3. Probe through the gateway:
   ```bash
   python infra/multi-server/verify_cluster.py --core-ip 192.168.1.10 --lb-probes 6
   ```
   The `Gateway WhoAmI (vet, 6x)` check will show both `server-vet-1@192.168.1.12` and `server-vet-2@192.168.1.14` responding!

---

## 6. Troubleshooting

| Symptom | Cause & Fix |
| :--- | :--- |
| Service shows **red (critical)** in Consul UI | Consul on Server 1 cannot reach `http://<NODE_IP>:<SERVICE_PORT>/health`. Check `NODE_IP` in `.env` (must be the server's LAN IP, not `127.0.0.1` or `localhost`) and open the firewall port. |
| `403 Forbidden (CSRF verification failed)` on login | Add the exact gateway URL (e.g. `http://192.168.1.10:8000`) to `CSRF_TRUSTED_ORIGINS` in the Vet node's `.env` and restart `vet`. |
| `accounts` / `vet` token verification fails | Ensure `SECRET_KEY` is identical in `.env` on both the Accounts and Vet servers. |
| Worker shows `broker_connected: false` | Verify `RABBITMQ_HOST` (`CORE_IP`), `RABBITMQ_USER`, and `RABBITMQ_PASSWORD` match Server 1 and port `5672/tcp` is open. |
