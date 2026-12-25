import { flushPromises, mount } from "@vue/test-utils";
import { describe, expect, it, vi, beforeEach } from "vitest";

const apiMock = vi.hoisted(() => vi.fn());

vi.mock("../api", () => ({
  api: (...args: unknown[]) => apiMock(...args),
  userFacingApiError: (_err: unknown, fallback: string) => fallback,
}));

vi.mock("./StatusIcon.vue", () => ({
  default: { template: "<span />" },
}));

import HomeTechnicalFooter from "./HomeTechnicalFooter.vue";

beforeEach(() => {
  apiMock.mockReset();
  apiMock.mockImplementation(async (url: string) => {
    if (url.includes("/health/components")) {
      return { status: "ok", components: [] };
    }
    if (url.includes("/health/disk")) {
      return { volumes: [{ total_bytes: 100, used_bytes: 40 }] };
    }
    if (url.includes("/catalog/status")) {
      return {
        last_refresh_at: "2026-01-01T10:00:00Z",
        next_refresh_at: null,
        last_error: null,
        wawacity_enabled: true,
        cooldown_remaining_seconds: 120,
        next_manual_refresh_at: null,
      };
    }
    return {};
  });
});

describe("HomeTechnicalFooter", () => {
  it("masque la ligne catalogue quand Wawacity est désactivé", async () => {
    apiMock.mockImplementation(async (url: string) => {
      if (url.includes("/catalog/status")) {
        return {
          last_refresh_at: null,
          wawacity_enabled: false,
          cooldown_remaining_seconds: 0,
        };
      }
      if (url.includes("/health/components")) {
        return { status: "ok", components: [] };
      }
      if (url.includes("/health/disk")) {
        return { volumes: [] };
      }
      return {};
    });
    const wrapper = mount(HomeTechnicalFooter, { props: { active: [], failed: [] } });
    await flushPromises();
    expect(wrapper.find('[data-testid="home-catalog-row"]').exists()).toBe(false);
  });

  it("grise Actualiser pendant le cooldown", async () => {
    const wrapper = mount(HomeTechnicalFooter, { props: { active: [], failed: [] } });
    await flushPromises();
    const btn = wrapper.find('[data-testid="home-catalog-refresh"]');
    expect(btn.exists()).toBe(true);
    expect((btn.element as HTMLButtonElement).disabled).toBe(true);
    expect(btn.text()).toMatch(/min\)/);
  });
});