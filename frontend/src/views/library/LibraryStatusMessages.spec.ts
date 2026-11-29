import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import { ref } from "vue";

import LibraryStatusMessages from "./LibraryStatusMessages.vue";
import { LIBRARY_PAGE_KEY } from "./libraryContext";

describe("LibraryStatusMessages", () => {
  it("affiche erreur et message sans résumé review brut", () => {
    const wrapper = mount(LibraryStatusMessages, {
      global: {
        provide: {
          [LIBRARY_PAGE_KEY as symbol]: {
            activeTab: ref("a-traiter"),
            error: ref("Échec d'analyse simulé"),
            message: ref("Regroupement appliqué."),
            review: ref({
              mismatch: 3,
              duplicate_folders: 2,
              unmatched: 1,
              empty_count: 0,
            }),
          },
        },
      },
    });
    expect(wrapper.find("[data-library-status-error]").text()).toBe("Échec d'analyse simulé");
    expect(wrapper.find("[data-library-status-message]").text()).toBe("Regroupement appliqué.");
    expect(wrapper.text()).not.toContain("série(s) avec des dossiers en double");
    expect(wrapper.text()).not.toContain("dossier(s) non reconnu(s)");
  });

  it("affiche aussi le message sur l'onglet État", () => {
    const wrapper = mount(LibraryStatusMessages, {
      global: {
        provide: {
          [LIBRARY_PAGE_KEY as symbol]: {
            activeTab: ref("etat"),
            error: ref(""),
            message: ref("Scan du disque lancé."),
          },
        },
      },
    });
    expect(wrapper.find("[data-library-status-message]").text()).toBe("Scan du disque lancé.");
  });
});