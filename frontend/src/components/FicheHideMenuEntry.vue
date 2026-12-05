<script setup lang="ts">
import ActionMenuRichEntry from "./ActionMenuRichEntry.vue";

defineEmits<{
  hide: [];
}>();
</script>

<template>
  <ActionMenuRichEntry
    icon="hide"
    icon-label="Masquer la fiche"
    title="Masquer la fiche"
    description="Retirée de Médias, de l'Accueil et des suggestions. Rien n'est supprimé."
    @click="$emit('hide')"
  />
</template>