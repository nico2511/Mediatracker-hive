import { chromium } from "playwright";
import { mkdir, readFile } from "node:fs/promises";
import { spawn } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const out = "/opt/cursor/artifacts";
const demoDir = process.env.MEDIA_DUPLICATES_B5_DEMO_DIR || `/tmp/media-duplicates-b5-${process.pid}`;
const apiPort = Number(process.env.MEDIA_DUPLICATES_B5_API_PORT || "8095");
const appUrl = process.env.MEDIA_DUPLICATES_B5_APP_URL || "http://127.0.0.1:5177";

function demoEnv(name, fallback) {
  const value = process.env[name] || (fallback ? process.env[fallback] : undefined);
  if (!value) {
    throw new Error(`Variable requise : ${name}`);
  }
  return value;
}

const demoSecretKey = demoEnv("MEDIA_DUPLICATES_B5_DEMO_SECRET_KEY", "SECRET_KEY");
const demoAdminPassword = demoEnv("MEDIA_DUPLICATES_B5_DEMO_ADMIN_PASSWORD", "ADMIN_PASSWORD");

async function shot(page, basename, width) {
  await mkdir(out, { recursive: true });
  const suffix = width === 390 ? "telephone-390" : "ordinateur-1440";
  const file = `${out}/${basename}-${suffix}.png`;
  await page.setViewportSize({ width, height: width === 390 ? 844 : 900 });
  await page.screenshot({ path: file, fullPage: true });
  console.log(`saved ${file}`);
}

function runSeed() {
  return new Promise((resolve, reject) => {
    const seed = spawn("python3", [path.join(root, "scripts/seed_media_duplicates_b5_demo.py")], {
      env: {
        ...process.env,
        MEDIA_DUPLICATES_B5_DEMO_DIR: demoDir,
        MEDIA_DUPLICATES_B5_DEMO_SECRET_KEY: demoSecretKey,
        MEDIA_DUPLICATES_B5_DEMO_ADMIN_PASSWORD: demoAdminPassword,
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
  return spawn("npm", ["run", "dev", "--", "--host", "127.0.0.1", "--strictPort", "--port", "5177"], {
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

async function main() {
  if (process.env.MEDIA_DUPLICATES_B5_SKIP_SEED !== "1") {
    await runSeed();
  }
  const meta = JSON.parse(await readFile(path.join(demoDir, "seed-meta.json"), "utf8"));
  const api = startUvicorn();
  await waitForHttpOk(`http://127.0.0.1:${apiPort}/api/v1/health`, "API");
  const dev = startDev();
  await waitForHttpOk(`${appUrl}/`, "Vite");
  const browser = await chromium.launch();
  const page = await browser.newPage();
  try {
  await login(page);
  await page.goto(`${appUrl}/medias?origine=duplicates`, { waitUntil: "networkidle" });
  await page.locator('[data-testid="media-duplicates-panel"]').waitFor({ timeout: 30000 });
  for (const w of [390, 1440]) {
    await shot(page, "doublons-liste", w);
  }
  await page.getByRole("button", { name: "Comparer" }).first().click();
  await page.locator('[data-testid="media-duplicates-compare"]').waitFor();
  for (const w of [390, 1440]) {
    await shot(page, "doublons-comparaison", w);
  }
  await page.getByRole("button", { name: /Garder celle-ci/ }).first().click();
  await page.locator('[data-testid="media-duplicates-preview-dialog"]').waitFor();
  for (const w of [390, 1440]) {
    const suffix = w === 390 ? "telephone-390" : "ordinateur-1440";
    const file = `${out}/doublons-apercu-${suffix}.png`;
    await page.setViewportSize({ width: w, height: w === 390 ? 844 : 900 });
    await page.locator('[data-testid="media-duplicates-preview-dialog"]').screenshot({ path: file });
    console.log(`saved ${file}`);
  }
  console.log(JSON.stringify(meta));
  } finally {
    await browser.close();
    api.kill();
    dev.kill();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});