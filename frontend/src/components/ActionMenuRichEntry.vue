<script setup lang="ts">
import StatusIcon from "./StatusIcon.vue";

defineOptions({ inheritAttrs: false });

withDefaults(
  defineProps<{
    icon: string;
    iconLabel: string;
    title: string;
    description: string;
    danger?: boolean;
    disabled?: boolean;
    spin?: boolean;
    primary?: boolean;
  }>(),
  {
    danger: false,
    disabled: false,
    spin: false,
    primary: false,
  },
);

defineEmits<{
  click: [event: MouseEvent];
}>();
</script>

<template>
  <div class="action-menu-rich-block" :class="{ 'is-danger': danger }" role="none">
    <button
      type="button"
      class="action-menu-item action-menu-rich-btn"
      :class="{ danger, primary }"
      role="menuitem"
      :disabled="disabled"
      v-bind="$attrs"
      @click="$emit('click', $event)"
    >
      <StatusIcon :name="icon" :label="iconLabel" :spin="spin" />
      <span class="action-menu-rich-copy">
        <span class="action-menu-rich-label">{{ title }}</span>
        <span class="hint action-menu-rich-hint">{{ description }}</span>
      </span>
    </button>
  </div>
</template>

<style scoped>
.action-menu-rich-block {
  margin: 0.2rem 0.35rem;
  padding: 0.15rem;
  border-radius: 8px;
  background: rgba(231, 230, 227, 0.05);
}

.action-menu-rich-block.is-danger {
  background: color-mix(in srgb, var(--danger) 14%, transparent);
}

.action-menu-rich-btn {
  flex-direction: row;
  align-items: flex-start;
}

.action-menu-rich-copy {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  min-width: 0;
}

.action-menu-rich-label {
  font-weight: 600;
}

.action-menu-rich-hint {
  font-size: 0.8125rem;
  line-height: 1.35;
  font-weight: 400;
}

.action-menu-rich-block.is-danger .action-menu-rich-hint {
  color: color-mix(in srgb, var(--danger) 72%, var(--muted));
}

.action-menu-rich-btn.danger :deep(.status-icon) {
  color: var(--danger);
}
</style>