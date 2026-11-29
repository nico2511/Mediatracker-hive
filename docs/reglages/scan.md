# Réglages de scan

URL : `/reglages/scan`

## Scan des sources (séries / films suivis)

| Clé | Défaut | Plage | Rôle |
| --- | --- | --- | --- |
| `scan_interval_min` | 720 | 60–10080 | Intervalle entre scans (minutes) |
| `scan_ongoing_only` | true | bool | Ne repoller que les séries encore en cours |
| `scan_air_window_days` | 3 | 0–30 | Fenêtre autour de la date de diffusion (séries) |
| `film_theatrical_fallback_months` | 4 | 0–24 | Mois après sortie salle si TMDB sans date numérique |
| `film_trigger_us_digital` | false | bool | Prendre aussi la première sortie numérique US pour lancer la recherche (min. avec la région du catalogue TMDB) |

L’ordre des sources se règle dans [Sources](sources.md).

Sans téléchargement disponible (AllDebrid absent et Hive inutilisable), l’option **Séries en cours seulement** et le bloc **Téléchargement automatique pour les nouveaux suivis** sont masqués avec un renvoi vers [API et jetons](jetons.md).

| Clé | Défaut | Rôle |
| --- | --- | --- |
| `auto_download_default` | true | Téléchargement auto pour les nouveaux suivis (masqué sans source de téléchargement) |

Chemins disque, scan de la bibliothèque locale, auto-suivi, renommage Jellyfin et incomplets : [Réglages Bibliothèque](bibliotheque.md).

## Bibliothèque (écran disque)

Voir [Bibliothèque (disque local)](../bibliotheque.md) pour le détail des onglets, l’actualisation et les routes API.