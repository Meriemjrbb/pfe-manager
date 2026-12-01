# PFE Manager

Plateforme web de gestion des projets de fin d'études (PFE) et de planification des soutenances : étudiants, projets, professeurs et disponibilités, planification avec détection des conflits, et assistant IA qui recommande un jury.

Le projet est entièrement conteneurisé (Docker Compose) et s'appuie sur une chaîne DevOps : Git/GitHub, Jenkins (CI/CD), Terraform et Vagrant (VM VirtualBox).

## Sommaire

1. [Fonctionnalités](#fonctionnalités)
2. [Architecture](#architecture)
3. [Structure du dépôt](#structure-du-dépôt)
4. [Prérequis](#prérequis)
5. [Configuration](#configuration)
6. [Exécution avec Docker Compose](#exécution-avec-docker-compose-recommandée)
7. [Développement local](#développement-local-sans-docker)
8. [API](#api)
9. [Service IA](#service-ia)
10. [Tests](#tests)
11. [Infrastructure (Terraform et VirtualBox)](#infrastructure-terraform-et-virtualbox)
12. [Pipeline Jenkins](#pipeline-jenkins)
13. [Organisation de l'équipe et workflow Git](#organisation-de-léquipe-et-workflow-git)
14. [Dépannage](#dépannage)

## Fonctionnalités

| Page | Contenu |
| --- | --- |
| Étudiants | création, modification, suppression |
| Projets PFE | gestion des projets, liés à un ou plusieurs étudiants |
| Professeurs | gestion des professeurs, de leurs compétences et de leurs disponibilités |
| Soutenances | planification avec jury, calendrier global, détection des conflits |
| Assistant IA | recommandation d'un jury pour un projet donné |

Règles appliquées lors de la planification d'une soutenance :

- l'heure de fin doit être postérieure à l'heure de début ;
- le jury comprend un président et au moins un examinateur ;
- chaque membre du jury doit être disponible sur tout le créneau ;
- une salle ne peut pas accueillir deux soutenances qui se chevauchent ;
- un professeur ne peut pas siéger dans deux soutenances qui se chevauchent.

Un conflit est renvoyé par l'API avec le code `409` et un corps `{"errors": [...]}`.

## Architecture

```mermaid
flowchart LR
    U[Navigateur] -->|HTTP :80| F[Frontend<br/>React + nginx]
    F -->|/api → :5000| B[Backend<br/>Flask, API REST]
    B -->|SQL :5432| D[(PostgreSQL<br/>volume pgdata)]
    B -->|HTTP :5001| A[Service IA<br/>Flask + LLM]
    A -.->|si LLM_API_KEY| G[API Gemini]
```

| Service | Technologie | Port interne | Rôle |
| --- | --- | --- | --- |
| `frontend` | React 19, Vite, nginx | 80 (publié sur l'hôte) | interface, redirige `/api` vers le backend |
| `backend` | Flask, SQLAlchemy, gunicorn | 5000 | API REST, règles métier, proxy vers le service IA |
| `ai-service` | Flask, gunicorn | 5001 | recommandation de jury (Gemini ou calcul de repli) |
| `db` | PostgreSQL 16 | 5432 | base de données, données dans le volume `pgdata` |

Seul le port 80 du frontend est exposé sur la machine hôte. Les autres services communiquent par le réseau interne de Docker Compose, en utilisant le nom du service (`backend`, `db`, `ai-service`).

## Structure du dépôt

```
pfe-manager/
├── backend/                  # API Flask
│   ├── app/
│   │   ├── __init__.py       # app factory, chargement automatique des modules
│   │   ├── config.py         # DATABASE_URL, AI_SERVICE_URL
│   │   ├── extensions.py     # SQLAlchemy
│   │   ├── crud.py           # CRUD générique
│   │   ├── models/           # project.py, professor.py, defense.py
│   │   └── routes/           # students, projects, professors, defenses, ai
│   ├── tests/test_api.py
│   ├── Dockerfile
│   └── requirements.txt
├── ai-service/               # service de recommandation de jury
│   ├── app.py
│   ├── tests/test_app.py
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/                 # interface React + Vite
│   ├── src/
│   │   ├── api.js            # client API (vrai backend ou mock)
│   │   ├── mock.js           # données statiques
│   │   ├── components/Crud.jsx
│   │   └── pages/            # une page par fichier
│   ├── Dockerfile
│   └── nginx.conf
├── terraform/                # VM VirtualBox (Terraform + Vagrant)
│   ├── main.tf, variables.tf, outputs.tf
│   ├── Vagrantfile
│   └── DEPLOYMENT.md         # détails du déploiement
├── docker-compose.yml
├── Jenkinsfile
├── .env.example
└── README.md
```

Chaque module backend (`app/models`, `app/routes`) et chaque page frontend (`src/pages`) tient dans un fichier et est découvert automatiquement : ajouter un fichier suffit, sans modifier un fichier existant. Les routes exportent `bp`, les pages exportent `meta` et un composant par défaut.

## Prérequis

Pour lancer l'application avec Docker :

- Docker Desktop (moteur démarré) avec Docker Compose v2
- Git

Pour le développement local, ajouter :

- Python 3.12 et pip
- Node.js 22 et npm

Pour l'infrastructure (VM, Jenkins) : voir [Infrastructure](#infrastructure-terraform-et-virtualbox).

## Configuration

Copier le fichier d'exemple, puis l'adapter :

```bash
cp .env.example .env
```

| Variable | Rôle | Valeur par défaut |
| --- | --- | --- |
| `POSTGRES_DB` | nom de la base | `pfe` |
| `POSTGRES_USER` | utilisateur PostgreSQL | `pfe` |
| `POSTGRES_PASSWORD` | mot de passe PostgreSQL | `change_me` (à changer) |
| `LLM_API_KEY` | clé API Gemini, facultative | vide : le service IA utilise son calcul de repli |
| `LLM_MODEL` | modèle utilisé par le service IA | `gemini-3.8-flash` |

Le fichier `.env` n'est jamais versionné (il est dans `.gitignore`). Ne commitez que `.env.example`, sans secret.

PostgreSQL ne lit `POSTGRES_USER`, `POSTGRES_PASSWORD` et `POSTGRES_DB` qu'à la création du volume. Si vous les modifiez ensuite, il faut recréer la base (voir [Dépannage](#dépannage)).

## Exécution avec Docker Compose (recommandée)

Depuis la racine du dépôt :

```bash
cp .env.example .env
docker compose up --build
```

Le premier démarrage télécharge les images et construit les trois services, ce qui peut prendre plusieurs minutes. Ensuite :

| Adresse | Contenu |
| --- | --- |
| http://localhost | application |
| http://localhost/api/health | santé de l'API (`{"status":"ok"}`) |

Commandes utiles :

```bash
docker compose up -d --build     # démarrer en arrière-plan
docker compose ps                # état des services
docker compose logs -f backend   # journaux d'un service
docker compose down              # arrêter (les données sont conservées)
docker compose down -v           # arrêter ET supprimer la base (volume pgdata)
```

La base démarre vide : créez d'abord des étudiants, des professeurs (avec disponibilités) et des projets avant de planifier une soutenance.

## Développement local (sans Docker)

Trois terminaux, un par service.

**Backend** (port 5000, base SQLite `pfe.db` par défaut) :

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt
flask --app "app:create_app" run
```

Pour utiliser PostgreSQL, définir `DATABASE_URL`, par exemple `postgresql+psycopg2://pfe:change_me@localhost:5432/pfe`.

**Service IA** (port 5001) :

```bash
cd ai-service
pip install -r requirements.txt
python app.py
```

**Frontend** (port 5173) :

```bash
cd frontend
npm install
npm run dev
```

Ouvrir http://localhost:5173. Le serveur de développement redirige `/api` vers `http://localhost:5000`.

**Mode mock** : pour développer le frontend sans backend, passer `USE_MOCK` à `true` dans `frontend/src/api.js`. Les pages utilisent alors les données de `src/mock.js`, perdues au rechargement. Ne pas commiter cette valeur, sinon l'application déployée affiche des données statiques.

Plus de détails : [frontend/README.md](frontend/README.md) et [backend/README.md](backend/README.md).

## API

Toutes les routes sont préfixées par `/api` et échangent du JSON.

| Route | Méthodes | Description |
| --- | --- | --- |
| `/api/health` | GET | état de l'API |
| `/api/students` | GET, POST, GET/PUT/DELETE `/<id>` | étudiants |
| `/api/projects` | GET, POST, GET/PUT/DELETE `/<id>` | projets (avec `student_ids`) |
| `/api/professors` | GET, POST, GET/PUT/DELETE `/<id>` | professeurs |
| `/api/professors/<id>/availabilities` | POST | ajouter un créneau de disponibilité |
| `/api/professors/availabilities/<id>` | DELETE | supprimer un créneau |
| `/api/defenses` | GET, POST, DELETE `/<id>` | soutenances et jury |
| `/api/defenses/ready-projects` | GET | projets qui n'ont pas encore de soutenance |
| `/api/ai/recommend` | POST | recommandation de jury (`{"project_id": 1, "constraints": "..."}`) |

## Service IA

Le service reçoit le projet et la liste des professeurs, puis renvoie les compétences requises, un score par professeur et une proposition de jury.

- **Avec `LLM_API_KEY`** : il interroge l'API Gemini (modèle défini par `LLM_MODEL`) et répond avec `"source": "llm"`.
- **Sans clé, ou si l'appel échoue** : il compare les mots-clés du projet aux spécialités et compétences des professeurs et répond avec `"source": "fallback"`.

Avec une clé du niveau gratuit de Gemini, les requêtes peuvent être utilisées par Google pour améliorer ses produits : n'utilisez que des données fictives ou anonymisées. Les recommandations restent des propositions, validées par le service administratif.

## Tests

```bash
cd backend && pytest                                  # tests de l'API (conflits, disponibilités)
cd ai-service && python -m unittest discover -s tests # tests du service IA
cd frontend && npm run lint                           # vérification du code
cd frontend && npm run build                          # compilation de production
```

Le pipeline Jenkins exécute automatiquement les tests du backend. Un test de bout en bout se fait avec `docker compose up --build`, puis en parcourant l'application sur http://localhost.

## Infrastructure (Terraform et VirtualBox)

Terraform pilote Vagrant, qui crée une VM Ubuntu 24.04 dans VirtualBox et y installe Docker et Docker Compose.

| Élément | Valeur |
| --- | --- |
| Box | `bento/ubuntu-24.04`, version `202510.26.0` |
| Ressources | 2 processeurs, 4096 Mo de mémoire |
| Réseau | interface NAT (accès sortant) et interface host-only à l'adresse fixe `192.168.185.10` |
| Accès SSH | utilisateur `vagrant`, authentification par clé publique |
| Application | http://192.168.185.10 depuis l'hôte (non exposée sur le réseau public) |

Prérequis de la machine hôte : VirtualBox (`VBoxManage` dans le `PATH`), Vagrant, Terraform 1.4 ou plus, Docker avec Compose v2.

Création de la VM, depuis la racine du dépôt :

```bash
terraform -chdir=terraform init
terraform -chdir=terraform validate
terraform -chdir=terraform apply -var="public_key=ssh-ed25519 AAAA... commentaire"
terraform -chdir=terraform output -raw public_ip
terraform -chdir=terraform output -raw ssh_user
```

Suppression :

```bash
terraform -chdir=terraform destroy -var="public_key=ssh-ed25519 AAAA... commentaire"
```

Ne versionnez jamais la clé privée, les fichiers d'état Terraform (`*.tfstate*`) ni le dossier `.vagrant/`. Le détail complet (réseau, Jenkins sous Windows) est dans [terraform/DEPLOYMENT.md](terraform/DEPLOYMENT.md).

## Pipeline Jenkins

Le `Jenkinsfile` décrit un pipeline multibranche, exécuté sur chaque branche et chaque pull request :

| Étape | Rôle | Branches |
| --- | --- | --- |
| Checkout | récupère le code | toutes |
| Pré-requis hôte | vérifie Terraform, Vagrant, VirtualBox et Docker Compose | toutes |
| Tests backend | crée un environnement virtuel et lance `pytest` | toutes |
| Build images Docker | `docker compose build` avec `.env.example` | toutes |
| Validation Terraform | `terraform fmt -check`, `init`, `validate` | toutes |
| Provisionner la VM | `terraform apply` (paramètre `PROVISION_VM`) | `main` seulement |
| Déployer sur la VM | envoie le projet par SSH et lance `docker compose up -d --build` (paramètre `DEPLOY`) | `main` seulement |

Paramètres du job :

| Paramètre | Rôle | Valeur par défaut |
| --- | --- | --- |
| `PROVISION_VM` | créer ou mettre à jour la VM gérée par Terraform | décoché |
| `DEPLOY` | déployer l'application | décoché |
| `DEPLOY_VM_IP` | adresse de la VM cible | `192.168.185.3` |
| `DEPLOY_VM_USER` | utilisateur SSH de la VM cible | `vboxuser` |

Identifiants à créer dans Jenkins :

| ID | Type | Utilisation |
| --- | --- | --- |
| `vm-ssh-public-key` | Secret text | clé publique OpenSSH injectée dans la VM par Terraform |
| `vm-ssh-key` | SSH Username with private key | clé privée pour joindre la VM |
| `llm-api-key` | Secret text | clé API Gemini du service IA |
| `db-password` | Secret text | mot de passe PostgreSQL |

Pendant le déploiement, un fichier `.env.prod` est généré à partir de ces identifiants, copié sur la VM sous le nom `.env`, puis supprimé du workspace à la fin du pipeline. Aucun secret n'est stocké dans le dépôt.

Points d'attention :

- Jenkins doit s'exécuter sur l'hôte VirtualBox (ou sur un agent qui peut utiliser VirtualBox et joindre son réseau host-only), avec `terraform`, `vagrant`, `VBoxManage`, `docker compose`, `ssh`, `scp` et `tar` accessibles au compte du service.
- Conserver le workspace entre le provisionnement et le déploiement : Terraform et Vagrant y gardent leur état.
- Pour déployer sur une VM existante, renseigner `DEPLOY_VM_IP` et `DEPLOY_VM_USER`, laisser `PROVISION_VM` décoché et cocher `DEPLOY`. L'utilisateur SSH doit pouvoir lancer Docker sans `sudo`.

## Organisation de l'équipe et workflow Git

| Membre | Responsabilité |
| --- | --- |
| Aya | backend (API, base de données, tests), README racine |
| Meriem | frontend (interface, Dockerfile et nginx du frontend) |
| Hajer | service IA, Docker Compose, Terraform, Jenkins |

Chacune est propriétaire de ses dossiers : on ne modifie pas le fichier d'une autre personne, un changement passe par un commentaire de pull request ou une issue.

- **Branches** : `main` (stable, déploiement), `develop` (intégration), `feature/<prénom>-<sujet>` créée depuis `develop`, `fix/...` et `hotfix/...` pour les corrections.
- **Commits** : [Conventional Commits](https://www.conventionalcommits.org/) (`feat(frontend): ...`, `fix:`, `chore:`, `docs:`, `test:`, `ci:`), un commit par changement logique.
- **Pull requests** : obligatoires vers `develop` et `main`, avec au moins une approbation d'une autre personne. Relecture croisée : Aya relit Meriem, Meriem relit Hajer, Hajer relit Aya.
- **Fusion** : avec un merge commit (pas de squash), pour que chaque commit reste visible dans l'historique.
- **Branches courtes** (1 à 3 jours), pull requests de moins de 400 lignes si possible.

## Dépannage

| Symptôme | Cause probable et solution |
| --- | --- |
| `failed to connect to the docker API` | Docker Desktop n'est pas démarré : l'ouvrir et attendre que le moteur soit actif |
| Le port 80 est déjà utilisé | arrêter l'autre programme, ou changer `ports: ["80:80"]` du frontend dans `docker-compose.yml` |
| `502 Bad Gateway` sur `/api` | le backend n'est pas démarré : `docker compose logs backend` |
| Erreur d'authentification PostgreSQL après modification du `.env` | le volume garde les anciens identifiants : remettre les anciennes valeurs, ou recréer la base avec `docker compose down -v` (supprime les données) |
| Liste vide au premier lancement | normal : la base est neuve, créer d'abord des données |
| Page Assistant IA en erreur | le service IA est indisponible ; sans clé, il répond quand même avec le calcul de repli |
| `npm ci` échoue pendant le build sur un réseau instable | relancer `docker compose build` : les couches déjà construites sont réutilisées |
| Les modifications de `src/mock.js` n'ont aucun effet | `USE_MOCK` vaut `false` dans `frontend/src/api.js` |