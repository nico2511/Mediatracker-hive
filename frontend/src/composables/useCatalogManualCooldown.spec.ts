import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";

import { useCatalogManualCooldown } from "./useCatalogManualCooldown";

describe("useCatalogManualCooldown", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("décrémente le cooldown et réactive le bouton", () => {
    const { syncFromStatus, cooldownRemaining, refreshDisabled } = useCatalogManualCooldown();
    syncFromStatus({ cooldown_remaining_seconds: 3 });
    expect(refreshDisabled.value).toBe(true);
    expect(cooldownRemaining.value).toBe(3);
    vi.advanceTimersByTime(3000);
    expect(cooldownRemaining.value).toBe(0);
    expect(refreshDisabled.value).toBe(false);
  });
});