import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";

import SettingsBibliothequeSection from "./SettingsBibliothequeSection.vue";

const apiMock = vi.hoisted(() => vi.fn());
const fetchSettingsMock = vi.hoisted(() => vi.fn());
const patchSettingsMock = vi.hoisted(() => vi.fn());

vi.mock("../../api", () => ({
  api: apiMock,
  userFacingApiError: (_e: unknown, f: string) => f,
}));
vi.mock("../../settings", () => ({
  fetchSettings: fetchSettingsMock,
  patchSettings: patchSettingsMock,
}));
vi.mock("vue-router", () => ({
  RouterLink: { props: ["to"], template: '<a :href="typeof to === \'string\' ? to : to.path"><slot /></a>' },
}));

describe("SettingsBibliothequeSection", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    apiMock.mockResolvedValue({
      media_dir: "/data/media",
      movies_dir: "/data/media/Films",
      series_dir: "/data/media/Series",
      downloads_dir: "/data/downloads",
      warning: null,
    });
    fetchSettingsMock.mockResolvedValue({
      settings: [
        { key: "library_scan_enabled", value: true },
        { key: "library_scan_interval_hours", value: 24 },
        { key: "library_auto_follow", value: false },
        { key: "jellyfin_auto_rename", value: false },
        { key: "incomplete_cleanup_enabled", value: false },
        { key: "media_dir", value: "/data/media" },
      ],
    });
    patchSettingsMock.mockResolvedValue({});
  });

  it("affiche le format lecture seule et les liens scan / corbeille", async () => {
    const wrapper = mount(SettingsBibliothequeSection);
    await flushPromises();
    expect(wrapper.find("[data-bibliotheque-naming]").exists()).toBe(true);
    expect(wrapper.text()).toContain("Entrée Film A");
    expect(wrapper.find('a[href="/reglages/scan"]').exists()).toBe(true);
    expect(wrapper.find('a[href="/reglages/corbeille"]').exists()).toBe(true);
  });

  it("enregistre les clés bibliothèque sans renommer", async () => {
    const wrapper = mount(SettingsBibliothequeSection);
    await flushPromises();
    await wrapper.find("form").trigger("submit.prevent");
    await flushPromises();
    const patch = patchSettingsMock.mock.calls[0]?.[0] as { values: Record<string, unknown> };
    expect(patch.values.library_scan_enabled).toBe(true);
    expect(patch.values.jellyfin_auto_rename).toBe(false);
    expect(patch.values.incomplete_cleanup_enabled).toBe(false);
  });

  it("traite jellyfin_auto_rename absent comme désactivé", async () => {
    fetchSettingsMock.mockResolvedValue({
      settings: [{ key: "library_scan_interval_hours", value: 12 }],
    });
    const wrapper = mount(SettingsBibliothequeSection);
    await flushPromises();
    const toggle = wrapper.find("[data-bibliotheque-jellyfin] input[type=checkbox]");
    expect((toggle.element as HTMLInputElement).checked).toBe(false);
  });
});