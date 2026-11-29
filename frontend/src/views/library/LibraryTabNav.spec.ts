import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import { ref } from "vue";

import LibraryTabNav from "./LibraryTabNav.vue";
import { LIBRARY_PAGE_KEY } from "./libraryContext";
import { LIBRARY_TABS } from "./types";

describe("LibraryTabNav", () => {
  it("affiche les trois onglets et le compteur", async () => {
    const activeTab = ref<"a-traiter" | "nettoyage" | "etat">("a-traiter");
    const wrapper = mount(LibraryTabNav, {
      global: {
        provide: {
          [LIBRARY_PAGE_KEY as symbol]: {
            LIBRARY_TABS,
            activeTab,
            setLibraryTab: (tab: typeof activeTab.value) => {
              activeTab.value = tab;
            },
            tabCount: (tab: (typeof LIBRARY_TABS)[number]["id"]) => (tab === "etat" ? 2 : 0),
          },
        },
      },
    });
    expect(wrapper.find('[data-library-tab="a-traiter"]').exists()).toBe(true);
    expect(wrapper.find('[data-library-tab="nettoyage"]').exists()).toBe(true);
    expect(wrapper.find('[data-library-tab="etat"]').exists()).toBe(true);
    expect(wrapper.text()).toContain("État · 2");
    await wrapper.find('[data-library-tab="nettoyage"]').trigger("click");
    expect(activeTab.value).toBe("nettoyage");
  });
});