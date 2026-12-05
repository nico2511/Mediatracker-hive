import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";

import ActionMenuRichEntry from "./ActionMenuRichEntry.vue";

describe("ActionMenuRichEntry", () => {
  it("affiche titre, description et variante danger", () => {
    const wrapper = mount(ActionMenuRichEntry, {
      props: {
        icon: "trash",
        iconLabel: "Supprimer",
        title: "Supprimer la fiche…",
        description: "Retire la fiche, après confirmation.",
        danger: true,
      },
    });
    expect(wrapper.text()).toContain("Supprimer la fiche…");
    expect(wrapper.find(".action-menu-rich-block.is-danger").exists()).toBe(true);
    expect(wrapper.find("button.danger").exists()).toBe(true);
    void wrapper.find("button").trigger("click");
    expect(wrapper.emitted("click")).toHaveLength(1);
  });

  it("transmet les attributs data au bouton", () => {
    const wrapper = mount(ActionMenuRichEntry, {
      props: {
        icon: "refresh",
        iconLabel: "Forcer",
        title: "Forcer",
        description: "Relance.",
      },
      attrs: {
        "data-force-season": "",
      },
    });
    expect(wrapper.find("button[data-force-season]").exists()).toBe(true);
  });
});