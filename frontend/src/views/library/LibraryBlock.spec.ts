import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import { ref } from "vue";

import LibraryJellyfinBlock from "./LibraryJellyfinBlock.vue";
import LibraryRecentMovesBlock from "./LibraryRecentMovesBlock.vue";
import { LIBRARY_PAGE_KEY } from "./libraryContext";

const blockShellProvide = {
  openLibraryBlock: ref<string | null>(null),
  sectionExpanded: () => true,
  toggleLibraryBlock: () => {},
  toggleSection: () => {},
};

const jellyfinProvide = {
  ...blockShellProvide,
  align: ref({
    scanning: false,
    message: "Prêt",
    auto_rename: false,
    synced_at: "2026-11-28T06:05:00+00:00",
    refreshed: 0,
    attaches: [],
    reidentifies: [],
    merges: [],
    orphans: [],
    cleaned_after_watch: [],
    holds: [],
    renames: [{ src: "/a", dest: "/b", blocked: null }],
    pushes: [],
  }),
  alignPendingCount: ref(1),
  alignStep: ref(0),
  applyAlignment: () => {},
  applyJellyfinRename: async () => {},
  busy: ref(false),
  jellyfinAlignVisible: ref(true),
  jellyfinBlockSummary: ref("1 renommage"),
  jellyfinOpenRenames: ref(1),
  refreshJellyfin: async () => {},
};

const recentProvide = {
  ...blockShellProvide,
  busy: ref(false),
  recentBatches: ref([
    {
      id: 1,
      kind: "move",
      kind_label: "Déplacement",
      title: "Démo",
      detail: "1 déplacement",
      trash_count: 0,
      move_count: 1,
      created_at: "2020-01-01T12:00:00+00:00",
      undone_at: null,
      can_undo: true,
    },
  ]),
  recentMovesCount: ref(1),
  recentMovesSummary: ref("1 lot"),
  renameId: ref(null as number | null),
  undoRecentBatch: async () => {},
  undoRename: async () => {},
};

describe("LibraryBlock", () => {
  it("rend Alignement Jellyfin et Derniers déplacements dans le DOM", () => {
    const jellyfin = mount(LibraryJellyfinBlock, {
      global: {
        stubs: { RouterLink: { template: "<a><slot /></a>" } },
        provide: { [LIBRARY_PAGE_KEY as symbol]: jellyfinProvide },
      },
    });
    expect(jellyfin.find('[data-library-block="align"]').exists()).toBe(true);
    expect(jellyfin.text()).toContain("Alignement Jellyfin");

    const recent = mount(LibraryRecentMovesBlock, {
      global: { provide: { [LIBRARY_PAGE_KEY as symbol]: recentProvide } },
    });
    expect(recent.find('[data-library-block="recent-moves"]').exists()).toBe(true);
    expect(recent.text()).toContain("Derniers déplacements");
  });

  it("un lot corbeille seule n'affiche ni Annulé ni Annuler ce lot", () => {
    const trashOnly = mount(LibraryRecentMovesBlock, {
      global: {
        provide: {
          [LIBRARY_PAGE_KEY as symbol]: {
            ...recentProvide,
            recentBatches: ref([
              {
                id: 2,
                kind: "regroup",
                kind_label: "Regroupement",
                title: "Lot exemple",
                detail: "1 à la corbeille (restaure dans Réglages › Corbeille)",
                trash_count: 1,
                move_count: 0,
                created_at: "2020-01-01T12:00:00+00:00",
                undone_at: null,
                can_undo: false,
              },
            ]),
            recentMovesSummary: ref("dernier lot : 12:00"),
          },
        },
      },
    });
    expect(trashOnly.text()).toContain("restaure dans Réglages › Corbeille");
    expect(trashOnly.text()).not.toContain("Annuler ce lot");
    expect(trashOnly.find(".badge.muted").exists()).toBe(false);
    expect(trashOnly.text()).not.toContain("annulable");
  });
});