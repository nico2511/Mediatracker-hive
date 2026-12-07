# Fiches en double (signalement manuel)

## Détection

Cinq motifs non exclusifs alimentent des groupes (union-find) et des paires actives : même TMDB, même IMDb/TVDB, sans TMDB vs suivie (titre normalisé + année), même Jellyfin, même titre + année sans identifiant commun. Les paires « garder les deux » et les fiches `trashed_at` sont exclues.

## Corbeille doublons

Mettre une fiche à la corbeille :

- ne supprime **aucun** enregistrement ;
- déplace vers la fiche gardée uniquement les créneaux **sans conflit** (épisode/saison) ;
- en cas de conflit, copie seulement le « vu » sur la fiche gardée si besoin ;
- transfère `jellyfin_series_id` vers la gardée (journalisé pour rétablissement) ;
- marque la perdante `trashed_at`, `followed=false`, hors listes et détection.

Le champ `media_duplicate_trash.purge_after` est conservé en base mais **sans purge automatique** (valeur = `trashed_at`).

## API

Préfixe `/api/v1/media/duplicates` : liste, `GET /trash`, compare, preview (dry-run), dismiss, trash (`confirm=TRASH`), restore. Migration Alembic `0090_media_duplicate_trash`.

## Rétablissement

Le JSON `restore_snapshot` enregistre éléments déplacés, « vu » recopiés, saisons déplacées et identifiants Jellyfin avant/après. Le rétablissement restaure le suivi d’origine (`followed` de la perdante).