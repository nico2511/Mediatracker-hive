<script setup lang="ts">
import type { HiveMediaSummary } from "../hive/hiveBadges";

defineProps<{
  summary: HiveMediaSummary | undefined;
}>();
</script>

<template>
  <span v-if="summary?.shared" class="hive-list-badge tone-info">Partagé</span>
</template>