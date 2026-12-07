import { chromium } from "playwright";
import { mkdir, readFile } from "node:fs/promises";
import { spawn } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const out = "/opt/cursor/artifacts";
const demoDir = process.env.CORBEILLE_FICHES_B5_DEMO_DIR || process.env.MEDIA_DUPLICATES_B5_DEMO_DIR || `/tmp/corbeille-fiches-b5-${process.pid}`;
const portSalt = process.pid % 500;
const apiPort = Number(
  process.env.CORBEILLE_FICHES_B5_API_PORT || process.env.MEDIA_DUPLICATES_B5_API_PORT || String(8600 + portSalt),
);
const devPort = Number(process.env.CORBEILLE_FICHES_B5_DEV_PORT || String(5200 + portSalt));
const appUrl = process.env.CORBEILLE_FICHES_B5_APP_URL || `http://127.0.0.1:${devPort}`;

function demoEnv(name, fallback) {
  const value = process.env[name] || (fallback ? process.env[fallback] : undefined);
  if (!value) {
    throw new Error(`Variable requise : ${name}`);
  }
  return value;
}

const demoSecretKey = demoEnv("CORBEILLE_FICHES_B5_DEMO_SECRET_KEY", "MEDIA_DUPLICATES_B5_DEMO_SECRET_KEY");
const demoAdminPassword = demoEnv(
  "CORBEILLE_FICHES_B5_DEMO_ADMIN_PASSWORD",
  "MEDIA_DUPLICATES_B5_DEMO_ADMIN_PASSWORD",
);

async function shot(page, basename, width) {
  await mkdir(out, { recursive: true });
  const suffix = width === 390 ? "telephone-390" : "ordinateur-1440";
  const file = `${out}/${basename}-${suffix}.png`;
  await page.setViewportSize({ width, height: width === 390 ? 844 : 900 });
  await page.screenshot({ path: file, fullPage: true });
  console.log(`saved ${file}`);
}

function runSeed(withTrash) {
  return new Promise((resolve, reject) => {
    const seed = spawn("python3", [path.join(root, "scripts/seed_media_duplicates_b5_demo.py")], {
      env: {
        ...process.env,
        MEDIA_DUPLICATES_B5_DEMO_DIR: demoDir,
        MEDIA_DUPLICATES_B5_DEMO_SECRET_KEY: demoSecretKey,
        MEDIA_DUPLICATES_B5_DEMO_ADMIN_PASSWORD: demoAdminPassword,
        MEDIA_DUPLICATES_B5_SEED_TRASH: withTrash ? "1" : "0",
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
  return spawn("npm", ["run", "dev", "--", "--host", "127.0.0.1", "--strictPort", "--port", String(devPort)], {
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

async function waitForHttpOk(url, label, timeoutMs = 90000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const res = await fetch(url);
      if (res.ok || res.status === 401) {
        return;
      }
    } catch {
      /* retry */
    }
    await new Promise((r) => setTimeout(r, 1000));
  }
  throw new Error(`${label} indisponible`);
}

async function openFichesTab(page) {
  await page.goto(`${appUrl}/reglages/corbeille`, { waitUntil: "networkidle" });
  await page.locator('[data-testid="corbeille-bloc-contenu"]').waitFor();
  await page.locator('[data-testid="corbeille-tab-fiches"]').click();
  await page.locator('[data-testid="media-fiche-trash-panel"]').waitFor({ timeout: 30000 });
}

async function main() {
  let api;
  let dev;
  const browser = await chromium.launch();
  const page = await browser.newPage();
  try {
    if (process.env.CORBEILLE_FICHES_B5_SKIP_SEED !== "1") {
      await runSeed(false);
    }
    api = startUvicorn();
    await waitForHttpOk(`http://127.0.0.1:${apiPort}/api/v1/health`, "API");
    dev = startDev();
    await waitForHttpOk(`${appUrl}/`, "Vite");
    await login(page);
    await openFichesTab(page);
    await page.locator('[data-testid="media-fiche-trash-empty"]').waitFor({ timeout: 30000 });
    for (const w of [390, 1440]) {
      await shot(page, "corbeille-fiches-vide", w);
    }
    await page.close();
    api.kill();
    dev.kill();
    api = undefined;
    dev = undefined;

    if (process.env.CORBEILLE_FICHES_B5_SKIP_SEED !== "1") {
      await runSeed(true);
    }
    await readFile(path.join(demoDir, "seed-meta.json"), "utf8");
    api = startUvicorn();
    await waitForHttpOk(`http://127.0.0.1:${apiPort}/api/v1/health`, "API");
    dev = startDev();
    await waitForHttpOk(`${appUrl}/`, "Vite");
    const page2 = await browser.newPage();
    await login(page2);
    await openFichesTab(page2);
    await page2.locator('[data-testid="media-fiche-trash-card"]').first().waitFor({ timeout: 60000 });
    await page2.locator('[data-testid="media-fiche-trash-card"]').first().scrollIntoViewIfNeeded();
    for (const w of [390, 1440]) {
      await shot(page2, "corbeille-fiches-liste", w);
    }
    await page2.locator("button.media-fiche-trash-restore-btn").first().click();
    await page2.locator('[data-testid="media-fiche-trash-restore-preview"]').waitFor();
    for (const w of [390, 1440]) {
      await shot(page2, "corbeille-fiches-apercu", w);
    }
    await page2.close();
  } finally {
    await browser.close();
    api?.kill();
    dev?.kill();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});