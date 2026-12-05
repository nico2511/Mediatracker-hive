import { readFileSync } from "node:fs";
import { join } from "node:path";

import { mount } from "@vue/test-utils";
import { describe, expect, it, vi } from "vitest";

import TmdbIdentifyMediaCard from "./TmdbIdentifyMediaCard.vue";

const mediaCardSource = readFileSync(join(process.cwd(), "src/components/TmdbIdentifyMediaCard.vue"), "utf8");

vi.mock("../api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api")>();
  return { ...actual, api: vi.fn() };
});
vi.mock("./TmdbPosterImg.vue", () => ({
  default: {
    props: ["url", "thumb", "alt", "class"],
    template: '<img class="poster-stub" :src="url || \'\'" width="92" height="138" />',
  },
}));
vi.mock("../tmdbIdentify/useTmdbMetadataSearch", () => ({
  useTmdbMetadataSearch: () => ({
    busy: { value: false },
    error: { value: "" },
    results: { value: [] },
    search: vi.fn(),
  }),
}));

describe("TmdbIdentifyMediaCard", () => {
  it("affiche l'année du candidat et écart non calculable sans tag année inconnue", () => {
    const poster = "https://image.tmdb.org/t/p/w342/exemple-demo-affiche-a.jpg";
    const wrapper = mount(TmdbIdentifyMediaCard, {
      props: {
        item: {
          id: 1,
          type: "film",
          title: "Exemple Cendres",
          year: null,
          tmdb_identify_status: "pending",
          tmdb_identify_brief: {
            motif: "multiple_years",
            why: "plusieurs années possibles",
            proposed: [],
            others: [
              {
                tmdb_id: 1,
                title: "Exemple Cendres",
                year: 2021,
                media_type: "film",
                poster_url: poster,
                year_label: null,
              },
            ],
          },
        },
        ownerByTmdbId: {},
      },
    });
    expect(wrapper.text()).toContain("Écart non calculable");
    expect(wrapper.text()).toContain("(2021)");
    expect(wrapper.find(".tmdb-identify-year-tag").exists()).toBe(false);
    expect(wrapper.find(".tmdb-identify-cand-poster img").exists()).toBe(true);
  });

  it("applique la taille fixe de vignette candidat (46×69)", () => {
    const wrapper = mount(TmdbIdentifyMediaCard, {
      attachTo: document.body,
      props: {
        item: {
          id: 2,
          type: "series",
          title: "Exemple Veilleurs",
          year: 2024,
          tmdb_identify_status: "pending",
          tmdb_identify_brief: {
            motif: "year_plus_minus_one",
            why: "",
            proposed: [
              {
                tmdb_id: 9,
                title: "Exemple Veilleurs",
                year: 2025,
                media_type: "series",
                poster_url: "https://image.tmdb.org/t/p/w342/exemple-demo-affiche-b.jpg",
                year_label: "+1 an",
              },
            ],
            others: [],
          },
        },
        ownerByTmdbId: {},
      },
    });
    expect(wrapper.get(".tmdb-identify-cand-poster").classes()).toContain("tmdb-identify-cand-poster");
    expect(wrapper.get(".tmdb-identify-cand-poster img").exists()).toBe(true);
    expect(mediaCardSource).toMatch(/\.tmdb-identify-cand-poster[\s\S]*width:\s*46px/);
    expect(mediaCardSource).toMatch(/\.tmdb-identify-cand-poster[\s\S]*height:\s*69px/);
    expect(mediaCardSource).toMatch(/\.tmdb-identify-cand-poster[\s\S]*overflow:\s*hidden/);
    expect(mediaCardSource).toMatch(/\.tmdb-identify-cand-poster :deep\(img\)[\s\S]*object-fit:\s*cover/);
    wrapper.unmount();
  });
});