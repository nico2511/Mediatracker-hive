import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";

const apiMock = vi.hoisted(() => vi.fn());
const fetchSettingsMock = vi.hoisted(() => vi.fn());

vi.mock("../api", () => ({
  api: (...args: unknown[]) => apiMock(...args),
  userFacingApiError: (_err: unknown, fallback: string) => fallback,
}));

vi.mock("../settings", () => ({
  fetchSettings: (...args: unknown[]) => fetchSettingsMock(...args),
}));

vi.mock("../components/PosterCard.vue", () => ({
  default: { template: "<div />" },
}));
vi.mock("../components/MediaQuickView.vue", () => ({
  default: { template: "<span />" },
}));
vi.mock("../components/StatusIcon.vue", () => ({
  default: { template: "<span />" },
}));

import TmdbCatalogView from "./TmdbCatalogView.vue";

beforeEach(() => {
  apiMock.mockReset();
  fetchSettingsMock.mockReset();
  fetchSettingsMock.mockResolvedValue({
    settings: [{ key: "catalog_wawacity_enabled", value: true }],
  });
  apiMock.mockImplementation(async (url: string) => {
    if (url.includes("/tmdb-trial/browse")) {
      return {
        items: [],
        total: 0,
        page: 1,
        genres: [],
        years: [],
        providers: [],
      };
    }
    if (url.includes("/catalog/status")) {
      return {
        last_refresh_at: null,
        cooldown_remaining_seconds: 0,
        wawacity_enabled: true,
        next_manual_refresh_at: null,
        manual_refresh_cooldown_seconds: 900,
      };
    }
    if (url.includes("/catalog?")) {
      return { items: [], total: 0, last_refresh_at: null };
    }
    return {};
  });
});

describe("TmdbCatalogView", () => {
  it("charge la page films TMDB avec filtre release_kind", async () => {
    const wrapper = mount(TmdbCatalogView, { props: { mediaType: "film" } });
    await flushPromises();
    expect(wrapper.text()).toContain("Derniers films");
    const url = String(apiMock.mock.calls.find((call) => String(call[0]).includes("tmdb-trial"))?.[0] ?? "");
    expect(url).toContain("/api/v1/tmdb-trial/browse");
    expect(url).toContain("release_kind=streaming");
    expect(url).toContain("sort=recent");
  });

  it("affiche les onglets TMDB et Wawacity quand le réglage est actif", async () => {
    const wrapper = mount(TmdbCatalogView, { props: { mediaType: "film" } });
    await flushPromises();
    expect(wrapper.find('[data-testid="nouveautes-tabs"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="nouveautes-tab-wawacity"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="nouveautes-tab-tmdb"]').exists()).toBe(true);
  });

  it("masque l’onglet Wawacity quand le réglage est désactivé", async () => {
    fetchSettingsMock.mockResolvedValue({
      settings: [{ key: "catalog_wawacity_enabled", value: false }],
    });
    const wrapper = mount(TmdbCatalogView, { props: { mediaType: "series" } });
    await flushPromises();
    expect(wrapper.find('[data-testid="nouveautes-tabs"]').exists()).toBe(false);
  });

  it("grise Actualiser Wawacity pendant le cooldown", async () => {
    apiMock.mockImplementation(async (url: string) => {
      if (url.includes("/catalog/status")) {
        return {
          last_refresh_at: null,
          cooldown_remaining_seconds: 90,
          wawacity_enabled: true,
          next_manual_refresh_at: null,
          manual_refresh_cooldown_seconds: 900,
        };
      }
      if (url.includes("/catalog?")) {
        return { items: [], total: 0, last_refresh_at: null };
      }
      if (url.includes("/tmdb-trial/browse")) {
        return { items: [], total: 0, page: 1, genres: [], years: [], providers: [] };
      }
      return {};
    });
    const wrapper = mount(TmdbCatalogView, { props: { mediaType: "series" } });
    await flushPromises();
    await wrapper.find('[data-testid="nouveautes-tab-wawacity"]').trigger("click");
    await flushPromises();
    const btn = wrapper.find('[data-testid="wawacity-refresh"]');
    expect((btn.element as HTMLButtonElement).disabled).toBe(true);
    expect(btn.text()).toMatch(/min\)/);
  });

  it("charge l’onglet Wawacity pour les séries", async () => {
    const wrapper = mount(TmdbCatalogView, { props: { mediaType: "series" } });
    await flushPromises();
    await wrapper.find('[data-testid="nouveautes-tab-wawacity"]').trigger("click");
    await flushPromises();
    const call = apiMock.mock.calls.find((c) => String(c[0]).includes("/api/v1/catalog?"));
    expect(call?.[0]).toContain("type=series");
  });

  it("conserve le texte d’aide TMDB d’origine", async () => {
    const wrapper = mount(TmdbCatalogView, { props: { mediaType: "film" } });
    await flushPromises();
    expect(wrapper.text()).toContain("Grille TMDB uniquement");
  });
});