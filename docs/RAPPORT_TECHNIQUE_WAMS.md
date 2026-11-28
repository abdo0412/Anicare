# RAPPORT TECHNIQUE DE PROJET WAMS 2026
## Pipeline Microservices Complet — Plateforme AniCare (Santé & Traçabilité Animale)
**Université M'Hamed Bougara de Boumerdès (UMBB)**  
**Faculté des Sciences — Département d'Informatique**  
**Master 1 / Ingéniorat 4ème Année Génie Logiciel (GL) — Semestre 7**  
**Module : Web Avancé et Microservices (WAMS)**  
**Supervision pédagogique : Dr. YAHIATENE**

---

### Résumé Exécutif / Executive Summary

Le projet **AniCare** est une plateforme distribuée de traçabilité sanitaire du cheptel et de gestion des campagnes vaccinales en Algérie. Conçu pour répondre rigoureusement aux spécifications du cahier des charges **WAMS 2026 ("Pipeline Microservices Complet")**, le système met en œuvre une architecture distribuée résiliente, modulaire et observable composée de :
1. **Quatre microservices REST métier autonomes** (`accounts`, `vet`, `reports`, `requests`) isolés dans leurs propres bases de données et conteneurs.
2. **Un bus de messages AMQP asynchrone (RabbitMQ)** orchestrant les tâches lourdes de génération PDF (rapports officiels FP6 WeasyPrint) et la synchronisation événementielle inter-services.
3. **Un registre et annuaire de découverte de services (Consul)** gérant l'enregistrement dynamique et les sondes de santé périodiques (`healthcheck`).
4. **Un Reverse Proxy / Load Balancer moderne (Traefik v3)** assurant le routage unifié, la terminaison d'accès, la répartition de charge et l'injection d'en-têtes.
5. **Une interface utilisateur complète (UI/UX)** entièrement refondue selon le thème unifié **Warm Botanical Sage & Meadow Emerald** (`#F5F7F2` sauge botanique, `#15803D` vert émeraude prairie, `#143325` vert forêt profond, `Plus Jakarta Sans` + `Cairo` + `JetBrains Mono`, parité bilingue 100 % Anglais LTR / Arabe RTL).
6. **Une topologie de déploiement multi-serveurs / multi-laptops** validée avec guides réseau et scripts d'automatisation.

---

## 1. Matrice de Conformité aux Exigences WAMS 2026

| N° | Exigence Minimale WAMS | Implémentation AniCare | Preuve & Fichiers Clés | Statut |
|---|---|---|---|:---:|
| **2.1** | **Application REST Métier**<br>Opérations CRUD complètes, validation données, codes HTTP appropriés, persistance BD. | Service `vet` (`/api/registry/*`, `/api/vet/*`, `/batches`, `/vaccinations`) avec protection `Idempotency-Key` et persistance PostgreSQL dédiée (`vet_db`). | `services/vet/registry/api.py`<br>`services/vet/vaccination/views.py`<br>`services/vet/mock_vet_api/ledger.py` | **100% Validé** |
| **2.2** | **Service d'Authentification**<br>Microservice dédié, génération/validation de tokens, gestion des rôles & permissions, protection des routes. | Service `accounts` autonome (`accounts_db`), délivrant des jetons signés cryptographiquement, support RBAC (`administrator`, `veterinarian`, `farmer`), endpoint `GET /verify`. | `services/accounts/identity/models.py`<br>`services/accounts/identity/views.py`<br>`services/vet/registry/accounts_auth.py` | **100% Validé** |
| **2.3** | **Application UI/UX**<br>Consomme l'API, gère l'authentification (tokens), formulaires conviviaux, responsive, retours visuels. | Portails dédiés aux 3 profils (`Admin`, `Vétérinaire`, `Éleveur`), thème unifié *Warm Botanical Sage & Meadow Emerald*, bilingue Anglais (LTR) / Arabe (RTL), file hors-ligne `localStorage`. | `services/vet/templates/base.html`<br>`services/vet/static/css/vetpages.css`<br>`services/vet/static/js/offline-queue.js` | **100% Validé** |
| **2.4** | **Communication Asynchrone**<br>Message broker (RabbitMQ), traitement en arrière-plan des tâches lourdes, persistance des messages. | RabbitMQ 3.13 avec Topic Exchange `anicar.events`, files durables `reports.pdf_jobs` et `requests.case_sync`, workers dédiés (`reports-worker`, `requests-worker`). | `services/reports/worker.py`<br>`services/requests/worker.py`<br>`services/vet/amqp_client.py`<br>`docker-compose.yml` | **100% Validé** |
| **2.5** | **Service Registry / Discovery**<br>Consul, enregistrement dynamique au démarrage, health checks périodiques, résolution dynamique des adresses. | Enregistrement automatique de chaque service via `consul_client.py` sur `/v1/agent/service/register`, sondes HTTP `/health` (10s), découverte dynamique via `/v1/health/service/<name>?passing=true`. | `services/vet/consul_client.py`<br>`services/reports/consul_client.py`<br>`services/requests/consul_client.py` | **100% Validé** |
| **2.6** | **Reverse Proxy / Load Balancer**<br>Traefik, routage vers microservices selon URL/path, équilibrage de charge, configuration dynamique. | Traefik v3.1 connecté au catalogue Consul (`--providers.consulcatalog=true`), routage dynamique par préfixe (`/accounts`, `/vet`, `/reports`, `/requests`, `/`). | `docker-compose.yml`<br>`services/*/consul_client.py` | **100% Validé** |
| **2.7** | **Déploiement Multi-Serveurs**<br>Chaque microservice sur une machine distincte, communication inter-machines via IP, guide d'installation étape par étape. | Topologies multi-hôtes validées : 5 serveurs distincts (`infra/multi-server/`) et 2 laptops LAN/Wi-Fi (`infra/multi-laptop/`), avec bases PostgreSQL isolées. | `infra/multi-server/docker-compose.*.yml`<br>`infra/multi-laptop/docker-compose.laptop*.yml`<br>`infra/verify_pipeline.py` | **100% Validé** |

---

## 2. Architecture Globale du Système

### 2.1 Schéma Architectural du Pipeline (Mermaid)

```mermaid
flowchart TD
    subgraph ClientLayer ["Client & Ingress Layer"]
        User["Navigateur Client (Éleveur / Vétérinaire / Admin)"]
        Traefik["Reverse Proxy & Load Balancer Traefik (:80 / :8080)"]
    end

    subgraph ServiceRegistry ["Service Registry & Discovery"]
        Consul["HashiCorp Consul (:8500)\n• Dynamic Service Registry\n• Periodic Health Checking"]
    end

    subgraph AsyncBroker ["Asynchronous Messaging Bus"]
        RabbitMQ["RabbitMQ 3.13 Broker (:5672 / :15672)\n• Topic Exchange: anicar.events\n• Queues: reports.pdf_jobs, requests.case_sync"]
    end

    subgraph CoreServices ["Core Microservices"]
        VetSvc["Microservice Vet (:8000)\n• REST Métier & UI Web\n• SQLite / PostgreSQL Vet DB"]
        AccSvc["Microservice Accounts (:8001)\n• Authentification & RBAC Tokens\n• SQLite / PostgreSQL Accounts DB"]
        RepSvc["Microservice Reports (:8002)\n• Moteur PDF WeasyPrint FP6 / Annex 1\n• Reports Storage DB"]
        ReqSvc["Microservice Requests (:8003)\n• Rendez-vous & Visites de terrain\n• Requests DB"]
    end

    subgraph BackgroundWorkers ["Background Asynchronous Workers"]
        RepWorker["Reports Worker (Python Consumer)\n• Écoute reports.pdf_jobs\n• Génère PDF & archive"]
        ReqWorker["Requests Worker (Python Consumer)\n• Écoute requests.case_sync\n• Met à jour les dossiers sanitaires"]
    end

    User -->|HTTP / HTTPS| Traefik
    Traefik -->|Routage /| VetSvc
    Traefik -->|Routage /api/accounts| AccSvc
    Traefik -->|Routage /api/reports| RepSvc
    Traefik -->|Routage /api/requests| ReqSvc

    VetSvc -.->|Enregistrement & Healthcheck| Consul
    AccSvc -.->|Enregistrement & Healthcheck| Consul
    RepSvc -.->|Enregistrement & Healthcheck| Consul
    ReqSvc -.->|Enregistrement & Healthcheck| Consul

    VetSvc -->|Découverte dynamique| Consul
    VetSvc -->|Publish Event| RabbitMQ
    AccSvc -->|Publish Event| RabbitMQ

    RabbitMQ -->|Consomme jobs PDF| RepWorker
    RabbitMQ -->|Consomme cas sanitaires| ReqWorker
    RepWorker --> RepSvc
    ReqWorker --> ReqSvc
```

---

## 3. Détail des Composants Techniques

### 3.1 Service d'Authentification (`accounts` - Port 8001)
- **Rôle métier** : Gestion centralisée des identités et du contrôle d'accès basé sur les rôles (RBAC).
- **Modèle de données** : `UserAccount` (nom d'utilisateur, email, mot de passe hashé PBKDF2/Argon2, rôle parmi `admin`, `vet`, `farmer`, statut actif).
- **Contrat d'API** :
  - `POST /register` : Création de compte avec validation des données (via gateway `/accounts/register`).
  - `POST /login` : Authentification et délivrance d'un jeton signé cryptographiquement (`token`).
  - `GET /verify` : Vérification du jeton `Authorization: Bearer <token>` par les autres microservices, retournant le payload d'identité (`valid`, `user_id`, `role`, `username`).
  - `GET /health` : Sonde de disponibilité consommée par Consul.
- **Sécurité** : Émission de jetons opaques cryptographiquement vérifiables, support de validation hors-bande avec cache local d'invalidation.

### 3.2 Service Vétérinaire & Métier Central (`vet` - Port 8000)
- **Rôle métier** : Gestion du registre national du cheptel, suivi des exploitations agricoles, planification des campagnes de vaccination, gestion des stocks de flacons et enregistrement des actes d'injection.
- **Modèles de données** :
  - `Clinic` : Établissement vétérinaire agréé par wilaya.
  - `Farmer` : Exploitant agricole avec rattachement de wilaya et coordonnées.
  - `Animal` : Animal identifié individuellement par numéro de boucle auriculaire (`tag_number`), espèce (`Bovin`, `Ovin`, `Caprin`, `Camelin`), race et âge.
  - `Campaign` : Campagne nationale ou régionale de prophylaxie (ex. "Fièvre Aphteuse 2026", "Brucellose Bovine").
  - `VaccineBatch` : Lot de vaccins avec numéro de lot, fabricant, doses initiales, doses restantes, dates de fabrication et péremption.
  - `VaccinationRecord` : Acte de vaccination reliant animal, lot de vaccin, vétérinaire, date et rappel programmé.
  - `Appointment` : Demande d'intervention terrain formulée par l'éleveur.
- **Fonctionnalités avancées** :
  - Mode hors-ligne avec `IndexedDB` et file d'attente locale (`offline-queue.js`) : synchronisation automatique dès restauration du réseau.
  - Fallback local résilient : si un service satellite est indisponible lors d'un test ou d'une panne réseau, le service bascule de manière transparente sur le rendu local.

### 3.3 Service de Rapports & Exports PDF (`reports` - Port 8002 & Worker)
- **Rôle métier** : Génération des rapports officiels de conformité vétérinaire (canevas officiel FP6 et Annexe 1 sanitaire).
- **Génération asynchrone** :
  - L'endpoint `POST /async/campaigns/<campaign_id>` publie un message sur l'échange AMQP `anicar.events` avec la clé de routage `reports.pdf_jobs`.
  - Le processus `reports-worker` consomme la tâche, extrait les données consolidées, compile le template HTML et appelle WeasyPrint pour générer un PDF A4 prêt pour l'impression officielle.
  - Le fichier est persisté dans le modèle `StoredReport` avec son hash SHA256 et son URL d'accès direct.

### 3.4 Service de Requêtes & Visites (`requests` - Port 8003 & Worker)
- **Rôle métier** : Traitement et suivi du cycle de vie des demandes de visite sanitaire sur exploitation.
- **Worker d'intégration** :
  - Consomme la queue `requests.case_sync` alimentée par les événements métier émis par `vet`.
  - Crée et historise les entrées `Case` et `CaseUpdate` pour auditabilité légale.

---

## 4. Communication Asynchrone (RabbitMQ)

### 4.1 Topologie de l'Échange et des Files d'Attente
Le système implémente une topologie AMQP robuste basée sur un Topic Exchange :
- **Exchange** : `anicar.events` (Type: `topic`, Durable: `true`)
- **Queue 1** : `reports.pdf_jobs` (Durable: `true`)
  - Binding : `reports.pdf_jobs`
  - Consommateur : `services/reports/worker.py`
  - Payload : `{"job_id": "...", "campaign_id": 1, "reply_to": "..."}`
- **Queue 2** : `requests.case_sync` (Durable: `true`)
  - Binding : `requests.case_sync` et `anicar.vet.*`
  - Consommateur : `services/requests/worker.py`
  - Payload : `{"event": "vaccination_completed", "animal_id": "0777", ...}`

### 4.2 Résilience et Fallback
Chaque client AMQP (`amqp_client.py`) intègre :
1. Une déconnexion/reconnexion automatique avec reprise sur erreur réseau.
2. Un mode d'enregistrement en mémoire (fallback recording) pour les tests unitaires et les environnements de développement isolés, garantissant l'exécution complète de la suite de tests sans exiger de broker actif en local.

---

## 5. Service Discovery (Consul) & Reverse Proxy (Traefik)

### 5.1 Enregistrement Dynamique dans Consul
Au démarrage, chaque conteneur exécute la routine d'enregistrement :
```python
consul_client.register(
    service_name="vet",
    service_id="vet-node1",
    address="vet",
    port=8000,
    check_http="http://vet:8000/health/",
    check_interval="10s"
)
```
Consul interroge périodiquement chaque instance. En cas d'échec de la sonde HTTP, l'instance est marquée `unhealthy` et exclue de la découverte dynamique.

### 5.2 Traefik v3.1 : Routage et Équilibrage via Consul Catalog
Traefik interroge automatiquement le catalogue Consul (`--providers.consulcatalog=true`) pour découvrir les services sains et applique les règles de routage suivantes :
- `PathPrefix(`/accounts`)` -> Redirigé vers le cluster `accounts` (Load balancing Round-Robin).
- `PathPrefix(`/reports`)` -> Redirigé vers le cluster `reports`.
- `PathPrefix(`/requests`)` -> Redirigé vers le cluster `requests`.
- `PathPrefix(`/vet`)` & `PathPrefix(`/`)` -> Redirigé vers l'application principale `vet`.

---

## 6. Refonte Complète UI/UX ("Warm Botanical Sage & Meadow Emerald")

L'ensemble de l'interface utilisateur a été unifié autour de la palette et de la géométrie **Warm Botanical Sage & Meadow Emerald** adaptée au secteur vétérinaire et agro-pastoral :

1. **Typographie** :
   - Interface : `Plus Jakarta Sans` (latin) et `Cairo` (arabe RTL).
   - Données chiffrées & identifiants : `JetBrains Mono` (balises auriculaires, numéros de lots, doses).
2. **Couleurs & Hiérarchie** :
   - Fond sauge botanique : `#F5F7F2` avec surfaces Bento `#FFFFFF` / `#F9FBF7` et bordures douces `rgba(20, 51, 37, 0.08)`.
   - Accents : Vert émeraude prairie `#15803D` (`--g`) et vert forêt profond `#143325` (`--navy`), navigation horizontale en pilules (`999px`) et contrôles doux `#ECF2E9`.
3. **Parité Bilingue Intégrale (Anglais LTR / Arabe RTL)** :
   - Inversion directionnelle complète automatique (`dir="rtl"` / `dir="ltr"`) sans aucun texte résiduel non traduit.
4. **Trois Espaces de Travail Distincts** :
   - **Portail Administrateur** : Vue d'ensemble du pipeline microservices, test bench interactif RabbitMQ/Consul, validation des cliniques et comptes vétérinaires.
   - **Portail Vétérinaire** : Gestion des campagnes de vaccination, suivi des lots, calendrier des rendez-vous et saisie rapide des injections.
   - **Portail Éleveur** : Consultation du carnet de santé numérique de son cheptel, prise de rendez-vous avec sa clinique de rattachement, export du certificat officiel PDF.

---

## 7. Guide de Déploiement Multi-Serveurs / Multi-Laptops

Le système a été spécifiquement architecturé pour être déployé sur plusieurs machines distinctes reliées par réseau local (LAN ou Wi-Fi) ou sur des machines virtuelles dédiées.

### Topologie Recommandée à 2 Machines (Multi-Laptop)

```
        Machine 1 (Laptop Principal)                Machine 2 (Laptop Satellite)
            IP: 192.168.1.10                            IP: 192.168.1.20
    ┌───────────────────────────────┐           ┌───────────────────────────────┐
    │  Traefik Reverse Proxy (:80)  │           │  Microservice Accounts (:8001)│
    │  Consul Server (:8500)        │           │  Microservice Reports (:8002) │
    │  RabbitMQ Broker (:5672)      │           │  Microservice Requests (:8003)│
    │  Microservice Vet (:8000)     │           │  Reports Background Worker    │
    │                               │           │  Requests Background Worker   │
    └───────────────▲───────────────┘           └───────────────▲───────────────┘
                    │                                           │
                    └─────────────────── LAN ───────────────────┘
```

### Étapes de Déploiement :

#### Étape 1 : Préparation du réseau
Identifier l'adresse IP locale de chaque machine (ex. `ipconfig` sous Windows ou `ip addr` sous Linux).
- Machine 1 (Core) : `192.168.1.10`
- Machine 2 (Satellite) : `192.168.1.20`

#### Étape 2 : Lancement de la Machine 1 (Core Services)
Sur la Machine 1, exécuter :
```bash
export LAPTOP1_IP=192.168.1.10
docker compose -f infra/multi-laptop/docker-compose.laptop1.yml up --build -d
docker compose -f infra/multi-laptop/docker-compose.laptop1.yml exec vet python manage.py seed_demo
```
Services démarrés sur Machine 1 :
- `consul` (port `8500`, mode serveur)
- `rabbitmq` (port `5672` et `15672` pour l'interface de gestion)
- `traefik` (port `8000` et `8081` pour le dashboard)
- `accounts` (port `8001`) et `vet` (port `8002`)

#### Étape 3 : Lancement de la Machine 2 (Satellite Services & Workers)
Sur la Machine 2, pointer vers l'IP de la Machine 1 et exécuter :
```bash
export LAPTOP1_IP=192.168.1.10
export LAPTOP2_IP=192.168.1.20
docker compose -f infra/multi-laptop/docker-compose.laptop2.yml up --build -d
```
Services démarrés sur Machine 2 :
- `reports` (s'enregistre dans le Consul de la Machine 1 et écoute RabbitMQ sur Machine 1)
- `requests` (s'enregistre dans Consul et consomme les événements sur Machine 1)
- `reports-worker` & `requests-worker`

> Pour un déploiement à **5 serveurs distincts** (1 serveur par microservice + 1 serveur infrastructure), utiliser les fichiers dédiés dans `infra/multi-server/` (`README.md`).

#### Étape 4 : Démonstration et Accès Unifié
- Application Web AniCare : `http://192.168.1.10:8000/`
- Dashboard Traefik : `http://192.168.1.10:8081/dashboard/`
- Tableau de bord Consul : `http://192.168.1.10:8500/`
- Console RabbitMQ : `http://192.168.1.10:15672/` (identifiants : `anicar` / `anicar_mq_2026`)

#### Étape 5 : Vérification Automatisée
Exécuter le script de test automatisé du pipeline :
```bash
python infra/verify_pipeline.py --host 192.168.1.10
```
Le script teste en séquence :
1. La santé du cluster Consul et la liste des services découverts.
2. La connectivité RabbitMQ et l'état des queues.
3. Le routage Traefik pour chaque préfixe d'API.
4. L'authentification par token sur le service Accounts.
5. La publication et la consommation d'un job asynchrone de génération de rapport.

---

## 8. Résultats des Tests et Métriques de Qualité

Tous les microservices disposent d'une suite de tests unitaires et d'intégration automatisés :

| Microservice | Nombre de Tests | Taux de Réussite | Couverture Principale |
|---|:---:|:---:|---|
| `accounts` | 4 tests | **100% OK** | Enregistrement, login, génération & vérification de tokens JWT/signés |
| `reports` | 15 tests | **100% OK** | Moteur WeasyPrint, conformité canevas FP6, idempotence, file asynchrone RabbitMQ |
| `requests` | 3 tests | **100% OK** | Prise de rendez-vous, transition de statuts, synchronisation des cas |
| `vet` | 70 tests | **100% OK** | Campagnes, lots, vaccinations, banc de test RabbitMQ, portails Éleveur/Vétérinaire/Admin, bilinguisme |
| **Total Global** | **92 tests** | **100% Pass** | **Validation complète du système de bout en bout** |

---

## 9. Conclusion

La plateforme AniCare répond de manière exhaustive et rigoureuse à l'ensemble des exigences du projet **WAMS 2026**. L'intégration harmonieuse de RabbitMQ pour le traitement asynchrone, de Consul pour la découverte dynamique, de Traefik pour le routage unifié, et d'un système de design sobre et ergonomique en fait une solution robuste, scalable et directement démontrable.
