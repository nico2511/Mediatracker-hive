import { computed, onUnmounted, ref } from "vue";

export interface CatalogCooldownStatus {
  cooldown_remaining_seconds?: number;
  next_manual_refresh_at?: string | null;
}

export function useCatalogManualCooldown() {
  const cooldownRemaining = ref(0);
  let timer: ReturnType<typeof setInterval> | null = null;

  function stopTimer() {
    if (timer !== null) {
      clearInterval(timer);
      timer = null;
    }
  }

  function recomputeRemaining() {
    if (cooldownRemaining.value <= 0) {
      stopTimer();
    }
  }

  function ensureTimer() {
    if (timer !== null || cooldownRemaining.value <= 0) {
      return;
    }
    timer = setInterval(() => {
      if (cooldownRemaining.value > 0) {
        cooldownRemaining.value -= 1;
      }
      recomputeRemaining();
    }, 1000);
  }

  function syncFromStatus(status: CatalogCooldownStatus | null | undefined) {
    if (!status) {
      cooldownRemaining.value = 0;
      stopTimer();
      return;
    }
    let remaining = Math.max(0, status.cooldown_remaining_seconds ?? 0);
    const nextIso = status.next_manual_refresh_at;
    if (nextIso) {
      const endMs = Date.parse(nextIso);
      if (!Number.isNaN(endMs)) {
        remaining = Math.max(remaining, Math.ceil((endMs - Date.now()) / 1000));
      }
    }
    cooldownRemaining.value = remaining;
    if (remaining > 0) {
      ensureTimer();
    } else {
      stopTimer();
    }
  }

  onUnmounted(stopTimer);

  const refreshDisabled = computed(() => cooldownRemaining.value > 0);

  function refreshLabel(busy: boolean, base = "Actualiser"): string {
    if (busy) {
      return "Actualisation…";
    }
    if (cooldownRemaining.value > 0) {
      const minutes = Math.ceil(cooldownRemaining.value / 60);
      return `${base} (${minutes} min)`;
    }
    return base;
  }

  return { cooldownRemaining, syncFromStatus, refreshDisabled, refreshLabel, stopTimer };
}