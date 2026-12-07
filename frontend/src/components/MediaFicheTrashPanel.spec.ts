import { flushPromises, mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";

import MediaFicheTrashPanel from "./MediaFicheTrashPanel.vue";

const apiMock = vi.hoisted(() => vi.fn());

vi.mock("../api", () => ({
  api: apiMock,
  userFacingApiError: (_e: unknown, f: string) => f,
}));

vi.mock("vue-router", () => ({
  RouterLink: { template: "<a><slot /></a>" },
}));

const sampleItem = {
  loser_id: 9,
  keeper_id: 8,
  trashed_at: "2026-06-01T12:00:00+00:00",
  origin_label: "Doublon",
  restore_blocked: false,
  restore_blocked_reason: null,
  loser: { id: 9, title: "Atelier fictif", year: 2020, type: "film", poster_url: null },
  keeper: { id: 8, title: "Atelier gardé", trashed_at: null },
  will_return: [
    { label: "Suivi d'origine", value: "Non" },
    { label: "Éléments réassignés", value: "1" },
  ],
};

describe("MediaFicheTrashPanel", () => {
  it("affiche l'aperçu en ligne et restaure", async () => {
    apiMock.mockImplementation(async (url: string, init?: RequestInit) => {
      if (url === "/api/v1/media/duplicates/trash" && !init) {
        return { count: 1, items: [sampleItem] };
      }
      if (url === "/api/v1/media/duplicates/trash/9/restore-preview") {
        return {
          restore_blocked: false,
          dry_run: true,
          sentences: ["« Atelier fictif » redeviendra non suivie, comme avant la mise en corbeille."],
        };
      }
      if (url === "/api/v1/media/duplicates/9/restore" && init?.method === "POST") {
        return { ok: true };
      }
      throw new Error(`unexpected ${url}`);
    });

    const wrapper = mount(MediaFicheTrashPanel);
    await flushPromises();
    expect(wrapper.find("[data-testid=media-fiche-trash-card]").exists()).toBe(true);
    expect(wrapper.text()).toContain("Ce qui reviendra");
    expect(wrapper.text()).toContain("Suivi d'origine");

    await wrapper.find("button.media-fiche-trash-restore-btn").trigger("click");
    await flushPromises();
    expect(wrapper.find("[data-testid=media-fiche-trash-restore-preview]").exists()).toBe(true);
    expect(wrapper.text()).toContain("redeviendra non suivie");

    await wrapper.find("[data-testid=confirm-fiche-restore]").trigger("click");
    await flushPromises();
    expect(apiMock).toHaveBeenCalledWith("/api/v1/media/duplicates/9/restore", { method: "POST" });
  });

  it("désactive Restaurer quand la gardée est en corbeille", async () => {
    apiMock.mockResolvedValue({
      count: 1,
      items: [
        {
          ...sampleItem,
          restore_blocked: true,
          restore_blocked_reason: "Restaurez d'abord la fiche conservée, elle est aussi en corbeille.",
        },
      ],
    });
    const wrapper = mount(MediaFicheTrashPanel);
    await flushPromises();
    const btn = wrapper.find("button.media-fiche-trash-restore-btn");
    expect((btn.element as HTMLButtonElement).disabled).toBe(true);
    expect(wrapper.text()).toContain("Restaurez d'abord la fiche conservée");
  });

  it("affiche l'état vide", async () => {
    apiMock.mockResolvedValue({ count: 0, items: [] });
    const wrapper = mount(MediaFicheTrashPanel);
    await flushPromises();
    expect(wrapper.find("[data-testid=media-fiche-trash-empty]").exists()).toBe(true);
    expect(wrapper.text()).toContain("Aucune fiche dans la corbeille");
  });
});