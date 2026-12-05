import { readFileSync } from "node:fs";
import { join } from "node:path";

import { mount, flushPromises } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import { nextTick } from "vue";

import TmdbIdentifyAssociateDialog from "./TmdbIdentifyAssociateDialog.vue";

const dialogSource = readFileSync(join(process.cwd(), "src/components/TmdbIdentifyAssociateDialog.vue"), "utf8");

describe("TmdbIdentifyAssociateDialog", () => {
  it("exige une case cochée hors tolérance avant confirmation", async () => {
    const wrapper = mount(TmdbIdentifyAssociateDialog, {
      attachTo: document.body,
      global: { stubs: { Teleport: true } },
      props: {
        open: true,
        recordTitle: "Exemple-hors",
        recordYear: 2022,
        recordType: "film",
        candidate: {
          tmdb_id: 1,
          title: "Exemple-hors",
          year: 2025,
          media_type: "film",
          year_delta: 3,
          year_label: "+3 ans · hors tolérance",
          title_match: true,
          proposed: false,
        },
      },
    });
    const confirm = wrapper.get("[class*='tmdb-identify-assoc-actions'] .primary");
    expect((confirm.element as HTMLButtonElement).disabled).toBe(true);
    expect(wrapper.find('input[type="checkbox"]').exists()).toBe(true);
    const checkbox = wrapper.get('input[type="checkbox"]');
    await checkbox.setValue(true);
    await checkbox.trigger("change");
    await nextTick();
    await flushPromises();
    const confirmAfter = wrapper.get("[class*='tmdb-identify-assoc-actions'] .primary");
    expect((confirmAfter.element as HTMLButtonElement).disabled).toBe(false);
    wrapper.unmount();
  });

  it("affiche l'état bloqué quand un autre titre porte déjà l'identifiant", () => {
    const wrapper = mount(TmdbIdentifyAssociateDialog, {
      attachTo: document.body,
      global: { stubs: { Teleport: true } },
      props: {
        open: true,
        recordTitle: "Exemple-a",
        recordYear: 2024,
        recordType: "series",
        blockedOwnerTitle: "Exemple Porteur (2025)",
        candidate: {
          tmdb_id: 101,
          title: "Exemple Veilleurs",
          year: 2025,
          media_type: "series",
          proposed: true,
        },
      },
    });
    expect(wrapper.text()).toContain("Exemple Porteur (2025)");
    expect((wrapper.get(".tmdb-identify-assoc-actions .primary").element as HTMLButtonElement).disabled).toBe(true);
    wrapper.unmount();
  });

  it("cadre les affiches du dialogue en 46×69 avec object-fit cover", () => {
    const wrapper = mount(TmdbIdentifyAssociateDialog, {
      attachTo: document.body,
      global: { stubs: { Teleport: true } },
      props: {
        open: true,
        recordTitle: "Exemple-fiche",
        recordYear: 2024,
        recordType: "series",
        candidate: {
          tmdb_id: 9,
          title: "Exemple-candidat",
          year: 2025,
          media_type: "series",
          poster_url: "https://image.tmdb.org/t/p/w342/exemple-demo-affiche-wide.jpg",
          proposed: true,
          year_delta: 1,
        },
      },
    });
    const frames = wrapper.findAll(".tmdb-identify-assoc-poster-frame");
    expect(frames).toHaveLength(2);
    expect(frames[1]!.find("img").exists()).toBe(true);
    expect(dialogSource).toMatch(/\.tmdb-identify-assoc-poster-frame[\s\S]*width:\s*46px/);
    expect(dialogSource).toMatch(/\.tmdb-identify-assoc-poster-frame[\s\S]*height:\s*69px/);
    expect(dialogSource).toMatch(/\.tmdb-identify-assoc-poster-frame[\s\S]*overflow:\s*hidden/);
    expect(dialogSource).toMatch(/\.tmdb-identify-assoc-poster-frame :deep\(img\)[\s\S]*object-fit:\s*cover/);
    wrapper.unmount();
  });
});