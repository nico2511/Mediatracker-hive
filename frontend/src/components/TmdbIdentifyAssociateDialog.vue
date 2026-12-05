<script setup lang="ts">
import { computed, ref, watch } from "vue";

import TmdbPosterImg from "./TmdbPosterImg.vue";
import type { TmdbIdentifyCandidate } from "../tmdbIdentify/types";
import { mediaKind } from "../labels";
import { mediaOriginLabel } from "../tmdbIdentify/originLabel";

const props = defineProps<{
  open: boolean;
  recordTitle: string;
  recordYear: number | null;
  recordType: string;
  recordProgress?: string | null;
  recordFollowOrigin?: string | null;
  candidate: TmdbIdentifyCandidate | null;
  blockedOwnerTitle?: string | null;
  busy?: boolean;
}>();

const emit = defineEmits<{
  cancel: [];
  confirm: [];
}>();

const acknowledgeGap = ref(false);

const delta = computed(() => props.candidate?.year_delta ?? null);
const withinTolerance = computed(() => {
  if (props.blockedOwnerTitle) {
    return false;
  }
  if (props.candidate?.proposed) {
    return true;
  }
  const d = delta.value;
  return d !== null && d !== undefined && Math.abs(d) <= 1;
});
const outOfTolerance = computed(
  () => !props.blockedOwnerTitle && props.candidate?.title_match && !withinTolerance.value && delta.value !== null,
);
const canConfirm = computed(() => {
  if (props.busy || !props.candidate) {
    return false;
  }
  if (props.blockedOwnerTitle) {
    return false;
  }
  if (outOfTolerance.value) {
    return acknowledgeGap.value;
  }
  return true;
});

watch(
  () => props.open,
  (value) => {
    if (value) {
      acknowledgeGap.value = false;
    }
  },
);

function formatYear(year: number | null): string {
  return year == null ? "—" : String(year);
}
</script>

<template>
  <Teleport to="body">
    <div
      v-if="open && candidate"
      class="dialog-backdrop"
      role="presentation"
      @click.self="!busy && emit('cancel')"
    >
      <div
        class="dialog panel tmdb-identify-assoc"
        data-testid="tmdb-identify-assoc-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="tmdb-identify-assoc-title"
      >
        <h2 id="tmdb-identify-assoc-title">Associer à TMDB ?</h2>
        <p class="hint">
          Vérifiez que c'est bien le même titre. L'association se fait seulement après votre clic.
        </p>

        <div class="tmdb-identify-assoc-grid">
          <article class="tmdb-identify-assoc-card">
            <p class="tmdb-identify-assoc-kicker">Votre fiche</p>
            <span class="tmdb-identify-assoc-poster-frame">
              <TmdbPosterImg thumb :url="null" :alt="recordTitle" :fallback="recordTitle.slice(0, 2)" />
            </span>
            <p class="tmdb-identify-assoc-title">{{ recordTitle }} ({{ formatYear(recordYear) }})</p>
            <p class="hint">{{ mediaKind(recordType) }} · {{ mediaOriginLabel(recordFollowOrigin) }}</p>
            <p v-if="recordProgress" class="hint">{{ recordProgress }}</p>
          </article>
          <article class="tmdb-identify-assoc-card">
            <p class="tmdb-identify-assoc-kicker">Candidat TMDB</p>
            <span class="tmdb-identify-assoc-poster-frame">
              <TmdbPosterImg
                thumb
                :url="candidate.poster_url"
                :alt="candidate.title"
                :fallback="candidate.title.slice(0, 2)"
              />
            </span>
            <p class="tmdb-identify-assoc-title">
              {{ candidate.title }} ({{ formatYear(candidate.year) }})
            </p>
            <p class="hint">TMDB {{ candidate.tmdb_id }} · {{ mediaKind(candidate.media_type) }}</p>
          </article>
        </div>

        <p
          v-if="blockedOwnerTitle"
          class="tmdb-identify-assoc-alert tmdb-identify-assoc-alert--danger"
          role="alert"
        >
          Déjà utilisé. La fiche « {{ blockedOwnerTitle }} » porte déjà TMDB {{ candidate.tmdb_id }}. L'association est
          bloquée : la fusion de fiches n'est pas proposée ici.
        </p>
        <p
          v-else-if="withinTolerance && delta !== null"
          class="tmdb-identify-assoc-alert tmdb-identify-assoc-alert--ok"
        >
          Écart d'année :
          <span v-if="delta === 0">même année</span>
          <span v-else>{{ delta > 0 ? `+${delta}` : delta }} an{{ Math.abs(delta) > 1 ? "s" : "" }}</span>
          · dans la tolérance (±1 an).
        </p>
        <p v-else-if="outOfTolerance" class="tmdb-identify-assoc-alert tmdb-identify-assoc-alert--warn" role="alert">
          Écart d'année :
          {{ candidate.year_label || "hors tolérance" }}
          · Ce n'est pas une proposition : à confirmer seulement si vous êtes sûr.
        </p>

        <ul class="tmdb-identify-assoc-bullets hint">
          <li>La fiche reçoit l'identifiant TMDB et les métadonnées (titre, année, affiche).</li>
          <li>Les épisodes peuvent être reconstruits depuis TMDB ; les « vus » importés sont conservés si possible.</li>
          <li>Aucun fichier n'est déplacé ni renommé.</li>
        </ul>

        <label v-if="outOfTolerance" class="check tmdb-identify-assoc-check">
          <input v-model="acknowledgeGap" type="checkbox" />
          Je confirme que c'est le même titre malgré l'écart d'année.
        </label>

        <div class="tmdb-identify-assoc-actions">
          <button type="button" :disabled="busy" @click="emit('cancel')">Annuler</button>
          <button
            type="button"
            class="primary"
            :disabled="!canConfirm"
            @click="emit('confirm')"
          >
            {{ outOfTolerance ? "Associer quand même" : "Associer cette fiche" }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.tmdb-identify-assoc {
  max-width: 52rem;
}
.tmdb-identify-assoc-grid {
  display: grid;
  gap: var(--space-4);
  margin-top: var(--space-4);
}
@media (min-width: 700px) {
  .tmdb-identify-assoc-grid {
    grid-template-columns: 1fr 1fr;
  }
}
.tmdb-identify-assoc-card {
  border: 1px solid var(--line);
  border-radius: var(--radius-md);
  padding: var(--space-3);
  background: var(--card-2);
}
.tmdb-identify-assoc-kicker {
  font-size: 0.75rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--muted);
  margin: 0 0 var(--space-2);
}
.tmdb-identify-assoc-poster-frame {
  display: block;
  width: 46px;
  height: 69px;
  margin-bottom: var(--space-2);
  overflow: hidden;
  border-radius: var(--radius-sm);
}
.tmdb-identify-assoc-poster-frame :deep(img) {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
  border-radius: var(--radius-sm);
}
.tmdb-identify-assoc-poster-frame :deep(.poster-fallback),
.tmdb-identify-assoc-poster-frame :deep(.poster-ghost) {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
  font-size: 0.65rem;
  line-height: 1;
  text-align: center;
  border-radius: var(--radius-sm);
  background: color-mix(in srgb, var(--muted) 22%, var(--card-2));
}
.tmdb-identify-assoc-title {
  font-weight: 600;
  margin: 0 0 var(--space-1);
}
.tmdb-identify-assoc-alert {
  margin: var(--space-4) 0 0;
  padding: var(--space-3);
  border-radius: var(--radius-sm);
}
.tmdb-identify-assoc-alert--ok {
  background: color-mix(in srgb, var(--ok) 18%, transparent);
}
.tmdb-identify-assoc-alert--warn {
  background: color-mix(in srgb, var(--warn) 20%, transparent);
}
.tmdb-identify-assoc-alert--danger {
  background: color-mix(in srgb, var(--danger) 20%, transparent);
}
.tmdb-identify-assoc-bullets {
  margin: var(--space-3) 0 0;
  padding-left: 1.1rem;
}
.tmdb-identify-assoc-check {
  display: block;
  margin-top: var(--space-3);
}
.tmdb-identify-assoc-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: var(--space-2);
  margin-top: var(--space-5);
}
</style>