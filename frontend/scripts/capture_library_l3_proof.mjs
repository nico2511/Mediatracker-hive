#!/usr/bin/env node
/**
 * Captures Bibliothèque tabs at 390px and 1440px with the same API fixtures as LibraryView.spec.ts.
 * Usage: BASE_URL=http://127.0.0.1:5173 OUT=/opt/cursor/artifacts PREFIX=l3-after node scripts/capture_library_l3_proof.mjs
 */
import fs from "node:fs";
import path from "node:path";
import { chromium } from "playwright";

const baseUrl = process.env.BASE_URL || "http://127.0.0.1:5173";
const outDir = process.env.OUT || "/opt/cursor/artifacts";
const prefix = process.env.PREFIX || "library-l3";
const password = process.env.MT_PASSWORD || "Choix-Solide-42!";

const reviewPayload = {
  series: [
    {
      key: "film-problem",
      title: "Entrée Film P",
      year: 2000,
      tmdb_id: 900201,
      poster_url: null,
      media_type: "film",
      media_id: 201,
      followed: true,
      problem: "mismatch",
      duplicate: false,
      merge_hint: null,
      folders: [{ path: "/lib/film-p", name: "film-p", title: "Entrée Film P", year: 2000, media_type: "film", tmdb_id: 900201, file_count: 1, canonical: true, seasons: [] }],
      merges: [],
      files: [],
    },
    {
      key: "series-problem",
      title: "Entrée Série P",
      year: 2001,
      tmdb_id: 900202,
      poster_url: null,
      media_type: "series",
      media_id: 202,
      followed: true,
      problem: "duplicate",
      duplicate: true,
      merge_hint: null,
      folders: [{ path: "/lib/series-p", name: "series-p", title: "Entrée Série P", year: 2001, media_type: "series", tmdb_id: 900202, file_count: 1, canonical: true, seasons: [] }],
      merges: [],
      files: [],
    },
    {
      key: "film-calm",
      title: "Entrée Film C",
      year: 2002,
      tmdb_id: 900301,
      poster_url: null,
      media_type: "film",
      media_id: 301,
      followed: true,
      problem: null,
      duplicate: false,
      merge_hint: null,
      folders: [{ path: "/lib/film-c", name: "film-c", title: "Entrée Film C", year: 2002, media_type: "film", tmdb_id: 900301, file_count: 1, canonical: true, seasons: [] }],
      merges: [],
      files: [],
    },
    {
      key: "series-calm",
      title: "Entrée Série C",
      year: 2003,
      tmdb_id: 900302,
      poster_url: null,
      media_type: "series",
      media_id: 302,
      followed: true,
      problem: null,
      duplicate: false,
      merge_hint: null,
      folders: [{ path: "/lib/series-c", name: "series-c", title: "Entrée Série C", year: 2003, media_type: "series", tmdb_id: 900302, file_count: 1, canonical: true, seasons: [] }],
      merges: [],
      files: [],
    },
  ],
  empty: [{ path: "/lib/vide", file_count: 0, size: 0, summary: "Dossier vide (démo)" }],
  mismatch: 0,
  duplicate_folders: 0,
  unmatched: 0,
  empty_count: 1,
  suspect_files: [],
};

const stubs = {
  "/api/v1/library/verify-all": { progress: { running: false, started_at: null, processed: 0, total: 0, batch: 0, stop_reason: null }, last_summary: null },
  "/api/v1/library/review": reviewPayload,
  "/api/v1/library/regroup": { groups: [], unmatched: [], ambiguous: [], empty: [], loose: [], rename_id: null },
  "/api/v1/library/jellyfin": {
    scanning: false,
    progress: null,
    message: "Prêt",
    auto_rename: false,
    refreshed: 0,
    attaches: [],
    reidentifies: [],
    merges: [],
    orphans: [],
    cleaned_after_watch: [],
    holds: [],
    renames: [],
    pushes: [],
  },
  "/api/v1/library/incomplete": {
    files: [],
    moved: 0,
    folder_written_bytes: 0,
    folder_reserved_bytes: 0,
    total_written_bytes: 0,
  },
  "/api/v1/media": { items: [] },
  "/api/v1/settings": {
    settings: [
      { key: "jellyfin_url", value: "http://jellyfin:8096" },
      { key: "jellyfin_api_key", value: "", set: true },
    ],
  },
  "/api/v1/settings/sources/status": { sources: [], download_ready: true },
  "/api/v1/integrations/alldebrid/account": { connected: true },
  "/api/v1/ha/update": { watchtower_configured: true },
};

const tabs = [
  { id: "a-traiter", file: "a-traiter" },
  { id: "nettoyage", file: "nettoyage" },
  { id: "contenu", file: "contenu" },
];

const widths = [390, 1440];

fs.mkdirSync(outDir, { recursive: true });

const browser = await chromium.launch();
const context = await browser.newContext({ locale: "fr-FR" });
const page = await context.newPage();

await page.route("**/api/v1/**", async (route) => {
  const url = new URL(route.request().url());
  const key = url.pathname;
  if (stubs[key]) {
    await route.fulfill({ contentType: "application/json", body: JSON.stringify(stubs[key]) });
    return;
  }
  if (key.startsWith("/api/v1/auth/") || key.startsWith("/api/v1/fixed-retention")) {
    await route.continue();
    return;
  }
  await route.continue();
});

await page.goto(`${baseUrl}/login`);
await page.getByLabel("Nom d'utilisateur").fill("admin");
await page.getByLabel("Mot de passe").fill(password);
await page.getByRole("button", { name: /se connecter/i }).click();
await page.waitForURL(/\/(accueil|home)?$/i, { timeout: 15000 }).catch(() => undefined);
await page.goto(`${baseUrl}/bibliotheque`);
await page.waitForSelector('[data-library-tab="a-traiter"]', { timeout: 20000 });

for (const tab of tabs) {
  await page.click(`[data-library-tab="${tab.id}"]`);
  await page.waitForTimeout(300);
  for (const width of widths) {
    await page.setViewportSize({ width, height: width === 390 ? 1200 : 1600 });
    await page.waitForTimeout(150);
    const file = path.join(outDir, `${prefix}-${tab.file}-${width}.png`);
    await page.screenshot({ path: file, fullPage: true });
    console.log("wrote", file);
  }
}

await browser.close();