# Santé › Activité (carte réseau)

L'onglet **Activité** de la page **Santé** affiche une carte de métro en **lecture seule** : trois niveaux de zoom (12 lignes, 33 stations visibles, mécanismes de la station Finalisation), alimentée par la collecte `task_run` (interrupteur **Réglages › Application**).

## Données

- Fenêtre affichée : **24 h** ; rétention en base : **7 jours** (purge worker).
- API : `GET /api/v1/metro/graph` (plan statique), `GET /api/v1/metro/activity` (KPI + stats + graphe).
- Passages bruts : `GET /api/v1/task-runs` (filtres `station`, `line`, `hours`).

## Comptage des passages

- **`passes_24h`** par station : tous les enregistrements `task_run` de la fenêtre (y compris sans `duration_ms`).
- **Médiane** : calculée uniquement sur les passages dont la durée est renseignée et > 0.
- **Correspondances / 24 h** (KPI) : chaque ligne `task_run` avec un `edge_id` connu du graphe.

Le panneau **Dernier passage enregistré** (niveau 3) affiche l’horodatage du dernier passage (`last_at`) ou « Aucun passage ».

## Constats dynamiques (goulots et anomalies)

Le panneau liste uniquement des constats calculés sur la collecte : blocages, lenteurs, stations figées, écarts journal ↔ station (ex. `media.followed` sans SUI1), amont sans aval sur une correspondance `declenche`. Les passages sans durée (hooks événementiels) ne génèrent pas de constat. Le compteur **anomalies du réseau** correspond à la longueur de cette liste.

Les passages **RUC1**, **SUI1** et **DL2** sont enregistrés lorsque le journal écrit `hive.fingerprint.started`, `media.followed` ou `download.queued`, à condition que la collecte soit active : le worker et le processus empreintes chargent l’interrupteur et vident le tampon à chaque tour ; chaque requête API qui ouvre une session DB fait de même (dépendance `get_db`).

Les anciennes notices structurelles R1, G1, G2 et A2 (comportements connus du code, sans chiffre mesuré) ne sont plus renvoyées par l’API : voir le code aux emplacements indiqués dans le dépôt si besoin.

## Seuils affichés

- **Station lente** : médiane 24 h > 30 s et ≥ 3× la médiane 7 j de la même station.
- **Station figée** (blocage) : pas de battement depuis > 2 min.
- **Liens allumés** : au plus deux à la fois — dernier passage enregistré avec `edge_id`, et blocage en cours.

## Collecte inactive ou vide

Sans collecte active ou sans ligne dans `task_run` sur 24 h, l'interface propose un message explicite et un lien vers l'interrupteur des **Réglages › Application**.

## Téléphone

Pas de carte complète : mini-plan des 12 lignes, accordéons par ligne, page dédiée pour le détail d'une correspondance (`/sante/correspondance/:edgeId`).