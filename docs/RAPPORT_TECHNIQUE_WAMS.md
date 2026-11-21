# Rapport Technique — Projet WAMS (ING4 – GL Semestre 7)
## AniCare : Pipeline Microservices Complet pour la Santé Animale et la Traçabilité Vaccinale en Algérie

| Champ | Détails |
| :--- | :--- |
| **Établissement** | UMBB — Faculté des Sciences, Département d'Informatique |
| **Formation / Module** | ING4 – Génie Logiciel (Semestre 7) · Matière : **WAMS** |
| **Encadrant** | Dr. YAHIATENE |
| **Chef de projet** | Bengriche Abdellah |
| **Équipe** | Bengriche Abdellah · Chablaoui Salim · Benterkia Ilyes · Zorgani Abdelmoumen · Osmani Chaima · Obahia Ayoub |
| **Dépôt Git** | `https://github.com/abdo0412/Anicar` |

---

## 1. Contexte, Problématique et Justification du Domaine

### 1.1 Contexte et problématique métier
En Algérie, le suivi sanitaire du cheptel (bovins, ovins, caprins, camelins) et les campagnes nationales de vaccination (fièvre aphteuse, brucellose, rage, clavelée) reposent encore largement sur des registres papier dispersés. Cela engendre :
- Une **perte de traçabilité** des animaux vaccinés et des rappels à venir ;
- Une **gestion difficile des stocks de vaccins** (lots expirés, rupture de doses, rapprochement manuel des flacons rendus pour le rapport officiel **FP6**) ;
- Un **manque de lien direct entre l'éleveur et le vétérinaire** pour planifier une visite sanitaire ou une vaccination à la ferme.

### 1.2 Utilisateurs cibles
1. **L'Éleveur (Farmer)** : gère son cheptel, réserve une visite vétérinaire en ligne (vaccination, contrôle ou urgence), consulte les notifications de rendez-vous et imprime son **Carnet Sanitaire Numérique** (PDF).
2. **Le Vétérinaire (Veterinarian)** : gère la file de rendez-vous de sa clinique, enregistre les vaccinations (avec déduction automatique des doses du lot et support hors ligne), gère les retours de flacons et génère le **Rapport Officiel FP6** en A4.
3. **L'Administrateur (Administrator)** : valide les demandes d'inscription (éleveurs, vétérinaires, cliniques), supervise les comptes, suit la couverture par wilaya et contrôle l'état temps réel des microservices et de la file RabbitMQ.

### 1.3 Contraintes fonctionnelles et techniques
- **Isolation des données par clinique** (*clinic scoping*) et validation administrative obligatoire avant activation d'un compte.
- **Idempotence des opérations de stock** (`OperationLog` + clé UUID de soumission) pour éviter tout double débit de doses.
- **Support bilingue** Anglais (LTR) et Arabe (RTL) + mode hors ligne sur le terrain.
- **Architecture Microservices distribuée** répondant à toutes les contraintes techniques du module WAMS (REST métier, Auth dédiée par tokens, UI/UX, RabbitMQ, Consul, Traefik, Déploiement multi-serveurs).

---

## 2. Architecture Microservices et Flux Principaux

```text
                       ┌─────────────────────────────┐
                       │     Client Navigateur       │
                       │  (Éleveur / Vétérinaire /   │
                       │        Administrateur)      │
                       └──────────────┬──────────────┘
                                      │ HTTP :8000
                                      ▼
                    ┌───────────────────────────────────┐
                    │   Traefik v3.1 (Reverse Proxy &   │◄──── Catalogue dynamique
                    │     Load Balancer · UI :8081)     │      ┌──────────────────┐
                    └───────┬─────────┬─────────┬───────┘      │ HashiCorp Consul │
                            │         │         │              │ Service Registry │
             /accounts/*    │  /vet/* │         │ /worker/*    │   UI (:8500)     │
                            ▼         ▼         ▼              └────────▲─────────┘
                 ┌────────────┐ ┌───────────┐ ┌────────────┐            │
                 │  Accounts  │ │    Vet    │ │   Worker   ├────────────┘
                 │  Service   │ │  Service  │ │ Asynchrone │  Auto-enregistrement
                 │  (Auth &   │ │ (API REST │ │ (Consumer  │  + Healthchecks /health
                 │   Tokens)  │ │  & UI/UX) │ │  RabbitMQ) │
                 └─────┬────┬─┘ └─┬──────┬──┘ └─────▲──────┘
                       │    │     │      │          │
              PostgreSQL    │     │   PostgreSQL    │ Consommation AMQP (:5672)
              db_accounts   │     │     db_vet      │
                            │     │                 │
                            ▼     ▼                 │
                    ┌───────────────────────────────┴───┐
                    │     RabbitMQ 3.13 (AMQP :5672     │
                    │     Management UI :15672)         │
                    │     Queue : `anicare.events`      │
                    └───────────────────────────────────┘
```

### 2.1 Correspondance avec les exigences techniques WAMS

| Exigence WAMS | Composant AniCare | Détails techniques |
| :--- | :--- | :--- |
| **2.1 Application REST métier** | `services/vet` (`registry/api.py`, `vaccination/views.py`) | Endpoints CRUD (`/api/registry/farmers/`, `/animals/`, `/campaigns/`, `/clinics/`) et métier (`/api/v1/batches/`, `/vaccinations/`, `/vial-returns/`, `/campaigns/<id>/report/`). |
| **2.2 Service d'authentification** | `services/accounts` | Service isolé avec sa propre base `db_accounts`, délivre des tokens signés (`POST /login`, `POST /register`, `GET /verify`, `POST /accounts/<id>/status`) avec rôles `ADMIN`, `VET`, `FARMER`. |
| **2.3 Application UI/UX** | `services/vet/vetpages` & `templates/` | Page d'accueil publique moderne, espaces Éleveur, Vétérinaire et Administrateur, bilingue EN/AR (RTL), HTMX et mode hors ligne. |
| **2.4 Communication asynchrone** | `rabbitmq` + `amqp_client.py` + `services/worker` | Publication asynchrone d'événements métier (`appointment.requested`, `appointment.scheduled`, `vaccination.recorded`, `account.registered`, `registration.reviewed`) dans la file durable `anicare.events`, consommés par le microservice `worker`. |
| **2.5 Service Registry / Discovery** | `consul` + `consul_client.py` | Chaque service (`accounts`, `vet`, `worker`) s'enregistre automatiquement au démarrage avec contrôle `/health` toutes les 10s et découverte dynamique (`/vet/call-accounts`). |
| **2.6 Reverse Proxy / Load Balancer** | `gateway` (Traefik v3.1) | Découverte automatique via `providers.consulcatalog`, routage par préfixe (`/accounts`, `/vet`, `/worker`) et équilibrage de charge round-robin sur plusieurs réplicas (`--scale`). |
| **2.7 Déploiement multi-serveurs** | `infra/multi-server/` | 4 fichiers Compose indépendants (`infra`, `accounts`, `vet`, `worker`) déployables sur 4 machines/VMs distinctes via `.env`. |

### 2.2 Flux principaux (Section 3.1)
1. **Authentification** : L'utilisateur se connecte via l'UI → validation auprès du service `accounts` → émission d'un token signé contenant `user_id`, `role`, `status`, `clinic_id`.
2. **Validation API** : Les endpoints métier vérifient le token (`verify_accounts_token`) et appliquent le filtrage par clinique et rôle.
3. **Traitements asynchrones (RabbitMQ)** : Lorsqu'un éleveur réserve une visite, qu'un vétérinaire confirme ou enregistre une vaccination, ou qu'un admin valide une inscription, un événement JSON est publié dans la file `anicare.events`. Le service `worker` le consomme de manière asynchrone (notification clinique/éleveur, détection d'alerte stock faible < 20 doses, journal d'audit).
4. **Routage dynamique** : Consul maintient l'annuaire des instances saines et Traefik met à jour dynamiquement ses routes et son pool de load balancing sans redémarrage.

---

## 3. Guide de Déploiement Multi-Serveurs (Section 5)

### Étape 1 — Préparation des 4 serveurs (VMs ou PCs sur réseau local)
Installer Docker et Docker Compose sur chaque machine et copier `infra/multi-server/.env.example` vers `infra/multi-server/.env` en renseignant les adresses IP réelles :
```ini
NODE_INFRA_IP=192.168.1.10     # Serveur 1 : Consul + Traefik + RabbitMQ
NODE_ACCOUNTS_IP=192.168.1.11  # Serveur 2 : Accounts + db_accounts
NODE_VET_IP=192.168.1.12       # Serveur 3 : Vet + db_vet
NODE_WORKER_IP=192.168.1.13    # Serveur 4 : Worker asynchrone
```

### Étape 2 — Démarrage du Broker (RabbitMQ), Registry (Consul) et Reverse Proxy (Traefik) sur le Serveur 1
```bash
cd infra/multi-server
docker compose --env-file .env -f docker-compose.infra.yml up -d
```
- Consul UI : `http://<NODE_INFRA_IP>:8500`
- RabbitMQ UI : `http://<NODE_INFRA_IP>:15672` (`anicare` / `anicare_mq`)
- Traefik Dashboard : `http://<NODE_INFRA_IP>:8081`

### Étape 3 — Déploiement des microservices sur les Serveurs 2, 3 et 4
- **Serveur 2 (Auth)** :
  ```bash
  docker compose --env-file .env -f docker-compose.accounts.yml up --build -d
  ```
- **Serveur 3 (API Métier & UI)** :
  ```bash
  docker compose --env-file .env -f docker-compose.vet.yml up --build -d
  docker compose --env-file .env -f docker-compose.vet.yml exec vet python manage.py seed_demo
  ```
- **Serveur 4 (Worker Asynchrone)** :
  ```bash
  docker compose --env-file .env -f docker-compose.worker.yml up --build -d
  ```

### Étape 4 — Démonstration du Load Balancing (Traefik)
En environnement mono-hôte ou multi-instances, lancer plusieurs réplicas de `accounts` et `vet` :
```bash
docker compose up --build -d --scale accounts=2 --scale vet=2
```
Des appels répétés sur `GET http://localhost:8000/accounts/whoami` retournent alternativement les identifiants de conteneurs distincts, prouvant la répartition de charge par Traefik via Consul.

### Étape 5 — Tests automatisés et preuve du pipeline asynchrone
1. **Script de vérification bout-en-bout** :
   ```powershell
   .\infra\verify_pipeline.ps1 -GatewayUrl "http://<NODE_INFRA_IP>:8000" -ConsulUrl "http://<NODE_INFRA_IP>:8500" -RabbitUrl "http://<NODE_INFRA_IP>:15672"
   ```
2. **Test depuis l'interface Administrateur** : Ouvrir `/admin-portal/status/` et cliquer sur **« Tester le flux asynchrone (RabbitMQ) »** pour publier un événement dans `anicare.events` et observer sa prise en charge.
3. **Suite de tests unitaires et d'intégration** :
   - `services/vet` : `python manage.py test` (65+ tests)
   - `services/accounts` : `python manage.py test` (5 tests)
   - `services/worker` : `python tests.py` (2 tests)
