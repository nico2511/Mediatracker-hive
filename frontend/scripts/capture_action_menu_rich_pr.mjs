import { chromium } from "playwright";
import { mkdir, readFile } from "node:fs/promises";
import { createHash } from "node:crypto";
import { spawn } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const out = process.env.ACTION_MENU_CAPTURE_OUT || "/opt/cursor/artifacts";
const label = process.env.ACTION_MENU_CAPTURE_LABEL || "apres";
const demoDir = process.env.ACTION_MENU_DEMO_DIR || `/tmp/action-menu-demo-${process.pid}`;
const apiPort = Number(process.env.ACTION_MENU_API_PORT || "8089");
const devPort = process.env.ACTION_MENU_DEV_PORT || "5183";
const appUrl = process.env.ACTION_MENU_APP_URL || `http://127.0.0.1:${devPort}`;

async function shot(page, name) {
  await mkdir(out, { recursive: true });
  const file = `${out}/${name}`;
  await page.screenshot({ path: file, fullPage: false });
  const buf = await readFile(file);
  const sha = createHash("sha256").update(buf).digest("hex").slice(0, 16);
  console.log(`ASSERT_UI saved ${file} sha256:${sha}`);
}

function runSeed() {
  return new Promise((resolve, reject) => {
    const seed = spawn("python3", [path.join(root, "scripts/seed_t8_ui_demo.py")], {
      env: { ...process.env, T8_UI_DEMO_DIR: demoDir, ADMIN_PASSWORD: "Choix-Solide-42!" },
      stdio: "inherit",
    });
    seed.on("close", (code) => (code === 0 ? resolve() : reject(new Error(`seed exit ${code}`))));
  });
}

function startUvicorn() {
  return spawn(
    "python3",
    ["-m", "uvicorn", "mediatracker.api.app:app", "--host", "127.0.0.1", "--port", String(apiPort)],
    {
      cwd: root,
      env: {
        ...process.env,
        PYTHONPATH: `${root}/backend:${root}`,
        SECRET_KEY: "t8-demo-secret-key-012345678901",
        ADMIN_PASSWORD: "Choix-Solide-42!",
        DATABASE_URL: `sqlite:///${demoDir}/app.db`,
        DATA_DIR: `${demoDir}/data`,
        CONFIG_DIR: `${demoDir}/config`,
        DISK_MIN_FREE_GB: "0",
      },
      stdio: "ignore",
    },
  );
}

function startDev() {
  return spawn("npm", ["run", "dev", "--", "--host", "127.0.0.1", "--port", devPort], {
    cwd: path.join(root, "frontend"),
    env: {
      ...process.env,
      VITE_DEV_PROXY_TARGET: `http://127.0.0.1:${apiPort}`,
    },
    stdio: "ignore",
  });
}

async function login(page) {
  await page.goto(`${appUrl}/login`, { waitUntil: "networkidle" });
  await page.getByLabel(/Nom d.utilisateur/i).fill("admin");
  await page.getByLabel(/Mot de passe/i).fill("Choix-Solide-42!");
  await page.getByRole("button", { name: /Connexion|Se connecter/i }).click();
  await page.waitForTimeout(800);
}

async function openFicheMoreMenu(page, width) {
  const desktop = width > 720;
  const scope = desktop ? page.locator(".fiche-action-bar") : page.locator(".fiche-layout-b");
  const trigger = scope.locator(".more-actions .action-menu-trigger, .fiche-secondary-actions .action-menu-trigger").first();
  await trigger.waitFor({ state: "attached", timeout: 30_000 });
  await trigger.scrollIntoViewIfNeeded();
  await trigger.click({ force: true });
  await page.getByRole("menu", { name: "Plus d'actions sur la fiche" }).first().waitFor({ state: "visible", timeout: 10_000 });
}

async function captureFicheFollowed(page, width) {
  await page.setViewportSize({ width, height: width <= 420 ? 844 : 900 });
  await page.waitForTimeout(300);
  await openFicheMoreMenu(page, width);
  const pop = page.getByRole("menu", { name: "Plus d'actions sur la fiche" }).first();
  await shot(page, `action-menu-fiche-suivie-${width}px-${label}.png`);
  await pop.evaluate((el) => {
    el.style.position = "fixed";
    el.style.left = "8px";
    el.style.top = "48px";
    el.style.maxHeight = "none";
    el.style.overflow = "visible";
  });
  await pop.screenshot({ path: `${out}/action-menu-fiche-suivie-popover-${width}px-${label}.png` });
  await page.keyboard.press("Escape");
}

async function captureSeasonEpisode(page, width) {
  await page.setViewportSize({ width, height: width <= 420 ? 844 : 900 });
  await page.waitForTimeout(300);
  const seasonToggle = page.locator("[data-fiche-season] .chev-btn").first();
  const seasonBody = page.locator("[data-fiche-season] .episode-list").first();
  if ((await seasonBody.isVisible().catch(() => false)) === false) {
    await seasonToggle.click();
    await seasonBody.waitFor({ state: "visible", timeout: 10_000 });
  }
  const seasonTrigger = page.locator(".season-ctrl .action-menu-trigger").first();
  await seasonTrigger.waitFor({ state: "visible", timeout: 20_000 });
  await seasonTrigger.click({ force: true });
  const seasonMenu = page.getByRole("menu", { name: "Plus d'actions sur la saison" }).first();
  await seasonMenu.getByRole("menuitem", { name: "Marquer la saison comme vue" }).waitFor({ state: "visible", timeout: 10_000 });
  const pop = seasonMenu;
  await pop.screenshot({ path: `${out}/action-menu-saison-popover-${width}px-${label}.png` });
  await page.keyboard.press("Escape");

  const epTrigger = page.locator(".ep-ctrl .action-menu-trigger").first();
  await epTrigger.click({ force: true });
  let epMenu = page.getByRole("menu", { name: "Plus d'actions sur l'épisode" }).first();
  if ((await epMenu.isVisible().catch(() => false)) === false) {
    epMenu = page.locator(".action-menu-popover:visible").last();
  }
  await epMenu.waitFor({ state: "visible", timeout: 10_000 });
  await epMenu.screenshot({
    path: `${out}/action-menu-episode-popover-${width}px-${label}.png`,
  });
  await page.keyboard.press("Escape");
}

async function main() {
  await runSeed();
  const meta = JSON.parse(await readFile(`${demoDir}/seed-meta.json`, "utf8"));
  const mediaId = meta.media_id_series;
  const uvicorn = startUvicorn();
  const dev = startDev();
  await new Promise((r) => setTimeout(r, 8000));
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    await login(page);
    await page.goto(`${appUrl}/medias/${mediaId}`, { waitUntil: "domcontentloaded", timeout: 60_000 });
    await page.waitForTimeout(2000);
    const followBtn = page.getByRole("button", { name: /Suivre/i });
    if (await followBtn.isVisible().catch(() => false)) {
      await followBtn.click();
      await page.waitForTimeout(1000);
    }
    await page.locator(".fiche-layout-b, .fiche-action-bar").first().waitFor({ state: "attached", timeout: 30_000 });
    for (const width of [390, 1440]) {
      await captureFicheFollowed(page, width);
      await captureSeasonEpisode(page, width);
    }
    await page.close();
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