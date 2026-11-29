# Bibliothèque (L3 + L4)

- **`useLibraryPage.ts`** — état, chargement API, actions.
- **`aRangerModel.ts`** — liste unique « À ranger » (revue + regroupement).
- **Onglets** : À traiter (blocs repliés, ouverture en place) · Nettoyage (inchangé) · État (contenu OK + réparer toutes les fiches).
- **`LibraryConfirmDialog.vue`** — confirmation avant/après (remplace `window.confirm` pour les déplacements).
- Jellyfin : bloc « Alignement Jellyfin » en deux étapes (L6), replié par défaut ; import historique dans l’onglet État.
- État › Contenu : liste paginée en lecture seule, filtres et recherche (L5).
- Journal persistant / automatismes détaillés : L7.

Captures : `frontend/scripts/capture_library_l4_proof.mjs`.