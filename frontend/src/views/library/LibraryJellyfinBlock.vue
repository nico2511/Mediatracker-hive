<script setup lang="ts">
import { computed, inject } from "vue";

import LibraryBlock from "./LibraryBlock.vue";
import { LIBRARY_PAGE_KEY } from "./libraryContext";
import {
  jellyfinFicheBullets,
  jellyfinFicheCount,
  jellyfinReadTimeLabel,
} from "./jellyfinBlockHelpers";

const {
  align,
  alignPendingCount,
  alignStep,
  applyAlignment,
  applyJellyfinRename,
  busy,
  jellyfinAlignVisible,
  jellyfinBlockSummary,
  jellyfinOpenRenames,
  refreshJellyfin,
} = inject(LIBRARY_PAGE_KEY)!;

const ficheCount = computed(() => jellyfinFicheCount(align.value));
const ficheBullets = computed(() => jellyfinFicheBullets(align.value));
const jellyfinReadLabel = computed(() => jellyfinReadTimeLabel(align.value?.synced_at));
const step2Ready = computed(() => alignStep.value >= 1);
const renameLabel = computed(() => {
  const n = jellyfinOpenRenames.value;
  return n === 1 ? "Renommer 1 fichier" : `Renommer ${n || 0} fichiers`;
});
</script>

<template>
  <LibraryBlock
    v-if="align && jellyfinAlignVisible"
    block-id="align"
    title="Alignement Jellyfin"
    :summary="jellyfinBlockSummary"
    :count="alignPendingCount"
  >
    <div class="library-section-body stack library-jellyfin-body" data-library-section="align">
      <p v-if="align.scanning" class="hint" data-jellyfin-scan>Les étapes sont bloquées pendant l'analyse Jellyfin.</p>
      <p v-else-if="align.message" class="hint" data-jellyfin-scan>{{ align.message }}</p>

      <article class="library-jellyfin-step panel stack" data-jellyfin-step="1">
        <header class="library-jellyfin-step-head">
          <span class="library-jellyfin-step-num" aria-hidden="true">1</span>
          <div class="library-jellyfin-step-titles">
            <h3 class="library-jellyfin-step-title">Mettre les fiches à jour d'après Jellyfin</h3>
            <p class="hint library-jellyfin-step-lead">
              Modifie vos fiches, aucun fichier n'est déplacé. Dernière écriture gagnante.
            </p>
          </div>
        </header>
        <ul v-if="ficheBullets.length" class="library-jellyfin-changes">
          <li v-for="(line, index) in ficheBullets" :key="`${line}-${index}`">{{ line }}</li>
        </ul>
        <p v-else class="hint">Aucune fiche à mettre à jour pour l'instant.</p>
        <div class="library-jellyfin-step-actions">
          <button
            type="button"
            data-align-step="align"
            class="primary"
            :disabled="busy || align.scanning"
            @click="applyAlignment"
          >
            Mettre les fiches à jour
          </button>
          <p v-if="ficheCount" class="hint library-jellyfin-step-hint">Confirmation avec la liste des fiches touchées</p>
        </div>
      </article>

      <article
        class="library-jellyfin-step panel stack"
        :class="{ 'is-locked': !step2Ready }"
        data-jellyfin-step="2"
      >
        <header class="library-jellyfin-step-head">
          <span class="library-jellyfin-step-num" aria-hidden="true">2</span>
          <div class="library-jellyfin-step-titles">
            <h3 class="library-jellyfin-step-title">Renommer les fichiers pour Jellyfin</h3>
            <p class="hint library-jellyfin-step-lead">
              <template v-if="!step2Ready">Disponible après l'étape 1 · </template>
              {{ jellyfinOpenRenames || 0 }} fichier{{ jellyfinOpenRenames === 1 ? "" : "s" }} vers
              « Titre (Année) [tmdbid-N]/Season NN » · annulable.
            </p>
          </div>
        </header>
        <p class="actions library-jellyfin-step-actions">
          <button
            type="button"
            data-align-step="range"
            :class="{ primary: step2Ready, waiting: !step2Ready }"
            :disabled="busy || align.scanning || !step2Ready || !jellyfinOpenRenames"
            @click="applyJellyfinRename"
          >
            {{ renameLabel }}
          </button>
        </p>
      </article>

      <p class="hint library-jellyfin-footer" data-jellyfin-footer>
        Renommage automatique :
        <strong>{{ align.auto_rename ? "activé" : "désactivé" }}</strong>
        (<router-link to="/reglages/jellyfin">Réglages › Jellyfin</router-link>)
        · Jellyfin lu à {{ jellyfinReadLabel }}
        ·
        <button type="button" class="linkish" :disabled="busy" @click="refreshJellyfin(false)">Actualiser</button>
        ·
        <button type="button" class="linkish" :disabled="busy || align.scanning" @click="refreshJellyfin(true)">
          Relire tout Jellyfin
        </button>
      </p>
    </div>
  </LibraryBlock>
</template>