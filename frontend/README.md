# Frontend – PFE Manager

Interface web (React + Vite) pour gérer les étudiants, les projets, les professeurs, les soutenances et l'assistant IA.

## Prérequis

- Node.js 22 et npm
- Docker Desktop (pour la méthode 2)

## Méthode 1 : toute l'application avec Docker (recommandée)

Depuis la racine du dépôt :

```bash
cp .env.example .env
docker compose up --build
```

Ouvrir http://localhost (port 80). Cette commande lance quatre services : base PostgreSQL, backend Flask, service IA et frontend (nginx).

## Méthode 2 : développement du frontend

```bash
cd frontend
npm install
npm run dev
```

Ouvrir http://localhost:5173.

Par défaut, l'application appelle le vrai backend : le proxy de Vite redirige `/api` vers `http://localhost:5000`, donc le backend Flask doit tourner sur ce port (voir le README à la racine). Pour développer sans backend, utiliser le mode mock ci-dessous.

## Mode mock ou vrai backend

Le choix se fait dans `src/api.js` :

```js
const USE_MOCK = false;  // valeur actuelle : vrai backend, appels sous /api
const USE_MOCK = true;   // données statiques (src/mock.js), sans backend
```

En mode mock, les modifications restent en mémoire et disparaissent au rechargement de la page. Ne pas commiter `USE_MOCK = true` : en Docker, l'application afficherait des données statiques au lieu de la vraie base.

En Docker, c'est nginx qui redirige `/api/` vers le service `backend` (port 5000).

## Construire uniquement l'image du frontend

```bash
cd frontend
docker build -t pfe-frontend .
```

Cette commande sert à vérifier que l'image se construit. L'application complète ne fonctionne qu'avec `docker compose`, car le nom `backend` n'existe que dans le réseau créé par le compose.

## Structure

```
frontend/
├── src/
│   ├── api.js            # client API (mock ou réel)
│   ├── mock.js           # données statiques
│   ├── styles.css
│   ├── App.jsx           # menu et routes
│   ├── components/
│   │   └── Crud.jsx      # tableau + formulaire générique
│   └── pages/            # une page par fichier (auto-découverte)
├── Dockerfile
├── nginx.conf
└── package.json
```

## Ajouter une page

Créer un fichier dans `src/pages/` qui exporte `meta` et un composant par défaut. Le menu et les routes se mettent à jour automatiquement, sans modifier `App.jsx` :

```jsx
export const meta = { path: "/exemple", label: "Exemple", order: 6 };
export default function Exemple() { return <h2>Exemple</h2>; }
```

## Commandes utiles

| Commande | Rôle |
| --- | --- |
| `npm run dev` | serveur de développement |
| `npm run build` | version de production dans `dist/` |
| `npm run lint` | vérification du code |

## Pages

Étudiants, Projets PFE, Professeurs (avec disponibilités), Soutenances (planification et conflits), Assistant IA (recommandation de jury).