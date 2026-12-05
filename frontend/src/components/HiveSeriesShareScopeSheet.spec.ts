import { flushPromises, mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";

import HiveSeriesShareScopeSheet from "./HiveSeriesShareScopeSheet.vue";

const apiCalls: { url: string; method?: string }[] = [];

vi.mock("../api", () => ({
  api: vi.fn(),
  userFacingApiError: (_err: unknown, fallback: string) => fallback,
}));

function shareState(id: number, shared: boolean) {
  return {
    media_item_id: id,
    shared,
    exclude_all: false,
    shareable: true,
    has_file: true,
    pull_only: false,
    preparing: false,
    transfer_active: false,
    hive_keep: false,
    keep: false,
    catalog_entry_local: false,
    excluded_ruche_ids: [],
  };
}

describe("HiveSeriesShareScopeSheet", () => {
  it("partage une saison sans PATCH sur les autres saisons", async () => {
    apiCalls.length = 0;
    const { api } = await import("../api");
    vi.mocked(api).mockImplementation(async (url: string, init?: RequestInit) => {
      apiCalls.push({ url, method: init?.method });
      if (url === "/api/v1/hive/media/99/sharing-scope") {
        return {
          media_id: 99,
          season: null,
          file_count: 5,
          shared_count: 4,
          any_shared: true,
          can_act: true,
          pull_only: false,
          message: null,
        };
      }
      if (url === "/api/v1/media/99/items") {
        return {
          seasons: [
            {
              number: 1,
              episodes: [
                { id: 1, season: 1, episode: 1, downloaded: true },
                { id: 2, season: 1, episode: 2, downloaded: true },
              ],
            },
            {
              number: 2,
              episodes: [
                { id: 3, season: 2, episode: 1, downloaded: true },
                { id: 4, season: 2, episode: 2, downloaded: true },
              ],
            },
            {
              number: 3,
              episodes: [{ id: 5, season: 3, episode: 1, downloaded: true }],
            },
          ],
        };
      }
      if (url.startsWith("/api/v1/hive/items/sharing?")) {
        return [1, 2, 3, 4, 5].map((id) => shareState(id, id <= 4));
      }
      if (url === "/api/v1/hive/media/99/seasons/3/sharing" && init?.method === "PATCH") {
        return undefined;
      }
      return undefined;
    });

    const wrapper = mount(HiveSeriesShareScopeSheet, {
      props: { open: true, mediaId: 99, mediaTitle: "Série fictive" },
      global: { stubs: { Teleport: true } },
    });
    await flushPromises();
    await vi.waitUntil(() => wrapper.find("select").exists(), { timeout: 2000 });

    const radios = wrapper.findAll('input[type="radio"]');
    await radios[1].setValue("season");
    await flushPromises();
    const select = wrapper.find("select");
    expect(select.findAll("option")).toHaveLength(3);
    await select.setValue("3");
    await flushPromises();
    expect((select.element as HTMLSelectElement).value).toBe("3");

    const submit = wrapper.find('button[type="submit"]');
    expect(submit.element.hasAttribute("disabled")).toBe(false);
    await wrapper.find("form").trigger("submit");
    await flushPromises();

    const patchUrls = apiCalls.filter((c) => c.method === "PATCH").map((c) => c.url);
    expect(patchUrls).toEqual(["/api/v1/hive/media/99/seasons/3/sharing"]);
    expect(patchUrls.some((u) => u.includes("/items/"))).toBe(false);
    expect(patchUrls.some((u) => u.includes("/seasons/1/"))).toBe(false);
    expect(patchUrls.some((u) => u.includes("/seasons/2/"))).toBe(false);

    document.body.innerHTML = "";
  });

  it("continue les PATCH épisodes et affiche un bilan en échec partiel", async () => {
    apiCalls.length = 0;
    let patchCount = 0;
    const { api } = await import("../api");
    vi.mocked(api).mockImplementation(async (url: string, init?: RequestInit) => {
      apiCalls.push({ url, method: init?.method });
      if (url === "/api/v1/hive/media/77/sharing-scope") {
        return {
          media_id: 77,
          season: null,
          file_count: 2,
          shared_count: 0,
          any_shared: false,
          can_act: true,
          pull_only: false,
          message: null,
        };
      }
      if (url === "/api/v1/media/77/items") {
        return {
          seasons: [
            {
              number: 1,
              episodes: [
                { id: 10, season: 1, episode: 1, downloaded: true },
                { id: 11, season: 1, episode: 2, downloaded: true },
              ],
            },
          ],
        };
      }
      if (url.startsWith("/api/v1/hive/items/sharing?")) {
        return [10, 11].map((id) => shareState(id, false));
      }
      if (url === "/api/v1/hive/items/10/sharing" && init?.method === "PATCH") {
        throw new Error("refus");
      }
      if (url === "/api/v1/hive/items/11/sharing" && init?.method === "PATCH") {
        patchCount += 1;
        return undefined;
      }
      return undefined;
    });

    const wrapper = mount(HiveSeriesShareScopeSheet, {
      props: { open: true, mediaId: 77, mediaTitle: "Série fictive" },
      global: { stubs: { Teleport: true } },
    });
    await flushPromises();

    await wrapper.find('input[type="radio"][value="episodes"]').setValue("episodes");
    await flushPromises();
    const checks = wrapper.findAll('.hive-scope-episodes input[type="checkbox"]');
    await checks[0].setValue(true);
    await checks[1].setValue(true);
    await flushPromises();

    await wrapper.find("form").trigger("submit");
    await flushPromises();

    expect(patchCount).toBe(1);
    const itemPatches = apiCalls.filter((c) => c.method === "PATCH" && c.url.includes("/items/"));
    expect(itemPatches).toHaveLength(2);
    expect(wrapper.emitted("done")?.[0]?.[0].primary).toMatch(/1 réussi.*1 en échec/);
  });
});