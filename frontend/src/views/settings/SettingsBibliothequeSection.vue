<script setup lang="ts">
import { onMounted, ref } from "vue";
import { RouterLink } from "vue-router";

import { api, userFacingApiError } from "../../api";
import type { SettingRow } from "../../api";
import { fetchSettings, patchSettings } from "../../settings";
import {
  applySettingNumber,
  hintWithDefaultUnit,
  settingBoundMax,
  settingBoundMin,
} from "../../settingsMeta";
import { libraryNamingExamples } from "./libraryNamingExamples";

const settingsRows = ref<SettingRow[]>([]);

const mediaPath = ref("");
const moviesPath = ref("");
const seriesPath = ref("");
const downloadsPath = ref("");
const libraryEnabled = ref(true);
const libraryHours = ref<number | undefined>(undefined);
const libraryAutoFollow = ref(false);
const autoRename = ref(false);
const incompleteCleanup = ref(false);

const storageHint = ref({
  media_dir: "/data/media",
  movies_dir: "/data/media/Films",
  series_dir: "/data/media/Series",
  downloads_dir: "/data/downloads",
  warning: "",
});

const message = ref("");
const error = ref("");
const loading = ref(true);

async function loadStorage() {
  try {
    const body = await api<{
      media_dir: string;
      movies_dir: string;
      series_dir: string;
      downloads_dir: string;
      warning: string | null;
    }>("/api/v1/storage");
    storageHint.value = {
      media_dir: body.media_dir,
      movies_dir: body.movies_dir,
      series_dir: body.series_dir,
      downloads_dir: body.downloads_dir,
      warning: body.warning ?? "",
    };
  } catch {
    storageHint.value.warning = "";
  }
}

function applyRows(rows: SettingRow[]) {
  settingsRows.value = rows;
  for (const row of rows) {
    if (row.key === "library_scan_enabled" && typeof row.value === "boolean") {
      libraryEnabled.value = row.value;
    }
    if (row.key === "media_dir" && typeof row.value === "string") {
      mediaPath.value = row.value;
    }
    if (row.key === "library_movies_path" && typeof row.value === "string") {
      moviesPath.value = row.value;
    }
    if (row.key === "library_series_path" && typeof row.value === "string") {
      seriesPath.value = row.value;
    }
    if (row.key === "downloads_dir" && typeof row.value === "string") {
      downloadsPath.value = row.value;
    }
    if (row.key === "library_scan_interval_hours") {
      libraryHours.value = applySettingNumber(rows, row.key);
    }
    if (row.key === "library_auto_follow" && typeof row.value === "boolean") {
      libraryAutoFollow.value = row.value;
    }
    if (row.key === "jellyfin_auto_rename" && typeof row.value === "boolean") {
      autoRename.value = row.value;
    }
    if (row.key === "incomplete_cleanup_enabled" && typeof row.value === "boolean") {
      incompleteCleanup.value = row.value;
    }
  }
}

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const body = await fetchSettings();
    applyRows(body.settings);
    await loadStorage();
  } catch (err) {
    error.value = userFacingApiError(err, "Chargement impossible.");
  } finally {
    loading.value = false;
  }
}

async function save() {
  message.value = "";
  error.value = "";
  try {
    await patchSettings({
      values: {
        library_scan_enabled: libraryEnabled.value,
        media_dir: mediaPath.value,
        library_movies_path: moviesPath.value,
        library_series_path: seriesPath.value,
        downloads_dir: downloadsPath.value,
        library_scan_interval_hours: libraryHours.value,
        library_auto_follow: libraryAutoFollow.value,
        jellyfin_auto_rename: autoRename.value,
        incomplete_cleanup_enabled: incompleteCleanup.value,
      },
    });
    message.value = "Enregistré.";
    await loadStorage();
    const body = await fetchSettings();
    applyRows(body.settings);
  } catch (err) {
    error.value = userFacingApiError(err, "Enregistrement impossible.");
  }
}

onMounted(() => {
  void load();
});
</script>

<template>
  <article class="settings-bibliotheque stack" data-settings-bibliotheque>
    <h2 class="settings-section-title">Bibliothèque</h2>
    <p class="hint">
      Chemins disque, repasse automatique, identification et rangement. Le sondage des sources
      <RouterLink to="/reglages/scan">reste dans Réglages de scan</RouterLink>.
    </p>

    <form v-if="!loading" class="settings-bibliotheque-grid" @submit.prevent="save">
      <section class="panel stack settings-bibliotheque-span-2" data-bibliotheque-naming>
        <h3 class="settings-subsection-title">Format de nom (lecture seule)</h3>
        <p class="hint">Identique à ce que produit le moteur de rangement sur disque.</p>
        <dl class="settings-update-dl">
          <dt>Film</dt>
          <dd>
            <code>{{ libraryNamingExamples.filmFolder }}/{{ libraryNamingExamples.filmFile }}</code>
          </dd>
          <dt>Série</dt>
          <dd>
            <code
              >{{ libraryNamingExamples.seriesFolder }}/{{ libraryNamingExamples.seasonFolder }}/{{
                libraryNamingExamples.episodeFile
              }}</code
            >
          </dd>
        </dl>
      </section>

      <section class="panel stack" data-bibliotheque-paths>
        <h3 class="settings-subsection-title">Chemins</h3>
        <label>
          <span>Dossier médias</span>
          <input v-model="mediaPath" placeholder="/data/media" />
          <span class="hint"
            >En vigueur : <code>{{ storageHint.media_dir }}</code>. Vide : base des films et des séries.</span
          >
        </label>
        <label>
          <span>Dossier des films</span>
          <input v-model="moviesPath" placeholder="/data/media/Films" />
          <span class="hint"
            >En vigueur : <code>{{ storageHint.movies_dir }}</code>. Vide pour revenir au défaut. Accents acceptés.</span
          >
        </label>
        <label>
          <span>Dossier des séries</span>
          <input v-model="seriesPath" placeholder="/data/media/Series" />
          <span class="hint"
            >En vigueur : <code>{{ storageHint.series_dir }}</code>. Vide pour revenir au défaut. Accents acceptés.</span
          >
        </label>
        <label>
          <span>Téléchargements</span>
          <input v-model="downloadsPath" placeholder="/data/downloads" />
          <span class="hint">En vigueur : <code>{{ storageHint.downloads_dir }}</code>. Même disque que les bibliothèques.</span>
        </label>
        <p v-if="storageHint.warning" class="error">{{ storageHint.warning }}</p>
        <p class="hint">
          Corbeille et action après téléchargement :
          <RouterLink to="/reglages/corbeille">Réglages › Corbeille</RouterLink>.
        </p>
      </section>

      <section class="panel stack" data-bibliotheque-scan>
        <h3 class="settings-subsection-title">Scan du disque</h3>
        <label>
          <span>Repasse automatique</span>
          <select v-model="libraryEnabled">
            <option :value="true">Oui</option>
            <option :value="false">Non</option>
          </select>
        </label>
        <label>
          <span>Repasse de la bibliothèque (heures)</span>
          <input
            v-model.number="libraryHours"
            type="number"
            :min="settingBoundMin(settingsRows, 'library_scan_interval_hours', 1)"
            :max="settingBoundMax(settingsRows, 'library_scan_interval_hours', 168)"
            required
          />
          <span class="hint">
            {{
              hintWithDefaultUnit(
                settingsRows,
                "library_scan_interval_hours",
                "h",
                "Une repasse a aussi lieu après chaque fichier déposé.",
              )
            }}
          </span>
        </label>
      </section>

      <section class="panel stack" data-bibliotheque-follow>
        <h3 class="settings-subsection-title">Auto-suivi</h3>
        <label>
          <span>Suivre automatiquement après identification</span>
          <select v-model="libraryAutoFollow">
            <option :value="false">Non</option>
            <option :value="true">Oui</option>
          </select>
          <span class="hint">Par défaut, identifier un dossier le relie à TMDB sans le suivre.</span>
        </label>
      </section>

      <section class="panel stack" data-bibliotheque-jellyfin>
        <h3 class="settings-subsection-title">Renommage Jellyfin</h3>
        <label class="switch-line">
          <span>Renommage automatique</span>
          <span class="switch">
            <input v-model="autoRename" type="checkbox" />
            <span class="switch-ui" aria-hidden="true"></span>
          </span>
        </label>
        <p class="hint">
          Désactivé par défaut. Quand il est activé, les dossiers déjà identifiés par Jellyfin sont renommés sans
          validation. L'aperçu reste disponible. Après un renommage, Jellyfin est rafraîchi et un « vu » perdu est
          restauré. Connexion Jellyfin et correspondance des chemins :
          <RouterLink to="/reglages/jellyfin">Réglages › Jellyfin</RouterLink>.
        </p>
      </section>

      <section class="panel stack settings-bibliotheque-span-2" data-bibliotheque-incomplets>
        <h3 class="settings-subsection-title">Téléchargements incomplets</h3>
        <label>
          <span>Nettoyage automatique</span>
          <select v-model="incompleteCleanup">
            <option :value="false">Non</option>
            <option :value="true">Oui</option>
          </select>
          <span class="hint">
            Après l'aperçu dans Bibliothèque (onglet Nettoyage). Règles détaillées dans
            <RouterLink to="/reglages/corbeille">Corbeille</RouterLink>.
          </span>
        </label>
      </section>

      <div class="settings-bibliotheque-span-2 stack">
        <p v-if="error" class="error">{{ error }}</p>
        <p v-if="message" class="hint">{{ message }}</p>
        <button type="submit">Enregistrer</button>
      </div>
    </form>
    <p v-else class="hint">Chargement…</p>
  </article>
</template>