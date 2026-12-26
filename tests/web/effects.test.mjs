// Checks the named effects page of web-improve in a real browser: motion, reduced motion, screen reader text, touch and width.
// Run: node tests/web/effects.test.mjs   (needs Playwright where Node can find it. verify.py skips it otherwise)
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { dirname, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const file = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..", "skills/web-improve/gallery/effects.html");
let chromium;
try {
  ({ chromium } = createRequire(import.meta.url)("playwright"));
} catch {
  console.log("SKIP: Playwright is not installed");
  process.exit(77);
}
const browser = await chromium.launch();
let failed = 0;
async function check(name, options, body) {
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 }, ...options });
  const page = await context.newPage();
  page.setDefaultTimeout(5000);
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto(pathToFileURL(file).href);
  try {
    await body(page);
    assert.deepEqual(errors, []);
    console.log(`pass  ${name}`);
  } catch (error) {
    failed += 1;
    console.log(`FAIL  ${name}: ${error.message.split("\n")[0]}`);
  } finally {
    await context.close();
  }
}
const heard = (page, id) => page.textContent(`#${id} .visually-hidden`);
const still = { reducedMotion: "reduce" };

await check("carousel: the scroll changes the item, forward and back", {}, async (page) => {
  await page.evaluate(() => scrollTo(0, document.getElementById("scene").offsetHeight - innerHeight));
  await page.waitForFunction(() => document.querySelector("#name .visually-hidden").textContent === "Archive notebook");
  assert.equal(await heard(page, "price"), "$1,250,000");
  await page.evaluate(() => scrollTo(0, 0));
  await page.waitForFunction(() => document.querySelector("#name .visually-hidden").textContent === "Field notebook");
});
await check("carousel: a button reaches an item with the keyboard", {}, async (page) => {
  await page.focus("#dots button:nth-child(3)");
  await page.keyboard.press("Enter");
  await page.waitForFunction(() => document.querySelector('#dots [aria-pressed="true"]').textContent === "3");
});
await check("odometer: the strips end on the digits of the price", {}, async (page) => {
  const digits = await page.$$eval("#price .strip", (all) => all.map((s) => s.style.getPropertyValue("--d")).join(""));
  assert.equal(digits, "12500");
});
await check("magnetic button: the face moves and the area that reacts stays", {}, async (page) => {
  const area = () => page.$eval("#add", (e) => { const b = e.getBoundingClientRect(); return [b.x, b.y, b.width, b.height]; });
  const before = await area();
  await page.mouse.move(before[0] + before[2] - 8, before[1] + before[3] / 2);
  await page.waitForFunction(() => parseFloat(document.getElementById("add").style.getPropertyValue("--mx")) > 5);
  assert.deepEqual(await area(), before);
});
await check("fly to the bag: the count and a detailed message change at once and the copy is removed", {}, async (page) => {
  await page.click("#add");
  assert.equal(await page.textContent("#count"), "1");
  assert.equal(await page.textContent("#confirm"), "Field notebook, $12,500, is in your bag. You have 1 item.");
  assert.equal(await page.locator(".flyer").count(), 1);
  await page.waitForFunction(() => !document.querySelector(".flyer"));
});
await check("preview: it follows a mouse over the rows and leaves with it", {}, async (page) => {
  await page.hover("#rows a");
  assert.equal(await page.getAttribute("#follow", "data-on"), "true");
  await page.mouse.move(5, 5);
  assert.equal(await page.getAttribute("#follow", "data-on"), "false");
});
await check("filters: a chip removes itself, the shape shows while it waits, focus is kept", {}, async (page) => {
  await page.waitForSelector('#results[aria-busy="false"]');
  assert.equal(await page.textContent("#total"), "1 result");
  await page.click('[aria-label="Remove filter Plain"]');
  assert.equal(await page.locator("#results .bone.cover").count(), 2);
  assert.equal(await page.evaluate(() => document.activeElement.getAttribute("aria-label")), "Remove filter A5");
  await page.waitForSelector('#results[aria-busy="false"]');
  assert.equal(await page.textContent("#total"), "2 results");
});
await check("reduced motion: every action works and nothing travels", still, async (page) => {
  await page.click("#dots button:nth-child(2)");
  assert.equal(await heard(page, "name"), "Studio notebook");
  assert.equal(await page.evaluate(() => scrollY), 0);
  await page.hover("#add");
  assert.equal(await page.$eval("#add", (e) => e.style.getPropertyValue("--mx")), "0px");
  await page.click("#add");
  assert.equal(await page.locator(".flyer").count(), 0);
  assert.equal(await page.textContent("#count"), "1");
  assert.equal(await page.evaluate(() => document.getAnimations().length), 0);
});
for (const width of [320, 360, 768, 1920]) {
  await check(`no horizontal scroll at ${width} px, with touch`, { viewport: { width, height: 800 }, hasTouch: true }, async (page) => {
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width);
    await page.tap("#add");
    assert.equal(await page.textContent("#count"), "1");
  });
}
await browser.close();
process.exit(failed ? 1 : 0);
