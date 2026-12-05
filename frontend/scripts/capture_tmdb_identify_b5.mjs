import { chromium } from "playwright";
import { mkdir, readFile } from "node:fs/promises";
import { readFileSync } from "node:fs";
import { execSync, spawn } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const out = "/opt/cursor/artifacts";
const demoDir = process.env.TMDB_IDENTIFY_B5_DEMO_DIR || `/tmp/tmdb-identify-b5-${process.pid}`;
const apiPort = Number(process.env.TMDB_IDENTIFY_B5_API_PORT || "8094");
const appUrl = process.env.TMDB_IDENTIFY_B5_APP_URL || "http://127.0.0.1:5176";

function demoEnv(name, fallback) {
  const value = process.env[name] || (fallback ? process.env[fallback] : undefined);
  if (!value) {
    throw new Error(`Variable d'environnement requise : ${name}${fallback ? ` ou ${fallback}` : ""}`);
  }
  return value;
}

const demoSecretKey = demoEnv("TMDB_IDENTIFY_B5_DEMO_SECRET_KEY", "SECRET_KEY");
const demoAdminPassword = demoEnv("TMDB_IDENTIFY_B5_DEMO_ADMIN_PASSWORD", "ADMIN_PASSWORD");

async function shotList(page, width) {
  await mkdir(out, { recursive: true });
  const file = `${out}/a-identifier-liste-${width === 390 ? "telephone" : "ordinateur"}-${width}.png`;
  await page.setViewportSize({ width, height: width === 390 ? 844 : 900 });
  await page.screenshot({ path: file, fullPage: true });
  console.log(`saved ${file}`);
}

async function shotDialog(page, basename, width) {
  await mkdir(out, { recursive: true });
  const suffix = width === 390 ? "telephone-390" : "ordinateur-1440";
  const file = `${out}/${basename}-${suffix}.png`;
  await page.setViewportSize({ width, height: width === 390 ? 844 : 900 });
  const dialog = page.locator('[data-testid="tmdb-identify-assoc-dialog"]');
  await dialog.waitFor({ state: "visible" });
  await dialog.screenshot({ path: file });
  console.log(`saved ${file}`);
}

async function shotNamedCard(page, locator, basename, width) {
  await mkdir(out, { recursive: true });
  const suffix = width === 390 ? "telephone-390" : "ordinateur-1440";
  const file = `${out}/${basename}-${suffix}.png`;
  await page.setViewportSize({ width, height: width === 390 ? 844 : 900 });
  await locator.screenshot({ path: file });
  console.log(`saved ${file}`);
}

async function shotSearchPanel(page, width) {
  await mkdir(out, { recursive: true });
  const suffix = width === 390 ? "telephone-390" : "ordinateur-1440";
  const file = `${out}/a-identifier-recherche-${suffix}.png`;
  await page.setViewportSize({ width, height: width === 390 ? 844 : 900 });
  const card = page.locator(".tmdb-identify-card").filter({ hasText: "Exemple Atelier" });
  await card.screenshot({ path: file });
  console.log(`saved ${file}`);
}

function runSeed() {
  return new Promise((resolve, reject) => {
    const seed = spawn("python3", [path.join(root, "scripts/seed_tmdb_identify_b5_demo.py")], {
      env: {
        ...process.env,
        TMDB_IDENTIFY_B5_DEMO_DIR: demoDir,
        TMDB_IDENTIFY_B5_DEMO_SECRET_KEY: demoSecretKey,
        TMDB_IDENTIFY_B5_DEMO_ADMIN_PASSWORD: demoAdminPassword,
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
      DATABASE_URL: `sqlite:///${demoDir}/app.db`,
      DATA_DIR: `${demoDir}/data`,
      CONFIG_DIR: `${demoDir}/config`,
      DISK_MIN_FREE_GB: "0",
    },
    stdio: "ignore",
  });
}

function startDev() {
  return spawn("npm", ["run", "dev", "--", "--host", "127.0.0.1", "--strictPort", "--port", "5176"], {
    cwd: path.join(root, "frontend"),
    env: { ...process.env, VITE_DEV_PROXY_TARGET: `http://127.0.0.1:${apiPort}` },
    stdio: "ignore",
  });
}

async function login(page) {
  await page.goto(`${appUrl}/login`, { waitUntil: "domcontentloaded" });
  await page.getByLabel(/Nom d.utilisateur/i).fill("admin");
  await page.getByLabel(/Mot de passe/i).fill(demoAdminPassword);
  await page.getByRole("button", { name: /Connexion|Se connecter/i }).click();
  await page.waitForURL((url) => !url.pathname.endsWith("/login"), { timeout: 30000 });
}

/** Vignette 2:3 (92×138) pour la démo capture sans réseau TMDB. */
async function mockPosterImages(page) {
  const poster23 = readFileSync(path.join(root, "tests/fixtures/exemple-poster-92x138.png"));
  const posterWide = readFileSync(path.join(root, "tests/fixtures/exemple-poster-wide-200x80.png"));
  await page.route(/\/api\/v1\/images\/poster\//, async (route) => {
    const url = route.request().url();
    const body = url.includes("wide-demo") || url.includes("affiche-wide") ? posterWide : poster23;
    await route.fulfill({
      status: 200,
      contentType: "image/png",
      body,
      headers: { "Cache-Control": "no-store" },
    });
  });
}

async function mockTmdbSearch(page) {
  await page.route("**/api/v1/metadata/tmdb/search**", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        items: [
          {
            tmdb_id: 501,
            media_type: "series",
            title: "Exemple Atelier",
            year: 2024,
            overview: "Synopsis démo.",
            poster_url: null,
            season_count: 1,
            episode_count: 8,
            runtime: null,
          },
          {
            tmdb_id: 502,
            media_type: "series",
            title: "Exemple Atelier",
            year: 2025,
            overview: "Synopsis démo.",
            poster_url: null,
            season_count: 2,
            episode_count: 12,
            runtime: null,
          },
        ],
      }),
    });
  });
}

async function waitForHttpOk(url, label, timeoutMs = 90000) {
  const deadline = Date.now() + timeoutMs;
  let lastError = "";
  while (Date.now() < deadline) {
    try {
      const res = await fetch(url);
      if (res.ok) {
        return;
      }
      lastError = `${label} HTTP ${res.status}`;
    } catch (err) {
      lastError = err instanceof Error ? err.message : String(err);
    }
    await new Promise((r) => setTimeout(r, 1000));
  }
  throw new Error(`${label} indisponible : ${lastError}`);
}

async function main() {
  if (process.env.TMDB_IDENTIFY_B5_SKIP_SEED !== "1") {
    await runSeed();
  }
  await readFile(`${demoDir}/seed-meta.json`, "utf8");
  try {
    execSync("pkill -f 'vite.*5176' || true");
    execSync(`pkill -f 'run_demo_api.py.*${apiPort}' || true`);
  } catch {
    /* ignore */
  }
  await new Promise((r) => setTimeout(r, 1500));
  const api = startUvicorn();
  await waitForHttpOk(`http://127.0.0.1:${apiPort}/api/v1/csrf`, "API démo");
  const dev = startDev();
  await waitForHttpOk(`${appUrl}/login`, "Vite");
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await mockTmdbSearch(page);
  await mockPosterImages(page);
  await login(page);
  const mediaLoaded = page.waitForResponse(
    (r) => r.url().includes("/api/v1/media") && r.status() === 200,
    { timeout: 60000 },
  );
  await page.goto(`${appUrl}/medias?origine=tmdb_pending`, { waitUntil: "domcontentloaded" });
  await mediaLoaded;
  await page.waitForSelector('[data-testid="tmdb-identify-panel"]', { timeout: 45000 });

  await shotList(page, 1440);
  await shotList(page, 390);

  const veilleurs = page.locator(".tmdb-identify-card").filter({ hasText: "Exemple Veilleurs" });
  await veilleurs
    .locator("section")
    .filter({ hasText: "Candidats proposés" })
    .getByRole("button", { name: "Valider" })
    .first()
    .click();
  await shotDialog(page, "confirmation-association", 1440);
  await shotDialog(page, "confirmation-association", 390);
  await page.locator(".tmdb-identify-assoc").getByRole("button", { name: "Annuler" }).click();

  const proposedSection = veilleurs.locator("section").filter({ hasText: "Candidats proposés" });
  await proposedSection.locator("li").nth(1).getByRole("button", { name: "Valider" }).click();
  await shotDialog(page, "confirmation-etats-deja-utilise", 1440);
  await shotDialog(page, "confirmation-etats-deja-utilise", 390);
  await page.locator(".tmdb-identify-assoc").getByRole("button", { name: "Annuler" }).click();

  const digue = page.locator(".tmdb-identify-card").filter({ hasText: "Exemple Digue" });
  await digue.getByRole("button", { name: "Valider" }).click();
  await shotDialog(page, "confirmation-etats-hors-tolerance", 1440);
  await shotDialog(page, "confirmation-etats-hors-tolerance", 390);
  await page.locator(".tmdb-identify-assoc").getByRole("button", { name: "Annuler" }).click();

  const atelier = page.locator(".tmdb-identify-card").filter({ hasText: "Exemple Atelier" });
  await atelier.getByRole("button", { name: "Rechercher autrement" }).click();
  await page.waitForTimeout(500);
  await shotSearchPanel(page, 1440);
  await shotSearchPanel(page, 390);

  const vide = page.locator(".tmdb-identify-card").filter({ hasText: "Exemple Vide" });
  await shotNamedCard(page, vide, "a-identifier-chercher-candidats", 1440);
  await shotNamedCard(page, vide, "a-identifier-chercher-candidats", 390);

  const veilleursCand = veilleurs.locator(".tmdb-identify-candidates li").first();
  await shotNamedCard(page, veilleursCand, "a-identifier-vignette-candidat", 1440);
  await shotNamedCard(page, veilleursCand, "a-identifier-vignette-candidat", 390);

  await shotList(page, 1440);
  await shotNamedCard(
    page,
    page.locator(".tmdb-identify-panel"),
    "a-identifier-panneau-vignettes",
    1440,
  );
  await shotNamedCard(
    page,
    page.locator(".tmdb-identify-panel"),
    "a-identifier-panneau-vignettes",
    390,
  );

  await browser.close();
  api.kill("SIGTERM");
  dev.kill("SIGTERM");
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});