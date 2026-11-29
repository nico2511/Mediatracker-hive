<script setup lang="ts">
import { inject } from "vue";
import MediaQuickView from "../../components/MediaQuickView.vue";
import { LIBRARY_PAGE_KEY } from "./libraryContext";

const {
  analyze,
  quick,
  quickFollow
} = inject(LIBRARY_PAGE_KEY)!;
</script>

<template>
<MediaQuickView :target="quick" :follow="quickFollow" @close="quick = null" @changed="analyze" />
</template>
