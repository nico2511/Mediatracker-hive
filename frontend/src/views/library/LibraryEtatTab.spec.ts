import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import { ref } from "vue";

import LibraryEtatTab from "./LibraryEtatTab.vue";
import { LIBRARY_PAGE_KEY } from "./libraryContext";

function etatProvide(overrides: Record<string, unknown> = {}) {
  return {
    activeTab: ref("etat"),
    automationsMeta: ref({ active_count: 2, total_count: 6, last_scan_at: null }),
    etatAutomationsSummary: ref("Lecture en attente · 7 automatismes (2 actifs)"),
    etatContenuCount: ref(0),
    etatSummaryCards: ref({ films: 0, series: 0, pending: 0 }),
    verifyAllFetchError: ref(""),
    verifyAllProgressPercent: ref(0),
    verifyAllResultActionsLine: ref(""),
    verifyAllResultHeadline: ref(""),
    verifyAllRunning: ref(false),
    verifyAllSummary: ref(null),
    automations: ref([]),
    busy: ref(false),
    openLibraryScanConfirm: () => {},
    scanLibraryBusy: ref(false),
    startVerifyAll: () => {},
    verifyAllButtonDisabled: ref(false),
    verifyAllButtonLabel: ref("Lancer"),
    verifyAllStarting: ref(false),
    verifyAllProgressLine: ref(""),
    error: ref(""),
    message: ref("Scan du disque lancé."),
    ...overrides,
  };
}

describe("LibraryEtatTab", () => {
  it("affiche le message de statut sur le panneau État", () => {
    const wrapper = mount(LibraryEtatTab, {
      global: {
        stubs: {
          RouterLink: { template: "<a><slot /></a>" },
          LibraryContentTab: { template: "<div />" },
          LibraryEtatAutomations: { template: "<div />" },
          LibraryBlock: { template: "<div class=\"library-block\"><slot /></div>" },
        },
        provide: { [LIBRARY_PAGE_KEY as symbol]: etatProvide() },
      },
    });
    expect(wrapper.find('[data-library-tab-panel="etat"] [data-library-status-message]').text()).toBe(
      "Scan du disque lancé.",
    );
  });
});