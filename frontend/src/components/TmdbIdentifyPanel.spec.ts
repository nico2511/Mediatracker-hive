import { mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";

import type { IdentifyMediaRow } from "./TmdbIdentifyMediaCard.vue";
import TmdbIdentifyPanel from "./TmdbIdentifyPanel.vue";

vi.mock("./TmdbIdentifyMediaCard.vue", () => ({
  default: {
    props: ["item", "ownerByTmdbId"],
    template: '<div class="card-stub" :data-id="item.id">{{ item.title }}</div>',
  },
}));

function row(partial: Partial<IdentifyMediaRow> & Pick<IdentifyMediaRow, "id" | "title">): IdentifyMediaRow {
  return {
    type: "film",
    year: 2024,
    ...partial,
  };
}

describe("TmdbIdentifyPanel compteurs", () => {
  it("compte Tous les motifs et pending pour statut null sans brief", () => {
    const items = [
      row({ id: 1, title: "Alpha", tmdb_identify_status: null, tmdb_identify_brief: null }),
      row({
        id: 2,
        title: "Bravo",
        tmdb_identify_status: "pending",
        tmdb_identify_brief: { motif: "multiple_years", why: "", proposed: [], others: [] },
      }),
      row({
        id: 3,
        title: "Charlie",
        tmdb_identify_status: null,
        tmdb_identify_brief: {
          motif: "pending",
          why: "motif pending",
          proposed: [],
          others: [],
        },
      }),
    ];
    const wrapper = mount(TmdbIdentifyPanel, {
      props: { items, ownerByTmdbId: {} },
    });
    const text = wrapper.text();
    expect(text).toContain("Tous les motifs 3");
    expect(text).toContain("À identifier 2");
    expect(text).toContain("Plusieurs années 1");
    expect(wrapper.findAll(".card-stub")).toHaveLength(3);
  });

  it("filtre pending avec fiche au statut brut null", async () => {
    const items = [
      row({ id: 10, title: "Sans-brief", tmdb_identify_status: null, tmdb_identify_brief: null }),
      row({
        id: 11,
        title: "Multi",
        tmdb_identify_brief: { motif: "multiple_years", why: "", proposed: [], others: [] },
      }),
    ];
    const wrapper = mount(TmdbIdentifyPanel, { props: { items, ownerByTmdbId: {} } });
    const pendingTab = wrapper.findAll("button").find((b) => b.text().startsWith("À identifier"));
    expect(pendingTab).toBeDefined();
    await pendingTab!.trigger("click");
    expect(wrapper.findAll(".card-stub")).toHaveLength(1);
    expect(wrapper.find(".card-stub").attributes("data-id")).toBe("10");
  });

  it("compte pending pour titre proche sans candidat proposé", () => {
    const items = [
      row({
        id: 20,
        title: "Exemple Sillon",
        tmdb_identify_brief: {
          motif: "pending",
          why: "titres proches sans match strict",
          proposed: [],
          others: [{ tmdb_id: 1, title: "Exemple Sillons", year: 2020, media_type: "film" }],
        },
      }),
    ];
    const wrapper = mount(TmdbIdentifyPanel, { props: { items, ownerByTmdbId: {} } });
    expect(wrapper.text()).toContain("Tous les motifs 1");
    expect(wrapper.text()).toContain("À identifier 1");
  });
});