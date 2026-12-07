<script setup lang="ts">
import { computed } from "vue";

import { tmdbRatingCardAriaLabel, tmdbRatingLabel, tmdbVoteCountPhrase } from "../tmdbRatingLabel";

const props = defineProps<{
  voteAverage?: number | null;
  voteCount?: number | null;
}>();

const score = computed(() => tmdbRatingLabel(props.voteAverage ?? null));
const votePhrase = computed(() => tmdbVoteCountPhrase(props.voteCount ?? null));
const ariaLabel = computed(() => {
  const base = tmdbRatingCardAriaLabel(props.voteAverage ?? null);
  if (!base) {
    return "";
  }
  if (votePhrase.value) {
    return `${base} (${votePhrase.value})`;
  }
  return base;
});
</script>

<template>
  <span class="tmdb-rating-card-line hint" :class="{ 'tmdb-rating-card-line--placeholder': !score }">
    <template v-if="score">
      <span class="visually-hidden">{{ ariaLabel }}</span>
      <span class="tmdb-rating-card-visible" aria-hidden="true">
        <span class="tmdb-rating-star">★</span>{{ " " }}{{ score }}
        <template v-if="votePhrase"><span class="tmdb-rating-card-votes"> · {{ votePhrase }}</span></template>
      </span>
    </template>
  </span>
</template>