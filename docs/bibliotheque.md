# Bibliothèque (disque local)

L’écran **Bibliothèque** (`/bibliotheque`) décrit l’état des fichiers sur le disque (films et séries). Aucun déplacement n’est effectué sans action explicite : confirmation dans l’interface, puis appel API d’écriture.

## Onglets

| Onglet | Contenu |
| --- | --- |
| **À traiter** | Séries et films à ranger, dossiers hors norme, alignement Jellyfin (si le serveur est configuré), fichiers suspects |
| **Nettoyage** | Dossiers vides, téléchargements incomplets (aperçu avant envoi à la corbeille si l’option est activée dans [Corbeille](reglages/corbeille.md)) |
| **État** | Fiches déjà conformes sur le disque, filtres et tri ; les états de suivi détaillés restent sur la page [Médias](/medias) |

L’URL peut mémoriser l’onglet (`?onglet=nettoyage`, etc.). Le paramètre `incomplets=corbeille` ouvre directement l’onglet *Nettoyage*.

## Reprise de l’état (Actualiser)

Le bouton **Actualiser** relit l’état via l’API (revue, regroupement, Jellyfin, incomplets). Ce n’est pas un parcours disque complet : le scan planifié ou manuel reste distinct (`POST /library/scan`, worker, ou Home Assistant).

L’onglet **État** charge les métadonnées des fiches affichées via `GET /media` uniquement lorsqu’il est ouvert, pour éviter de relire toute la liste à chaque actualisation.

## Format de noms (Jellyfin)

| Élément | Règle |
| --- | --- |
| Dossier série ou film | `Titre (Année) [tmdbid-N]` |
| Fichier épisode | `Titre (Année) - SxxExx.ext` dans `Season NN` |
| Fichier film | `Titre (Année).ext` dans le dossier de la fiche |

Les moteurs de rangement (`regroup`, revue fichiers, alignement Jellyfin, rattachement de dossier) visent ce format. Les sous-titres, images et fichiers `.nfo` à côté d’une vidéo suivent le même déplacement lorsqu’ils sont reconnus comme fichiers compagnons.

L’**alignement Jellyfin** ne planifie qu’un rattachement par fiche MediaTracker : si Jellyfin expose plusieurs vues (Series ou Movie) pour le même TMDB, seule la vue déjà liée sur la fiche est conservée, sinon la vue au `jellyfin_id` le plus petit (ordre alphabétique) ; les vues sœurs sont ignorées, épisodes compris.

## Corbeille

Les envois à la corbeille depuis la Bibliothèque créent une entrée restaurable (durée selon [Corbeille](reglages/corbeille.md)). Rien n’est effacé définitivement à ce stade.

## Scan disque

| Déclencheur | Effet |
| --- | --- |
| Worker (`library_scan_enabled`, intervalle en heures) | Parcourt les chemins films/séries, met à jour les fiches et les fichiers suivis |
| `POST /api/v1/library/scan` | Même moteur, à la demande (jeton API, tests, intégrations) |
| Home Assistant `scan-library` | Scan complet via l’action dédiée (pas la route HTTP scan ci-dessus en direct) |
| Dépôt d’un fichier terminé | Repasse ciblée après rangement dans la bibliothèque |

Réglages des chemins et du scan : [Réglages Bibliothèque](reglages/bibliotheque.md).

## Endpoints API utiles (v1)

| Route | Rôle |
| --- | --- |
| `GET /library/review` | Synthèse À traiter (séries, fichiers, dossiers vides) |
| `GET /library/regroup` | Aperçu des regroupements |
| `GET` / `POST` Jellyfin, incomplets, regroupement, revue | Actions correspondant aux blocs de l’interface |
| `GET /library/poster` | Affiche locale d’un dossier (utilisée par la revue) |
| `POST /library/scan` | Scan disque à la demande |
| `GET /library/batches` | Lots récents (déplacements journalisés, métadonnées + annulation si déplacements disque) |
| `GET /library/automations` | Synthèse des automatismes pour l’onglet État (scan, corbeille, vu, etc.) |

Routes conservées mais **dépréciées** (pas d’appel interface, compatibilité jeton / outils) : `GET /library/files`, `POST /library/files/{id}/match`, `GET /library/folders`, `GET /library/empty-folders`. Préférer `GET /library/review`, `POST /library/folders/bind` et les actions de regroupement.

## Import d’historique Jellyfin

Page séparée : **Bibliothèque → Importer l’historique** (`/bibliotheque/importer-historique`), aussi accessible depuis les réglages Jellyfin. Sert à importer visionnages depuis Jellyfin ou un fichier CSV ; hors du flux « ranger sur disque ».