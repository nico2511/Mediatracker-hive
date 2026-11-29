# Réglages Bibliothèque

URL : `/reglages/bibliotheque`

Regroupe les chemins disque, le scan de la bibliothèque locale, l’auto-suivi après identification, le renommage automatique Jellyfin et le nettoyage automatique des téléchargements incomplets.

Le sondage des **sources** (intervalle, fenêtre de diffusion, etc.) reste dans [Réglages de scan](scan.md).

## Format de nom (lecture seule)

L’interface affiche un exemple de dossiers et de fichiers **identique** au moteur `library_destination` / `filing_folder`. Aucune surcharge utilisateur : pas de clé de réglage dédiée.

## Chemins (absolus dans le conteneur)

| Clé | Défaut si vide (`DATA_DIR=/data`) |
| --- | --- |
| `media_dir` | `/data/media` |
| `library_movies_path` | `/data/media/Films` (surcharge env `MOVIES_DIR`) |
| `library_series_path` | `/data/media/Series` (surcharge env `SERIES_DIR`) |
| `downloads_dir` | `/data/downloads` |

Le dossier corbeille (`trash_dir`) et l’action après téléchargement terminé se règlent dans [Corbeille](corbeille.md).

L’UI affiche les chemins **en vigueur** et un **warning** si les volumes ne permettent pas les renommages atomiques.

## Scan du disque

| Clé | Défaut | Plage | Rôle |
| --- | --- | --- | --- |
| `library_scan_enabled` | true | bool | Repasse automatique planifiée |
| `library_scan_interval_hours` | 24 | 1–168 | Intervalle entre repasses (heures) |

Une repasse a aussi lieu après chaque fichier déposé.

## Auto-suivi

| Clé | Défaut | Rôle |
| --- | --- | --- |
| `library_auto_follow` | false | Suivre automatiquement une fiche après identification TMDB sur disque |

## Renommage Jellyfin

| Clé | Défaut | Rôle |
| --- | --- | --- |
| `jellyfin_auto_rename` | false | Renomme les dossiers déjà identifiés par Jellyfin sans validation dans Bibliothèque |

Connexion Jellyfin, correspondance des chemins et synchro « vu » : [Jellyfin](jellyfin.md).

## Téléchargements incomplets

| Clé | Défaut | Rôle |
| --- | --- | --- |
| `incomplete_cleanup_enabled` | false | Après aperçu dans Bibliothèque (onglet Nettoyage), passe horaire vers la corbeille selon les règles décrites dans [Corbeille](corbeille.md) |

## Liens depuis Bibliothèque › État

Les cartes d’automatismes (scan disque, dépôts, Jellyfin auto, incomplets) pointent vers cette page. La suppression automatique du « vu » et la corbeille pointent vers [Corbeille](corbeille.md).