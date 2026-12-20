// Run against the local production server using an already installed browser.
import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
import { fileURLToPath } from "node:url";

const browser = await chromium.launch({
  channel: process.env.BROWSER_CHANNEL || "chrome",
  headless: true,
});
const folder = new URL("../.local/browser-check/", import.meta.url);
await mkdir(folder, { recursive: true });
const errors = [];
async function check(width, height, mobile) {
  const page = await browser.newPage({ viewport: { width, height } });
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("http://127.0.0.1:8000");
  await page
    .getByRole("heading", { name: "Understand the story inside the code." })
    .waitFor();
  if (!mobile)
    await page.screenshot({ path: fileURLToPath(new URL("home.png", folder)) });
  await page.getByRole("button", { name: "Try sample repository" }).click();
  await page
    .getByRole("heading", { name: "Sample repository · Study planner" })
    .waitFor({ timeout: 30000 });
  await page
    .getByRole("heading", { name: "Start the study planner" })
    .waitFor();
  if (mobile) {
    await page
      .getByLabel("Commit", { exact: true })
      .selectOption({
        label: "2. Add schedule module and connect study duration",
      });
  } else {
    await page
      .getByRole("button", {
        name: "Add schedule module and connect study duration",
      })
      .click();
  }
  await page
    .getByRole("heading", {
      name: "Add schedule module and connect study duration",
    })
    .waitFor();
  assert.match(
    await page.locator(".relationships").innerText(),
    /planner\.py.*added import.*schedule\.py/s,
  );
  await page.screenshot({
    path: fileURLToPath(
      new URL(mobile ? "mobile-graph.png" : "desktop-graph.png", folder),
    ),
    fullPage: true,
  });
  await page.getByRole("tab", { name: "Diff" }).click();
  await page.getByRole("button", { name: /planner\.py/ }).click();
  assert.match(
    await page.getByLabel("Diff for planner.py").innerText(),
    /from schedule import minutes/,
  );
  if (mobile)
    await page
      .locator(".mobile-nav")
      .getByRole("button", { name: "tutor" })
      .click();
  await page.getByRole("button", { name: "Explain this change" }).click();
  await page
    .getByText("Offline explanation · offline", { exact: false })
    .waitFor();
  await page.getByRole("button", { name: /E1 · planner\.py/ }).click();
  await page.getByRole("button", { name: "Close evidence" }).waitFor();
  assert.match(
    await page.locator(".evidence pre").innerText(),
    /from schedule import minutes/,
  );
  assert.equal(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
    true,
    "Horizontal page overflow",
  );
  await page.screenshot({
    path: fileURLToPath(new URL(mobile ? "mobile.png" : "desktop.png", folder)),
    fullPage: true,
  });
  await page.getByRole("button", { name: "Previous" }).click();
  await page
    .getByRole("heading", { name: "Start the study planner" })
    .waitFor();
  await page.close();
  console.log(
    `${width}x${height}: sample, second commit, graph, diff, tutor, evidence, previous passed`,
  );
}
try {
  await check(1440, 900, false);
  await check(390, 844, true);
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
