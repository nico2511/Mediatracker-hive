import { flushPromises, mount } from "@vue/test-utils";
import { beforeEach, describe, expect, it, vi } from "vitest";

import HiveCardShareMenuButton from "./HiveCardShareMenuButton.vue";
import type { HiveMediaSummary } from "../hive/hiveBadges";

vi.mock("../api", () => ({
  api: vi.fn(),
  userFacingApiError: (_err: unknown, fallback: string) => fallback,
}));

function summary(overrides: Partial<HiveMediaSummary> = {}): HiveMediaSummary {
  return {
    shared: false,
    transfer_active: false,
    preparing: false,
    pull_only: false,
    has_file: true,
    ...overrides,
  };
}

describe("HiveCardShareMenuButton", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  const baseProps = {
    mediaId: 1,
    mediaTitle: "Fiche fictive",
    mediaType: "film",
    hiveEnabled: true,
  };

  it("désactive sans fichier dès l’affichage via hasLocalFile", () => {
    const wrapper = mount(HiveCardShareMenuButton, {
      props: { ...baseProps, hasLocalFile: false },
    });
    const btn = wrapper.find("button");
    expect(btn.attributes("disabled")).toBeDefined();
    expect(btn.attributes("title")).toBe("Aucun fichier sur le disque");
    expect(btn.attributes("aria-label")).toBe("Partager sur Hive");
  });

  it("désactive en mode tirage dès le résumé Hive", () => {
    const wrapper = mount(HiveCardShareMenuButton, {
      props: {
        ...baseProps,
        hasLocalFile: true,
        hiveSummary: summary({ pull_only: true, has_file: true }),
      },
    });
    const btn = wrapper.find("button");
    expect(btn.attributes("disabled")).toBeDefined();
    expect(btn.attributes("title")).toMatch(/Mode tirage/);
  });

  it("désactive sans fichier via résumé has_file", () => {
    const wrapper = mount(HiveCardShareMenuButton, {
      props: {
        ...baseProps,
        mediaType: "series",
        hiveSummary: summary({ has_file: false }),
      },
    });
    const btn = wrapper.find("button");
    expect(btn.attributes("disabled")).toBeDefined();
    expect(btn.attributes("title")).toBe("Aucun fichier sur le disque");
  });

  it("réinitialise le scope quand mediaId change", async () => {
    const { api } = await import("../api");
    vi.mocked(api).mockImplementation(async (url: string) => {
      if (!url.includes("/sharing-scope")) {
        return undefined;
      }
      return {
        media_id: 1,
        season: null,
        file_count: 1,
        shared_count: 0,
        any_shared: false,
        can_act: true,
        pull_only: false,
        message: null,
      };
    });
    const wrapper = mount(HiveCardShareMenuButton, {
      props: {
        ...baseProps,
        mediaType: "series",
        mediaId: 1,
        hasLocalFile: true,
        hiveSummary: summary({ has_file: true }),
      },
    });
    await wrapper.find(".hive-card-share-action button").trigger("click");
    await flushPromises();
    expect(api).toHaveBeenCalledWith("/api/v1/hive/media/1/sharing-scope");

    vi.mocked(api).mockClear();
    await wrapper.setProps({ mediaId: 2 });
    await flushPromises();
    await wrapper.find(".hive-card-share-action button").trigger("click");
    await flushPromises();
    expect(api).toHaveBeenCalledWith("/api/v1/hive/media/2/sharing-scope");
  });
});