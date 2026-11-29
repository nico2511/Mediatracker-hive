<script setup lang="ts">
import { inject } from "vue";

import LibraryBlock from "./LibraryBlock.vue";
import LibraryContentTab from "./LibraryContentTab.vue";
import LibraryEtatAutomations from "./LibraryEtatAutomations.vue";
import LibraryStatusMessages from "./LibraryStatusMessages.vue";
import { LIBRARY_PAGE_KEY } from "./libraryContext";

const {
  activeTab,
  automationsMeta,
  etatAutomationsSummary,
  etatContenuCount,
  etatSummaryCards,
  verifyAllFetchError,
  verifyAllProgressPercent,
  verifyAllResultActionsLine,
  verifyAllResultHeadline,
  verifyAllRunning,
  verifyAllSummary,
} = inject(LIBRARY_PAGE_KEY)!;
</script>

<template>
  <div v-show="activeTab === 'etat'" class="library-tab-panel stack" data-library-tab-panel="etat">
    <LibraryStatusMessages />

    <div class="library-etat-cards">
      <p class="library-etat-card"><strong>{{ etatSummaryCards.films }}</strong> Films OK</p>
      <p class="library-etat-card"><strong>{{ etatSummaryCards.series }}</strong> Séries OK</p>
      <p class="library-etat-card"><strong>{{ etatSummaryCards.pending }}</strong> à traiter</p>
    </div>

    <LibraryBlock
      block-id="etat-analysis"
      title="Dernière analyse et automatismes"
      :summary="etatAutomationsSummary || 'Automatismes en attente'"
      :count="(automationsMeta?.total_count ?? 0) + 1"
    >
      <LibraryEtatAutomations />
      <article
        v-if="verifyAllRunning || verifyAllSummary"
        class="panel stack library-verify"
        data-verify-all-panel
      >
        <template v-if="verifyAllRunning">
          <p class="library-verify-status icon-line">
            <span class="health-dot health-dot-muted" aria-hidden="true" />
            <strong>Vérification en cours</strong>
          </p>
          <span class="track library-verify-track" aria-hidden="true">
            <span class="fill" :style="{ width: `${verifyAllProgressPercent}%` }" />
          </span>
        </template>
        <template v-else-if="verifyAllSummary">
          <p class="library-verify-status icon-line success-line">
            <span class="health-dot health-dot-ok" aria-hidden="true" />
            <span>{{ verifyAllResultHeadline }}</span>
          </p>
          <p v-if="verifyAllResultActionsLine" class="hint">{{ verifyAllResultActionsLine }}</p>
        </template>
      </article>
      <p v-if="verifyAllFetchError" class="error">{{ verifyAllFetchError }}</p>
    </LibraryBlock>

    <LibraryBlock
      block-id="etat-content"
      title="Contenu"
      :summary="`${etatSummaryCards.films} Films OK · ${etatSummaryCards.series} Séries OK · lecture seule`"
      :count="etatContenuCount"
    >
      <LibraryContentTab embedded />
    </LibraryBlock>

    <LibraryBlock block-id="etat-links" title="Liens utiles" summary="Import d'historique, réglages" :count="0">
      <ul class="entry-list">
        <li>
          <router-link to="/bibliotheque/importer-historique">Import d'historique Jellyfin</router-link>
        </li>
        <li><router-link to="/reglages">Réglages</router-link></li>
      </ul>
    </LibraryBlock>
  </div>
</template>