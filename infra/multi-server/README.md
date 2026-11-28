# Guide de Déploiement Multi-Serveurs (5 Étapes WAMS)

Ce dossier permet de déployer chaque microservice **Anicar** sur un serveur ou une machine virtuelle distincte (Exigence WAMS 2.7), avec découverte dynamique **Consul**, bus asynchrone **RabbitMQ** et passerelle **Traefik**.

## Topologie des 5 Serveurs

| Serveur | Rôle | Fichier Compose | Ports exposés |
| :--- | :--- | :--- | :--- |
| **Serveur 1 (`INFRA_IP`)** | Consul + RabbitMQ + Traefik | `docker-compose.infra.yml` | `8000` (Gateway), `8081` (Traefik UI), `8500` (Consul), `5672`/`15672` (RabbitMQ) |
| **Serveur 2 (`ACCOUNTS_IP`)** | Microservice `accounts` + `accounts_db` | `docker-compose.accounts.yml` | `8001` |
| **Serveur 3 (`VET_IP`)** | Microservice `vet` (UI + REST) + `vet_db` | `docker-compose.vet.yml` | `8002` |
| **Serveur 4 (`REPORTS_IP`)** | Microservice `reports` + `reports-worker` + `reports_db` | `docker-compose.reports.yml` | `8003` |
| **Serveur 5 (`REQUESTS_IP`)** | Microservice `requests` + `requests-worker` + `requests_db` | `docker-compose.requests.yml` | `8004` |

## Les 5 Étapes de Déploiement

### Étape 1 : Préparation des serveurs
Sur chaque serveur, cloner le dépôt et copier `.env.example` en `.env` avec les adresses IP réelles du réseau :
```bash
cp infra/multi-server/.env.example infra/multi-server/.env
```

### Étape 2 : Démarrage du broker (RabbitMQ) + registry (Consul) + reverse proxy (Traefik)
Sur le **Serveur 1 (`INFRA_IP`)** :
```bash
docker compose --env-file infra/multi-server/.env -f infra/multi-server/docker-compose.infra.yml up -d
```

### Étape 3 : Déploiement des microservices sur leurs serveurs respectifs
- **Serveur 2 (`ACCOUNTS_IP`)** :
  ```bash
  docker compose --env-file infra/multi-server/.env -f infra/multi-server/docker-compose.accounts.yml up --build -d
  ```
- **Serveur 3 (`VET_IP`)** :
  ```bash
  docker compose --env-file infra/multi-server/.env -f infra/multi-server/docker-compose.vet.yml up --build -d
  docker compose --env-file infra/multi-server/.env -f infra/multi-server/docker-compose.vet.yml exec vet python manage.py seed_demo
  ```
- **Serveur 4 (`REPORTS_IP`)** :
  ```bash
  docker compose --env-file infra/multi-server/.env -f infra/multi-server/docker-compose.reports.yml up --build -d
  ```
- **Serveur 5 (`REQUESTS_IP`)** :
  ```bash
  docker compose --env-file infra/multi-server/.env -f infra/multi-server/docker-compose.requests.yml up --build -d
  ```

### Étape 4 : Vérification du reverse proxy (Traefik) et du registre (Consul)
- Consul UI : `http://<INFRA_IP>:8500/` (les 4 services apparaissent avec leurs IP distinctes et des sondes vertes).
- Traefik Dashboard : `http://<INFRA_IP>:8081/dashboard/` (routes `/accounts`, `/reports`, `/requests`, `/vet`, `/` découvertes automatiquement via Consul Catalog).
- Application AniCare : `http://<INFRA_IP>:8000/`.

### Étape 5 : Tests de la communication asynchrone (RabbitMQ)
Exécuter le script de preuve automatisé :
```bash
python infra/verify_pipeline.py --host <INFRA_IP>
```
Ou depuis le navigateur : se connecter en tant qu'administrateur (`admin` / `admin12345`), ouvrir `/admin-portal/status/` et utiliser le **Banc de Test RabbitMQ**.
