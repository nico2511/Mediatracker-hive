import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { resetServiceStatusForTests } from "../composables/useServiceStatus";
import { setFixedRetentionForTests } from "../fixedRetention";

const apiMock = vi.hoisted(() => vi.fn());
const fetchSettingsMock = vi.hoisted(() => vi.fn());
const jellyfinConfiguredForTests = vi.hoisted(() => ({ value: true }));

vi.mock("../api", () => ({
  api: (...args: unknown[]) => apiMock(...args),
  userFacingApiError: (_err: unknown, fallback: string) => fallback,
}));
vi.mock("../settings", () => ({
  fetchSettings: () => fetchSettingsMock(),
}));

vi.mock("../components/MediaQuickView.vue", () => ({ default: { template: "<div />" } }));
vi.mock("../components/StatusIcon.vue", () => ({ default: { template: "<span />" } }));
vi.mock("../components/TmdbPosterImg.vue", () => ({ default: { template: "<span />" } }));
const routerReplace = vi.hoisted(() => vi.fn());
const routeQuery = vi.hoisted(() => ({ value: {} as Record<string, string> }));

vi.mock("vue-router", () => ({
  useRoute: () => ({ query: routeQuery.value }),
  useRouter: () => ({ replace: routerReplace }),
}));

import LibraryView from "./LibraryView.vue";

function serviceStatusResponse(url: string) {
  if (url === "/api/v1/integrations/alldebrid/account") {
    return { connected: true };
  }
  if (url === "/api/v1/settings/sources/status") {
    return { sources: [], download_ready: true };
  }
  if (url === "/api/v1/ha/update") {
    return { watchtower_configured: true };
  }
  return null;
}

function reviewSeries(overrides: Record<string, unknown>) {
  return {
    key: "series-calm",
    title: "Entrée Série A",
    year: 2001,
    tmdb_id: 900101,
    poster_url: null,
    media_type: "series",
    media_id: 101,
    followed: true,
    problem: null,
    duplicate: false,
    merge_hint: null,
    folders: [
      {
        path: "/library/series-a",
        name: "Series A",
        title: "Entrée Série A",
        year: 2001,
        media_type: "series",
        tmdb_id: 900101,
        file_count: 1,
        canonical: true,
        seasons: [],
      },
    ],
    merges: [],
    files: [],
    ...overrides,
  };
}

const emptyRegroup = {
  groups: [],
  unmatched: [],
  ambiguous: [],
  empty: [],
  loose: [],
  rename_id: null,
};

const emptyAlign = {
  scanning: false,
  progress: null,
  message: "Prêt",
  auto_rename: false,
  refreshed: 0,
  attaches: [],
  reidentifies: [],
  merges: [],
  orphans: [],
  cleaned_after_watch: [],
  holds: [],
  renames: [],
  pushes: [],
};

const emptyIncomplete = {
  files: [],
  moved: 0,
  folder_written_bytes: 0,
  folder_reserved_bytes: 0,
  total_written_bytes: 0,
};

const emptyLibraryBatches = { items: [] as unknown[] };

const emptyLibraryAutomations = {
  items: [
    {
      id: "disk-scan",
      label: "Scan du disque",
      description: "Passe complète",
      active: true,
      badge: "Actif",
      last_at: null,
      next_at: null,
      last_label: null,
      next_label: null,
      info_line: null,
      settings_href: "/reglages/bibliotheque",
      settings_label: "Réglages › Bibliothèque",
    },
  ],
  active_count: 1,
  total_count: 1,
  last_scan_at: null,
};

const oneIncompleteFile = {
  path: "/data/incomplete/demo.mkv",
  name: "demo.mkv",
  size: 1000,
  reason: "orphelin",
  written_bytes: 1000,
  reserved_bytes: 0,
  job_id: null,
  job_state: "",
  orphan: true,
};

beforeEach(() => {
  setFixedRetentionForTests({
    event_journal_days: 30,
    source_state_days: 30,
    metrics_history_days: 7,
    incomplete_orphan_keep_days: 5,
  });
});

describe("LibraryView — revue films / séries", () => {
  beforeEach(() => {
    apiMock.mockReset();
    fetchSettingsMock.mockReset();
    resetServiceStatusForTests();
    jellyfinConfiguredForTests.value = true;
    fetchSettingsMock.mockResolvedValue({
      settings: jellyfinConfiguredForTests.value
        ? [
            { key: "jellyfin_url", value: "http://jellyfin:8096" },
            { key: "jellyfin_api_key", value: "", set: true },
          ]
        : [{ key: "jellyfin_url", value: "" }, { key: "jellyfin_api_key", value: "", set: false }],
    });
    apiMock.mockImplementation(async (url: string) => {
      const status = serviceStatusResponse(url);
      if (status !== null) {
        return status;
      }
      if (url === "/api/v1/library/verify-all") {
        return { progress: { running: false, started_at: null, processed: 0, total: 0, batch: 0, stop_reason: null }, last_summary: null };
      }
      if (url === "/api/v1/library/review") {
        return {
          series: [
            reviewSeries({ key: "film-problem", media_type: "film", title: "Entrée Film P", problem: "mismatch", media_id: 201 }),
            reviewSeries({ key: "series-problem", media_type: "series", title: "Entrée Série P", problem: "duplicate", media_id: 202 }),
            reviewSeries({ key: "film-calm", media_type: "film", title: "Entrée Film C", media_id: 301 }),
            reviewSeries({ key: "series-calm", media_type: "series", title: "Entrée Série C", media_id: 302 }),
          ],
          empty: [],
          mismatch: 0,
          duplicate_folders: 0,
          unmatched: 0,
          empty_count: 0,
        };
      }
      if (url === "/api/v1/library/regroup") {
        return emptyRegroup;
      }
      if (url === "/api/v1/library/jellyfin") {
        return emptyAlign;
      }
      if (url === "/api/v1/library/incomplete") {
        return emptyIncomplete;
      }
      if (url === "/api/v1/library/batches") {
        return emptyLibraryBatches;
      }
      if (url === "/api/v1/library/automations") {
        return emptyLibraryAutomations;
      }
      if (url === "/api/v1/media") {
        return { items: [] };
      }
      throw new Error(`unexpected api ${url}`);
    });
  });

  it("sépare films et séries, onglets et en-tête disque", async () => {
    const wrapper = mount(LibraryView, {
      global: {
        components: {
          RouterLink: { template: "<a><slot /></a>" },
        },
      },
    });
    await flushPromises();

    const text = wrapper.text();
    expect(text).toContain("Fichiers sur le disque uniquement");
    expect(text).toContain("À ranger");
    expect(text).toContain("État");
    expect(text).toContain("À traiter");
    expect(text).not.toContain("Importer l'historique");
    expect(text).not.toContain("Séries sans problème");
    expect(wrapper.find('[data-library-block="align"]').exists()).toBe(true);
    expect(wrapper.text()).toContain("Alignement Jellyfin");
    expect(wrapper.find('[data-library-block="recent-moves"]').exists()).toBe(true);
    expect(wrapper.text()).toContain("Derniers déplacements");

    const aRangerToggle = wrapper.find('[data-library-block-toggle="a-ranger"]');
    expect(aRangerToggle.exists()).toBe(true);
    await aRangerToggle.trigger("click");
    await flushPromises();

    const aRangerList = wrapper.find("[data-library-a-ranger-list]");
    expect(aRangerList.text()).toContain("Entrée Film P");
    expect(aRangerList.text()).toContain("Entrée Série P");

    await wrapper.find('[data-library-tab="etat"]').trigger("click");
    await flushPromises();
    const contentBlock = wrapper.find('[data-library-block="etat-content"]');
    expect(contentBlock.exists()).toBe(true);
    await wrapper.find('[data-library-block-toggle="etat-content"]').trigger("click");
    await flushPromises();
    const contentList = wrapper.find("[data-library-content-list]");
    expect(contentList.exists()).toBe(true);
    expect(contentList.text()).toContain("Entrée Film C");
    expect(contentList.text()).toContain("Entrée Série C");
    expect(contentList.findAll("a").length).toBeGreaterThan(0);
    expect(wrapper.find("[data-library-content-pagination]").exists()).toBe(true);
    expect(wrapper.find('[data-library-content-filter="all"]').exists()).toBe(true);
    expect(wrapper.text()).toContain("Films OK");
    expect(wrapper.text()).toContain("Séries OK");
    expect(wrapper.find('[data-library-block="etat-analysis"]').exists()).toBe(true);
    expect(wrapper.text()).toContain("Réparer toutes les fiches");
    expect(wrapper.find('[data-library-block="etat-links"]').exists()).toBe(true);
    expect(wrapper.text()).toContain("Liens utiles");

    expect(text).toMatch(/à traiter/);
    expect(wrapper.find("[data-library-analyze]").exists()).toBe(true);
    expect(wrapper.text()).toContain("Actualiser");
  });
});

describe("LibraryView — alignement Jellyfin", () => {
  beforeEach(() => {
    apiMock.mockReset();
    fetchSettingsMock.mockReset();
    resetServiceStatusForTests();
    jellyfinConfiguredForTests.value = false;
    fetchSettingsMock.mockResolvedValue({
      settings: [
        { key: "jellyfin_url", value: "" },
        { key: "jellyfin_api_key", value: "", set: false },
      ],
    });
    apiMock.mockImplementation(async (url: string) => {
      const status = serviceStatusResponse(url);
      if (status !== null) {
        return status;
      }
      if (url === "/api/v1/library/verify-all") {
        return { progress: { running: false, started_at: null, processed: 0, total: 0, batch: 0, stop_reason: null }, last_summary: null };
      }
      if (url === "/api/v1/library/review") {
        return {
          series: [reviewSeries({ key: "series-calm", media_type: "series", title: "Entrée Série C", media_id: 302 })],
          empty: [],
          mismatch: 0,
          duplicate_folders: 0,
          unmatched: 0,
          empty_count: 0,
        };
      }
      if (url === "/api/v1/library/regroup") {
        return emptyRegroup;
      }
      if (url === "/api/v1/library/jellyfin") {
        return emptyAlign;
      }
      if (url === "/api/v1/library/incomplete") {
        return emptyIncomplete;
      }
      if (url === "/api/v1/library/batches") {
        return emptyLibraryBatches;
      }
      if (url === "/api/v1/library/automations") {
        return emptyLibraryAutomations;
      }
      if (url === "/api/v1/media") {
        return { items: [] };
      }
      throw new Error(`unexpected api ${url}`);
    });
  });

  it("masque alignement Jellyfin et le filtre associé sans configuration", async () => {
    const wrapper = mount(LibraryView, {
      global: {
        components: {
          RouterLink: { template: "<a><slot /></a>" },
        },
      },
    });
    await flushPromises();
    expect(wrapper.find('[data-library-section="align"]').exists()).toBe(false);
    expect(wrapper.text()).not.toContain("Suivi par Jellyfin");
    expect(wrapper.text()).toContain("Séries OK");
  });
});

describe("LibraryView — incomplets corbeille vide", () => {
  beforeEach(() => {
    routeQuery.value = { incomplets: "corbeille" };
    apiMock.mockReset();
    fetchSettingsMock.mockReset();
    resetServiceStatusForTests();
    fetchSettingsMock.mockResolvedValue({ settings: [] });
    apiMock.mockImplementation(async (url: string) => {
      const status = serviceStatusResponse(url);
      if (status !== null) {
        return status;
      }
      if (url === "/api/v1/library/verify-all") {
        return { progress: { running: false, started_at: null, processed: 0, total: 0, batch: 0, stop_reason: null }, last_summary: null };
      }
      if (url === "/api/v1/library/review") {
        return { series: [], empty: [], mismatch: 0, duplicate_folders: 0, unmatched: 0, empty_count: 0 };
      }
      if (url === "/api/v1/library/regroup") {
        return emptyRegroup;
      }
      if (url === "/api/v1/library/jellyfin") {
        return emptyAlign;
      }
      if (url === "/api/v1/library/incomplete") {
        return {
          ...emptyIncomplete,
          kept_recent_count: 2,
          keep_until: "2026-11-22T10:00:00+00:00",
        };
      }
      if (url === "/api/v1/library/batches") {
        return emptyLibraryBatches;
      }
      if (url === "/api/v1/library/automations") {
        return emptyLibraryAutomations;
      }
      if (url === "/api/v1/media") {
        return { items: [] };
      }
      throw new Error(`unexpected api ${url}`);
    });
  });

  it("affiche un message quand la corbeille est vide mais des fichiers sont gardés", async () => {
    const wrapper = mount(LibraryView, {
      global: {
        components: {
          RouterLink: { template: "<a><slot /></a>" },
        },
      },
    });
    await flushPromises();
    await wrapper.find('[data-library-tab="nettoyage"]').trigger("click");
    await flushPromises();
    const empty = wrapper.find("[data-incomplete-corbeille-empty]");
    expect(empty.exists()).toBe(true);
    expect(wrapper.text()).toContain("Rien à mettre à la corbeille");
    expect(empty.text()).toMatch(/2 fichiers récents encore gardés/);
    expect(empty.text()).toMatch(/22\/11\/2026/);
  });
});

describe("LibraryView — rétention corbeille", () => {
  beforeEach(() => {
    routeQuery.value = {};
    apiMock.mockReset();
    fetchSettingsMock.mockReset();
    resetServiceStatusForTests();
    jellyfinConfiguredForTests.value = true;
    fetchSettingsMock.mockResolvedValue({
      settings: [
        { key: "trash_retention_days", value: 3 },
        { key: "jellyfin_url", value: "http://jellyfin:8096" },
        { key: "jellyfin_api_key", value: "", set: true },
      ],
    });
    apiMock.mockImplementation(async (url: string) => {
      const status = serviceStatusResponse(url);
      if (status !== null) {
        return status;
      }
      if (url === "/api/v1/library/verify-all") {
        return { progress: { running: false, started_at: null, processed: 0, total: 0, batch: 0, stop_reason: null }, last_summary: null };
      }
      if (url === "/api/v1/library/review") {
        return {
          series: [],
          empty: [],
          mismatch: 0,
          duplicate_folders: 0,
          unmatched: 0,
          empty_count: 0,
        };
      }
      if (url === "/api/v1/library/regroup") {
        return emptyRegroup;
      }
      if (url === "/api/v1/library/jellyfin") {
        return emptyAlign;
      }
      if (url === "/api/v1/library/incomplete") {
        return { ...emptyIncomplete, auto_enabled: true, files: [oneIncompleteFile] };
      }
      if (url === "/api/v1/library/batches") {
        return emptyLibraryBatches;
      }
      if (url === "/api/v1/library/automations") {
        return emptyLibraryAutomations;
      }
      if (url === "/api/v1/media") {
        return { items: [] };
      }
      throw new Error(`unexpected api ${url}`);
    });
  });

  it("affiche la durée orphelin depuis fixed-retention", async () => {
    const wrapper = mount(LibraryView, {
      global: {
        components: {
          RouterLink: { template: "<a><slot /></a>" },
        },
      },
    });
    await flushPromises();
    await wrapper.find('[data-library-tab="nettoyage"]').trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("au bout de 5 jours");
  });

  it("renvoie la conservation corbeille vers les réglages", async () => {
    const wrapper = mount(LibraryView, {
      global: {
        components: {
          RouterLink: { template: "<a><slot /></a>" },
        },
      },
    });
    await flushPromises();
    await wrapper.find('[data-library-tab="nettoyage"]').trigger("click");
    const selectAll = wrapper.findAll("button").find((b) => b.text() === "Tout sélectionner");
    await selectAll?.trigger("click");
    await wrapper.find("[data-incomplete-preview]").trigger("click");
    await flushPromises();
    expect(wrapper.text()).toContain("Réglages");
    expect(wrapper.text()).toContain("Corbeille");
    expect(wrapper.text()).not.toContain("pendant 3 jours");
  });
});
