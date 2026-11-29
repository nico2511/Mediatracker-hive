<script setup lang="ts">
import { inject } from "vue";
import { formatBytes } from "../../diskFormat";
import { LIBRARY_PAGE_KEY } from "./libraryContext";

const {
  activeTab,
  busy,
  cleanEmpty,
  cleanupCount,
  removeOne,
  review,
  sectionExpanded,
  toggleSection
} = inject(LIBRARY_PAGE_KEY)!;
</script>

<template>
<section v-if="review" v-show="activeTab === 'nettoyage'" class="library-section panel stack" data-library-section="cleanup">
      <h2 class="library-section-heading">
        <button
          type="button"
          class="library-section-toggle"
          :aria-expanded="sectionExpanded('cleanup', false)"
          @click="toggleSection('cleanup', false)"
        >
          <span class="library-section-chevron" aria-hidden="true" />
          <span class="library-section-label">Dossiers vides</span>
          <span class="library-section-count">{{ cleanupCount }}</span>
        </button>
      </h2>
      <div v-show="sectionExpanded('cleanup', false)" class="library-section-body stack">
      <p class="hint">
        Un dossier sans vidéo est effectivement vide, même s'il reste des affiches, un logo ou des .nfo.
        Une miniature ou un .nfo dont la vidéo a disparu est proposé aussi. Les fichiers vont à la corbeille.
      </p>
      <p v-if="!review.empty.length" class="hint">Aucune suggestion.</p>
      <ul v-else class="entry-list">
        <li v-for="folder in review.empty" :key="folder.path">
          <div class="entry-main">
            <span class="entry-copy">
              <strong>{{ folder.path }}</strong>
              <span class="hint">{{ folder.summary }} · {{ formatBytes(folder.size) }}</span>
            </span>
          </div>
          <div class="entry-actions">
            <button type="button" class="danger" :disabled="busy" @click="removeOne(folder)">Mettre à la corbeille</button>
          </div>
        </li>
      </ul>
      <p v-if="review.empty.length" class="actions">
        <button type="button" class="danger" :disabled="busy" @click="cleanEmpty">Tout mettre à la corbeille</button>
      </p>
      </div>
    </section>
</template>
