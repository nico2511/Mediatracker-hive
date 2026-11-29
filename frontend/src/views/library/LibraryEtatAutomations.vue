<script setup lang="ts">
import { inject } from "vue";

import StatusIcon from "../../components/StatusIcon.vue";
import { formatAutomationSchedule } from "./libraryAutomationFormat";
import { LIBRARY_PAGE_KEY } from "./libraryContext";

import type { LibraryAutomation } from "./libraryTypes";

function schedule(row: LibraryAutomation) {
  return formatAutomationSchedule(row);
}

const {
  automations,
  busy,
  openLibraryScanConfirm,
  scanLibraryBusy,
  startVerifyAll,
  verifyAllButtonDisabled,
  verifyAllButtonLabel,
  verifyAllRunning,
  verifyAllStarting,
  verifyAllSummary,
  verifyAllProgressLine,
} = inject(LIBRARY_PAGE_KEY)!;
</script>

<template>
  <ul class="entry-list library-automations-list" data-library-automations>
    <template v-for="row in automations" :key="row.id">
      <li class="library-automation-row">
        <div class="entry-main">
          <span class="entry-copy">
            <strong>{{ row.label }}</strong>
            <template v-if="row.id === 'trash'">
              <span v-if="row.info_line" class="hint">{{ row.info_line }}</span>
              <span class="hint">{{ row.description }}</span>
            </template>
            <template v-else>
              <span class="hint">{{ row.description }}</span>
              <span v-if="schedule(row).lastLine || schedule(row).nextLine" class="hint">
                <template v-if="schedule(row).lastLine">{{ schedule(row).lastLine }}</template>
                <template v-if="schedule(row).lastLine && schedule(row).nextLine"> · </template>
                <template v-if="schedule(row).nextLine">{{ schedule(row).nextLine }}</template>
              </span>
            </template>
          </span>
        </div>
        <div class="entry-side stack library-automation-side">
          <span class="badge" :class="{ muted: !row.active }">{{ row.badge }}</span>
          <RouterLink class="linkish" :to="row.settings_href">{{ row.settings_label }}</RouterLink>
        </div>
      </li>
      <li v-if="row.id === 'disk-scan'" class="library-automation-row" data-library-scan-manual>
        <div class="entry-main">
          <span class="entry-copy">
            <strong>Scan du disque (manuel)</strong>
            <span class="hint">Relit les dossiers films et séries · aucun fichier n'est supprimé</span>
          </span>
        </div>
        <div class="entry-side library-automation-side">
          <button
            type="button"
            data-library-scan-now
            :disabled="scanLibraryBusy || busy"
            @click="openLibraryScanConfirm"
          >
            Scanner maintenant
          </button>
        </div>
      </li>
    </template>
    <li class="library-automation-row" data-verify-all-row>
      <div class="entry-main">
        <span class="entry-copy">
          <strong>Réparer toutes les fiches</strong>
          <span class="hint">
            Disque, réanalyse, sources, Jellyfin pour chaque fiche suivie
          </span>
          <span v-if="verifyAllRunning" class="hint">{{ verifyAllProgressLine }}</span>
        </span>
      </div>
      <div class="entry-side library-automation-side">
        <span v-if="verifyAllSummary" class="badge muted">Terminé</span>
        <button
          type="button"
          data-verify-all-start
          class="primary"
          :disabled="verifyAllButtonDisabled || busy"
          @click="startVerifyAll()"
        >
          <StatusIcon name="refresh" label="Réparer toutes les fiches" :spin="verifyAllRunning || verifyAllStarting" />
          {{ verifyAllButtonLabel }}
        </button>
      </div>
    </li>
  </ul>
</template>