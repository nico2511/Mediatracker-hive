#!/usr/bin/env node
/**
 * Captures L4 Bibliothèque screens (fixtures neutres) at 390 and 1440.
 * Usage: PREFIX=l4-app OUT=/opt/cursor/artifacts node scripts/capture_library_l4_proof.mjs
 */
import fs from "node:fs";
import path from "node:path";
import { chromium } from "playwright";

const baseUrl = process.env.BASE_URL || "http://127.0.0.1:5173";
const outDir = process.env.OUT || "/opt/cursor/artifacts";
const prefix = process.env.PREFIX || "library-l4";
const password = process.env.MT_PASSWORD || "Choix-Solide-42!";

const reviewPayload = {
  series: [
    {
      key: "series-b",
      title: "Série exemple B",
      year: 2020,
      tmdb_id: 900002,
      poster_url: null,
      media_type: "series",
      media_id: 102,
      followed: true,
      problem: null,
      duplicate: false,
      merge_hint: null,
      folders: [{ path: "/data/media/Series/series-b", name: "series-b", title: "Série exemple B", year: 2020, media_type: "series", tmdb_id: 900002, file_count: 6, canonical: true, seasons: [] }],
      merges: [],
      files: [],
    },
    {
      key: "film-a",
      title: "Film exemple A",
      year: 2018,
      tmdb_id: 900011,
      poster_url: null,
      media_type: "film",
      media_id: 201,
      followed: true,
      problem: "duplicate",
      duplicate: true,
      merge_hint: null,
      folders: [],
      merges: [],
      files: [{ path: "/f/a.mkv", name: "a.mkv", kind: "film", reason: "dup", season: null, episode: null, target_path: "", target_name: "", blocked: null, action: "trash", size: 1100000000, other_size: 2300000000 }],
    },
  ],
  empty: [],
  mismatch: 1,
  duplicate_folders: 2,
  unmatched: 0,
  empty_count: 0,
  suspect_files: [{ path: "/sus.mkv", name: "sus.mkv", size: 10, media_id: null, message: "Conteneur illisible (démo)" }],
};

const regroupPayload = {
  groups: [
    {
      media_id: 102,
      title: "Série exemple B",
      year: 2020,
      tmdb_id: 900002,
      media_type: "series",
      canonical: "/data/media/Series/Série exemple B (2020) [tmdbid-900002]/",
      match: "tmdb",
      folders: ["/data/media/Series/series-b"],
      moves: [
        { src: "/data/media/Series/series-b/ep1.mkv", dest: "d", name: "Série exemple B (2020) - S01E01.mkv", original_name: "ep1.mkv", blocked: null },
        { src: "/data/media/Series/series-b/ep2.mkv", dest: "d", name: "Série exemple B (2020) - S01E02.mkv", original_name: "ep2.mkv", blocked: null, action: "trash", size: 1100000000, other_size: 2300000000 },
      ],
      empty_after: [],
    },
  ],
  unmatched: [],
  ambiguous: [],
  empty: [],
  loose: [],
  rename_id: null,
};

const stubs = {
  "/api/v1/library/verify-all": { progress: { running: false, started_at: null, processed: 0, total: 0, batch: 0, stop_reason: null }, last_summary: null },
  "/api/v1/library/review": reviewPayload,
  "/api/v1/library/regroup": regroupPayload,
  "/api/v1/library/jellyfin": {
    scanning: false,
    progress: null,
    message: "Prêt",
    auto_rename: false,
    refreshed: 2,
    attaches: [],
    reidentifies: [],
    merges: [],
    orphans: [],
    cleaned_after_watch: [],
    holds: [],
    renames: [{ src: "/a", dest: "/b", blocked: null }],
    pushes: [],
  },
  "/api/v1/library/incomplete": { files: [], moved: 0, folder_written_bytes: 0, folder_reserved_bytes: 0, total_written_bytes: 0 },
  "/api/v1/media": { items: [] },
  "/api/v1/settings": { settings: [{ key: "jellyfin_url", value: "http://jellyfin:8096" }, { key: "jellyfin_api_key", value: "", set: true }] },
  "/api/v1/settings/sources/status": { sources: [], download_ready: true },
  "/api/v1/integrations/alldebrid/account": { connected: true },
  "/api/v1/ha/update": { watchtower_configured: true },
};

const shots = [
  { id: "defaut", width: 390 },
  { id: "defaut", width: 1440 },
];

fs.mkdirSync(outDir, { recursive: true });

const browser = await chromium.launch();
const context = await browser.newContext({ locale: "fr-FR" });
const page = await context.newPage();

await page.route("**/api/v1/**", async (route) => {
  const key = new URL(route.request().url()).pathname;
  if (stubs[key]) {
    await route.fulfill({ contentType: "application/json", body: JSON.stringify(stubs[key]) });
    return;
  }
  if (key.startsWith("/api/v1/auth/")) {
    await route.continue();
    return;
  }
  await route.continue();
});

await page.goto(`${baseUrl}/login`);
await page.getByLabel("Nom d'utilisateur").fill("admin");
await page.getByLabel("Mot de passe").fill(password);
await page.getByRole("button", { name: /se connecter/i }).click();
await page.waitForTimeout(500);
await page.goto(`${baseUrl}/bibliotheque`);
await page.waitForSelector('[data-library-tab="a-traiter"]', { timeout: 20000 });

async function snap(id, width) {
  await page.setViewportSize({ width, height: width === 390 ? 1200 : 900 });
  await page.waitForTimeout(200);
  const file = path.join(outDir, `${prefix}-${id}-${width}.png`);
  await page.screenshot({ path: file, fullPage: true });
  console.log("wrote", file);
}

for (const { id, width } of shots) {
  await snap(id, width);
}

await page.click('[data-library-block-toggle="a-ranger"]');
await page.waitForTimeout(200);
for (const width of [390, 1440]) {
  await snap("a-ranger", width);
}

const actionBtn = page.locator('[data-library-a-ranger-list] button.library-row-action').first();
if (await actionBtn.count()) {
  await actionBtn.click();
  await page.waitForTimeout(300);
  for (const width of [390, 1440]) {
    await snap("confirmation", width);
  }
  await page.getByRole("button", { name: "Annuler" }).click();
  await page.waitForTimeout(200);
}

await page.click('[data-library-tab="etat"]');
await page.waitForTimeout(200);
for (const width of [390, 1440]) {
  await snap("etat", width);
}

await browser.close();