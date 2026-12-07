<script setup lang="ts">
import { inject } from "vue";
import { incompleteFolderLine, incompleteKeptHint } from "./helpers";
import { fileSizeLine, formatBytes, jobLine } from "../../diskFormat";
import { LIBRARY_PAGE_KEY } from "./libraryContext";

const {
  activeTab,
  applyIncomplete,
  backToIncompleteList,
  busy,
  error,
  incomplete,
  incompleteBusy,
  incompleteCorbeilleEmpty,
  incompleteOrphanKeepDays,
  incompletePanelVisible,
  incompleteSelected,
  incompleteSelectedBytes,
  incompleteSelection,
  incompleteStatus,
  incompleteStep,
  incompleteUndoIds,
  loadIncomplete,
  sectionExpanded,
  selectAllIncomplete,
  showIncompletePreview,
  toggleIncomplete,
  toggleSection,
  undoIncompleteTrash
} = inject(LIBRARY_PAGE_KEY)!;
</script>

<template>
<section
      v-if="incompletePanelVisible && incomplete"
      v-show="activeTab === 'nettoyage'"
      class="library-section panel stack"
      data-incomplete-panel
      data-library-section="incomplete"
    >
      <h2 class="library-section-heading">
        <button
          type="button"
          class="library-section-toggle"
          :aria-expanded="sectionExpanded('incomplete', Boolean(incomplete.files.length) || incompleteCorbeilleEmpty)"
          @click="toggleSection('incomplete', Boolean(incomplete.files.length) || incompleteCorbeilleEmpty)"
        >
          <span class="library-section-chevron" aria-hidden="true" />
          <span class="library-section-label">Téléchargements incomplets</span>
          <span class="library-section-count">{{ incomplete.files.length }}</span>
        </button>
      </h2>
      <div
        v-show="sectionExpanded('incomplete', Boolean(incomplete.files.length) || incompleteCorbeilleEmpty)"
        class="library-section-body stack"
      >
      <p v-if="incomplete.auto_message" class="hint" data-incomplete-auto>{{ incomplete.auto_message }}</p>
      <p v-if="incomplete.auto_enabled" class="hint">
        La liste est recalculée à chaque affichage. Le passage automatique, au plus une fois par heure,
        suit les mêmes règles que le bouton : orphelins déjà en bibliothèque, fichiers de 64 Ko ou moins
        et contrôles aria2 tout de suite ; les autres au bout de
        {{ incompleteOrphanKeepDays ?? "…" }} jour{{ incompleteOrphanKeepDays === 1 ? "" : "s" }}.
        Un téléchargement en cours,
        ou un fichier encore ouvert par aria2, est laissé.
      </p>
      <p v-else-if="incompleteStep !== 'preview'" class="hint">
        Aperçu : rien n'est supprimé avant votre confirmation. Les fichiers vont à la corbeille, ils ne sont pas effacés.
      </p>
      <p
        v-if="incompleteStatus"
        :class="(incomplete?.failed ?? 0) > 0 ? 'error' : 'hint success'"
        data-incomplete-result
      >
        {{ incompleteStatus }}
        <button v-if="incompleteUndoIds.length" type="button" class="linkish" :disabled="busy" @click="undoIncompleteTrash">
          Annuler
        </button>
      </p>
      <template v-if="incompleteStep === 'preview'">
        <h3>Aperçu avant la corbeille</h3>
        <p class="hint">Rien n'a été déplacé. Vérifiez la liste puis cliquez sur « Appliquer ».</p>
        <p class="hint warn">
          {{ incompleteSelected.length }} fichier(s) · {{ formatBytes(incompleteSelectedBytes) }} seront déplacés vers la corbeille.
        </p>
        <ul class="entry-list">
          <li v-for="file in incompleteSelected" :key="file.path">
            <div class="entry-main">
              <span class="entry-copy">
                <strong>{{ file.name }}</strong>
                <span class="hint">{{ fileSizeLine(file.written_bytes, file.reserved_bytes) }}</span>
              </span>
            </div>
          </li>
        </ul>
        <p class="hint">
          Durée de conservation :
          <RouterLink to="/reglages/corbeille">Réglages > Corbeille</RouterLink>.
        </p>
        <p class="actions">
          <button type="button" class="danger" :disabled="busy" data-incomplete-apply @click="applyIncomplete">
            Mettre {{ incompleteSelected.length }} élément(s) à la corbeille
          </button>
          <button type="button" :disabled="busy" @click="backToIncompleteList">Revenir à la liste</button>
        </p>
      </template>
      <template v-else-if="incompleteCorbeilleEmpty">
        <h3>Rien à mettre à la corbeille</h3>
        <p class="hint" data-incomplete-corbeille-empty>
          Aucun incomplet éligible pour le moment.
          <span v-if="incompleteKeptHint(incomplete)"> {{ incompleteKeptHint(incomplete) }}</span>
        </p>
      </template>
      <template v-else-if="incompleteStep === 'done' && !incomplete.files.length">
        <h3>Rien à ranger</h3>
        <p class="hint">Les fichiers incomplets sélectionnés sont dans la corbeille.</p>
      </template>
      <template v-else-if="incomplete.files.length">
        <p class="hint" data-incomplete-total>
          {{ formatBytes(incomplete.total_written_bytes) }} · {{ incomplete.files.length }} fichier(s)
          <span class="hint">
            (dossier {{ incompleteFolderLine(incomplete) }}, comme sur la carte disque)
          </span>
        </p>
        <p class="actions">
          <button type="button" :disabled="incompleteBusy" data-library-rescan @click="loadIncomplete">
            Actualiser les incomplets
          </button>
          <button type="button" :disabled="busy" @click="selectAllIncomplete">Tout sélectionner</button>
          <span class="hint">{{ incompleteSelection.length }} sélectionné(s)</span>
        </p>
        <ul class="entry-list" data-incomplete-list>
          <li v-for="file in incomplete.files" :key="file.path">
            <label class="check entry-main">
              <input
                type="checkbox"
                :checked="incompleteSelection.includes(file.path)"
                @change="toggleIncomplete(file.path)"
              />
              <span class="entry-copy">
                <strong>{{ file.name }}</strong>
                <span class="hint">{{ file.reason }}</span>
              </span>
            </label>
            <span class="hint incomplete-size">{{ fileSizeLine(file.written_bytes, file.reserved_bytes) }}</span>
            <span class="hint">{{ jobLine(file) }}</span>
          </li>
        </ul>
        <p class="actions">
          <button
            type="button"
            class="primary"
            :disabled="busy || !incompleteSelected.length"
            data-incomplete-preview
            @click="showIncompletePreview"
          >
            Aperçu avant la corbeille
          </button>
        </p>
      </template>
      </div>
    </section>
</template>
