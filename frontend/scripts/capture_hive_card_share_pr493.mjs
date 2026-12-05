import { chromium } from "playwright";
import { mkdir, readFile } from "node:fs/promises";
import { spawn } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const out = "/opt/cursor/artifacts";
const demoDir = process.env.HIVE_CARD_SHARE_PR_DEMO_DIR || `/tmp/hive-card-share-pr-${process.pid}`;
const apiPort = Number(process.env.HIVE_CARD_SHARE_API_PORT || "8093");
const appUrl = process.env.HIVE_CARD_SHARE_APP_URL || "http://127.0.0.1:5175";
const capturePartial = process.env.HIVE_CARD_SHARE_CAPTURE_PARTIAL === "1";
const captureNoFileOnly = process.env.HIVE_CARD_SHARE_CAPTURE_NOFILE === "1";

function demoEnv(name, fallback) {
  const value = process.env[name] || (fallback ? process.env[fallback] : undefined);
  if (!value) {
    throw new Error(`Variable d'environnement requise : ${name}${fallback ? ` ou ${fallback}` : ""}`);
  }
  return value;
}

const demoSecretKey = demoEnv("HIVE_CARD_SHARE_DEMO_SECRET_KEY", "SECRET_KEY");
const demoAdminPassword = demoEnv("HIVE_CARD_SHARE_ADMIN_PASSWORD", "ADMIN_PASSWORD");

async function shot(page, slug, width) {
  await mkdir(out, { recursive: true });
  const file = `${out}/hive-card-${slug}-${width}.png`;
  await page.screenshot({ path: file, fullPage: false });
  console.log(`saved ${file}`);
}

function runSeed() {
  return new Promise((resolve, reject) => {
    const seed = spawn("python3", [path.join(root, "scripts/seed_hive_card_share_pr_demo.py")], {
      env: {
        ...process.env,
        HIVE_CARD_SHARE_PR_DEMO_DIR: demoDir,
        HIVE_CARD_SHARE_DEMO_SECRET_KEY: demoSecretKey,
        HIVE_CARD_SHARE_ADMIN_PASSWORD: demoAdminPassword,
      },
      stdio: "inherit",
    });
    seed.on("close", (code) => (code === 0 ? resolve() : reject(new Error(`seed exit ${code}`))));
  });
}

function startUvicorn() {
  return spawn("python3", [path.join(root, "scripts/run_demo_api.py"), "127.0.0.1", String(apiPort)], {
    cwd: root,
    env: {
      ...process.env,
      PYTHONPATH: `${root}/backend:${root}`,
      SECRET_KEY: demoSecretKey,
      ADMIN_PASSWORD: demoAdminPassword,
      HIVE_CARD_SHARE_DEMO_SECRET_KEY: demoSecretKey,
      HIVE_CARD_SHARE_ADMIN_PASSWORD: demoAdminPassword,
      DATABASE_URL: `sqlite:///${demoDir}/app.db`,
      DATA_DIR: `${demoDir}/data`,
      CONFIG_DIR: `${demoDir}/config`,
      DISK_MIN_FREE_GB: "0",
    },
    stdio: "ignore",
  });
}

function startDev() {
  return spawn("npm", ["run", "dev", "--", "--host", "127.0.0.1", "--port", "5175"], {
    cwd: path.join(root, "frontend"),
    env: { ...process.env, VITE_DEV_PROXY_TARGET: `http://127.0.0.1:${apiPort}` },
    stdio: "ignore",
  });
}

async function login(page) {
  await page.goto(`${appUrl}/login`, { waitUntil: "networkidle" });
  await page.getByLabel(/Nom d.utilisateur/i).fill("admin");
  await page.getByLabel(/Mot de passe/i).fill(demoAdminPassword);
  await page.getByRole("button", { name: /Connexion|Se connecter/i }).click();
  await page.waitForTimeout(1000);
}

const emptyTmdbHome = {
  cinema_films: [],
  streaming_films: [],
  physical_films: [],
  new_series: [],
  on_air_series: [],
  hive_dispos: [],
};

async function mockTmdbHome(page) {
  await page.route("**/api/v1/tmdb-trial/home", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(emptyTmdbHome),
    }),
  );
}

async function clickHiveCardMenuItem(page) {
  const item = page.getByRole("menuitem", { name: /partager sur hive|ne plus partager/i });
  await item.click();
}

async function openCardMenuByTitle(page, titlePart) {
  const card = page.locator(".poster-card").filter({ hasText: titlePart }).first();
  await card.waitFor({ state: "visible", timeout: 60_000 });
  const hit = card.locator(".poster-hit");
  await hit.click({ button: "right" });
  await page.waitForSelector(".pc-menu", { state: "visible" });
}

async function forWidths(page, slug, fn) {
  for (const width of [390, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await fn(width);
    await shot(page, slug, width);
    await page.keyboard.press("Escape");
    await page.waitForTimeout(200);
  }
}

async function capturePartialStates(page) {
  await page.goto(`${appUrl}/medias`, { waitUntil: "networkidle" });
  await page.getByText("Série fictive Epsilon").first().waitFor({ state: "visible", timeout: 60_000 });

  await forWidths(page, "feuille-saison-s1s2", async () => {
    await page.goto(`${appUrl}/medias`, { waitUntil: "networkidle" });
    await openCardMenuByTitle(page, "Série fictive Epsilon");
    await clickHiveCardMenuItem(page);
    await page.waitForSelector(".hive-scope-sheet", { state: "visible" });
    await page.getByLabel("Une saison").check();
    await page.locator(".hive-scope-sheet select").selectOption("1");
    await page.getByText(/Seule la saison choisie|seront partagés/).first().waitFor({ state: "visible" });
  });

  await page.unrouteAll({ behavior: "ignoreErrors" });
  await page.route("**/api/v1/hive/media/*/sharing-scope", async (route) => {
    await new Promise((r) => setTimeout(r, 8000));
    await route.continue();
  });

  await forWidths(page, "menu-partage-chargement", async () => {
    await page.goto(`${appUrl}/medias`, { waitUntil: "networkidle" });
    const card = page.locator(".poster-card").filter({ hasText: "Film fictif Alpha" }).first();
    await card.locator(".poster-hit").click({ button: "right" });
    await page.getByRole("menuitem", { name: /partager sur hive/i }).click();
    await page.waitForTimeout(200);
    await card.locator(".poster-hit").click({ button: "right" });
    await page.getByRole("menuitem", { name: /chargement du partage/i }).waitFor({ state: "visible" });
  });

  await page.unrouteAll({ behavior: "ignoreErrors" });
  await page.route("**/api/v1/hive/media/*/sharing-scope", (route) =>
    route.fulfill({ status: 503, contentType: "application/json", body: '{"detail":"demo"}' }),
  );

  await forWidths(page, "menu-partage-erreur", async () => {
    await page.goto(`${appUrl}/medias`, { waitUntil: "networkidle" });
    const card = page.locator(".poster-card").filter({ hasText: "Film fictif Alpha" }).first();
    await card.locator(".poster-hit").click({ button: "right" });
    await page.getByRole("menuitem", { name: /partager sur hive/i }).click();
    await page.waitForTimeout(400);
    await card.locator(".poster-hit").click({ button: "right" });
    await page.getByRole("menuitem", { name: /partage indisponible/i }).waitFor({ state: "visible" });
  });
}

async function main() {
  await runSeed();
  const meta = JSON.parse(await readFile(`${demoDir}/seed-meta.json`, "utf8"));
  const uvicorn = startUvicorn();
  const dev = startDev();
  await new Promise((r) => setTimeout(r, 9000));
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    await login(page);

    if (captureNoFileOnly) {
      await page.goto(`${appUrl}/medias`, { waitUntil: "networkidle" });
      await page.getByText("Série fictive Vide").first().waitFor({ state: "visible", timeout: 60_000 });
      await forWidths(page, "serie-sans-fichier-menu", async () => {
        await openCardMenuByTitle(page, "Série fictive Vide");
      });
      console.log("meta", JSON.stringify(meta));
      return;
    }

    if (capturePartial) {
      await capturePartialStates(page);
      console.log("meta", JSON.stringify(meta));
      return;
    }

    await page.goto(`${appUrl}/medias`, { waitUntil: "networkidle" });
    await page.waitForTimeout(1500);

    await page.getByText("Film fictif Alpha").first().waitFor({ state: "visible", timeout: 60_000 });

    await forWidths(page, "film-non-partage-menu", async () => {
      await openCardMenuByTitle(page, "Film fictif Alpha");
    });

    await forWidths(page, "film-partage-menu", async () => {
      await openCardMenuByTitle(page, "Film fictif Beta");
    });

    await forWidths(page, "serie-sans-partage-menu", async () => {
      await openCardMenuByTitle(page, "Série fictive Gamma");
    });

    await forWidths(page, "serie-partagee-menu", async () => {
      await openCardMenuByTitle(page, "Série fictive Delta");
    });

    await forWidths(page, "serie-sans-fichier-menu", async () => {
      await openCardMenuByTitle(page, "Série fictive Vide");
    });

    await forWidths(page, "feuille-saison", async () => {
      await page.goto(`${appUrl}/medias`, { waitUntil: "networkidle" });
      await openCardMenuByTitle(page, "Série fictive Epsilon");
      await clickHiveCardMenuItem(page);
      await page.waitForSelector(".hive-scope-sheet", { state: "visible" });
      await page.getByLabel("Une saison").check();
      await page.locator(".hive-scope-sheet select").selectOption("1");
    });

    await forWidths(page, "feuille-episodes-recap", async () => {
      await page.goto(`${appUrl}/medias`, { waitUntil: "networkidle" });
      await openCardMenuByTitle(page, "Série fictive Delta");
      await clickHiveCardMenuItem(page);
      await page.waitForSelector(".hive-scope-sheet", { state: "visible" });
      await page.getByLabel("Épisodes choisis").check();
      const checks = page.locator(".hive-scope-episodes input[type=checkbox]");
      await checks.nth(0).uncheck();
      await page.getByText(/\d+ retrait/).first().waitFor({ state: "visible" });
    });

    await mockTmdbHome(page);
    await page.goto(`${appUrl}/`, { waitUntil: "networkidle" });
    await page.waitForTimeout(1500);
    await forWidths(page, "accueil-pastille-partage", async () => {
      await page.locator(".hive-list-badge", { hasText: "Partagé" }).first().waitFor({ state: "visible" });
    });

    await forWidths(page, "apercu-pastille-partage", async () => {
      await page.goto(`${appUrl}/medias`, { waitUntil: "networkidle" });
      await page.locator(".poster-card").filter({ hasText: "Film fictif Beta" }).locator(".poster-hit").click();
      await page.waitForSelector(".quick", { state: "visible" });
      await page.locator(".quick .hive-list-badge", { hasText: "Partagé" }).waitFor({ state: "visible" });
    });

    await mockTmdbHome(page);
    await page.route("**/api/v1/dashboard/to-sort", (route) =>
      route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          total: 0,
          footer: "Rien n'est arrêté sans votre accord.",
          groups: [],
        }),
      }),
    );
    await page.goto(`${appUrl}/`, { waitUntil: "networkidle" });
    await page.waitForSelector("#home-to-sort", { state: "visible" });
    await forWidths(page, "accueil-a-trier-vide", async () => {
      await page.getByText("Rien à trier").waitFor({ state: "visible" });
    });

    await page.unroute("**/api/v1/dashboard/to-sort");
    await mockTmdbHome(page);
    await page.goto(`${appUrl}/`, { waitUntil: "networkidle" });
    await page.waitForTimeout(1200);
    await forWidths(page, "accueil-a-trier-non-vide", async () => {
      const block = page.locator("#home-to-sort");
      await block.getByRole("heading", { name: "À trier" }).waitFor({ state: "visible" });
      await block.getByText("Série signal démo").waitFor({ state: "visible" });
    });

    console.log("meta", JSON.stringify(meta));
  } finally {
    await browser.close();
    uvicorn.kill("SIGTERM");
    dev.kill("SIGTERM");
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});