// サムネイルを書き出す: node src/thumbnail.mjs → upload/thumbnail.jpg
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
const { chromium } = createRequire(import.meta.url)("playwright");
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
await page.goto(pathToFileURL(path.join(ROOT, "src/thumbnail.html")).href);
await page.evaluate(async () => { await document.fonts.ready; await Promise.all([...document.images].map(i => i.decode())); });
const over = await page.evaluate(() => [...document.querySelectorAll(".c, .tag")].filter(n => {
  const r = document.createRange(); r.selectNodeContents(n); const b = r.getBoundingClientRect(); return b.left < 20 || b.right > 1060;
}).map(n => n.className));
console.log("text outside safe width:", over.length ? over : "none");
await page.screenshot({ path: path.join(ROOT, "upload/thumbnail.jpg"), type: "jpeg", quality: 93 });
await browser.close();
