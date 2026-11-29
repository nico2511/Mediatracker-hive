import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import { ref } from "vue";

import LibraryJellyfinBlock from "./LibraryJellyfinBlock.vue";
import { LIBRARY_PAGE_KEY } from "./libraryContext";

function mountJellyfin(alignStep = 0) {
  return mount(LibraryJellyfinBlock, {
    global: {
      stubs: { RouterLink: { template: "<a><slot /></a>" } },
      provide: {
        [LIBRARY_PAGE_KEY as symbol]: {
          openLibraryBlock: ref(null),
          sectionExpanded: () => true,
          toggleLibraryBlock: () => {},
          toggleSection: () => {},
          align: ref({
            scanning: false,
            message: "Prêt",
            auto_rename: false,
            synced_at: "2026-11-28T06:05:00+00:00",
            refreshed: 2,
            attaches: [],
            reidentifies: [{ media_id: 1, title: "Série exemple D", from_tmdb: 900004, to_tmdb: 900005 }],
            merges: [{ title: "Série exemple F" }],
            orphans: [],
            cleaned_after_watch: [],
            holds: [],
            renames: [{ src: "/a", dest: "/b", blocked: null }],
            pushes: [],
          }),
          alignPendingCount: ref(2),
          alignStep: ref(alignStep),
          applyAlignment: () => {},
          applyJellyfinRename: async () => {},
          busy: ref(false),
          jellyfinAlignVisible: ref(true),
          jellyfinBlockSummary: ref("2 changements proposés · renommage automatique désactivé"),
          jellyfinOpenRenames: ref(1),
          refreshJellyfin: async () => {},
        },
      },
    },
  });
}

describe("LibraryJellyfinBlock", () => {
  it("affiche deux étapes et le pied de bloc", () => {
    const wrapper = mountJellyfin(0);
    expect(wrapper.find('[data-jellyfin-step="1"]').exists()).toBe(true);
    expect(wrapper.find('[data-jellyfin-step="2"]').exists()).toBe(true);
    expect(wrapper.text()).toContain("Mettre les fiches à jour d'après Jellyfin");
    expect(wrapper.text()).toContain("Renommer les fichiers pour Jellyfin");
    expect(wrapper.find('[data-align-step="range"]').attributes("disabled")).toBeDefined();
    expect(wrapper.find("[data-jellyfin-footer]").text()).toContain("Relire tout Jellyfin");
    expect(wrapper.text()).not.toContain("Terminé");
  });

  it("active l'étape 2 après l'étape 1", () => {
    const wrapper = mountJellyfin(1);
    expect(wrapper.find('[data-jellyfin-step="2"].is-locked').exists()).toBe(false);
    expect(wrapper.find('[data-align-step="range"]').attributes("disabled")).toBeUndefined();
  });
});