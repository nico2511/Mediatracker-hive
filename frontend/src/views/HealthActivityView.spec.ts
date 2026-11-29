import { mount, flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createRouter, createWebHistory } from "vue-router";

import HealthActivityView from "./HealthActivityView.vue";

const sampleBody = {
  hours: 24,
  since: "2026-11-26T10:00:00Z",
  until: "2026-11-27T10:00:00Z",
  has_data: true,
  collection: { active: true, until: null, mode: "unlimited", duration: "unlimited" },
  kpis: {
    trains_in_progress: 2,
    active_blocks: 0,
    slow_stations: 0,
    network_anomalies: 0,
    edge_passes_24h: 10,
    median_pass_s: 1.2,
    untraceable_links: 6,
  },
  active_blocks: [],
  slow_stations: [],
  station_stats: {},
  edge_hits: {},
  lit_edges: [],
  lit_pass_edge: null,
  lit_block_edges: [],
  level1_edges: [{ from: "Rangement", to: "Telechargements", count: 4, count_label: "4" }],
  edge_details: {},
  station_exit_stats: {
    RNG5: {
      C16: { passes_24h: 2, median_ms: 1200 },
    },
  },
  station_details: {
    RNG5: {
      outbound: [
        {
          edge_id: "C16",
          kind: "declenche",
          dest_label: "Liaison médias",
          dest_line: "Jellyfin",
          passes_24h: 2,
          lit: true,
          untraceable: false,
        },
      ],
    },
  },
  graph: {
    view_box: { width: 930, height: 800 },
    station_count_total: 85,
    station_count_visible: 33,
    edge_count_visible: 33,
    untraceable_count: 6,
    lines: [{ number: 5, name: "Rangement", color: "#CF009E", x: 640, y: 390 }],
    level2_station_ids: ["RNG5", "DL1"],
    station_interiors: {
      RNG5: {
        has_interior: true,
        mechanisms: [{ id: "M1", label: "Finaliser", code: "finalize", refs: "" }],
        exits: [
          {
            order: 1,
            edge_id: "C16",
            dest: "JF1",
            line_color: "#0A9BD8",
            display_dest: "Liaison médias",
          },
        ],
      },
    },
    stations: [
      {
        id: "RNG5",
        line: "Rangement",
        line_number: 5,
        label: "Finalisation",
        color: "#CF009E",
        x: 670,
        y: 360,
        instrumented: true,
      },
      {
        id: "DL1",
        line: "Telechargements",
        line_number: 4,
        label: "Téléchargement",
        color: "#048A41",
        x: 400,
        y: 300,
        instrumented: true,
      },
    ],
    edges: [{ id: "C16", origin: "RNG5", dest: "JF1", kind: "declenche", untraceable: false }],
    diagnostics: [],
    peer_off_plan: { x: 890, y: 640, label: "Pair (hors plan)" },
    ruche_ring: { cx: 800, cy: 465, r: 75 },
    retention_days: 7,
  },
};

vi.mock("../api", () => ({
  api: vi.fn(async () => sampleBody),
  userFacingApiError: (_err: unknown, fallback: string) => fallback,
}));

function mockMobileViewport() {
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    configurable: true,
    value: vi.fn().mockImplementation((query: string) => ({
      matches: /max-width:\s*720px/.test(query),
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  });
}

async function mountActivity() {
  const router = createRouter({
    history: createWebHistory(),
    routes: [{ path: "/", component: { template: "<div />" } }],
  });
  const wrapper = mount(HealthActivityView, {
    global: { plugins: [router] },
  });
  await flushPromises();
  return wrapper;
}

describe("HealthActivityView — mobile (≤720 px)", () => {
  beforeEach(() => {
    mockMobileViewport();
  });

  afterEach(() => {
    Object.defineProperty(window, "matchMedia", {
      writable: true,
      configurable: true,
      value: vi.fn().mockImplementation(() => ({
        matches: false,
        media: "",
        onchange: null,
        addListener: vi.fn(),
        removeListener: vi.fn(),
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        dispatchEvent: vi.fn(),
      })),
    });
  });

  it("ne déplie aucune ligne au chargement", async () => {
    const wrapper = await mountActivity();
    expect(wrapper.find(".metro-mobile").exists()).toBe(true);
    expect(wrapper.findAll(".acc-b")).toHaveLength(0);
  });

  it("déplie puis replie une ligne au clic sur l’en-tête", async () => {
    const wrapper = await mountActivity();
    const toggle = wrapper.find(".acc-toggle");
    expect(toggle.exists()).toBe(true);
    await toggle.trigger("click");
    expect(wrapper.findAll(".acc-b")).toHaveLength(1);
    await toggle.trigger("click");
    expect(wrapper.findAll(".acc-b")).toHaveLength(0);
  });
});

describe("HealthActivityView", () => {
  it("affiche les KPI quand la collecte a des données", async () => {
    const router = createRouter({
      history: createWebHistory(),
      routes: [{ path: "/", component: { template: "<div />" } }],
    });
    const wrapper = mount(HealthActivityView, {
      global: { plugins: [router] },
    });
    await flushPromises();
    expect(wrapper.find("[data-testid='health-activity']").exists()).toBe(true);
    expect(wrapper.text()).toContain("rames en cours");
    expect(wrapper.text()).toContain("Téléchargement");
    expect(wrapper.find("[data-testid='map-zoom-level']").text()).toBe("1.00");
  });

  it("affiche l'état vide sans collecte", async () => {
    const { api } = await import("../api");
    vi.mocked(api).mockResolvedValueOnce({
      ...sampleBody,
      has_data: false,
      collection: { active: false, until: null, mode: "off", duration: "off" },
    });
    const router = createRouter({
      history: createWebHistory(),
      routes: [{ path: "/", component: { template: "<div />" } }],
    });
    const wrapper = mount(HealthActivityView, {
      global: { plugins: [router] },
    });
    await flushPromises();
    expect(wrapper.text()).toContain("collecte des passages");
    expect(wrapper.find("a[href='/reglages/application']").exists()).toBe(true);
  });
});