// video.html を1コマずつ撮影して build/frames/ に連番画像を書き出す。
// 使い方: node src/render.mjs            … 全コマ
//         node src/render.mjs --stills   … 確認用に各シーンの静止画だけ
import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

// グローバルに入っている playwright を使う（ESM の import は NODE_PATH を見ないため require で読む）
const { chromium } = createRequire(import.meta.url)("playwright");

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const data = JSON.parse(fs.readFileSync(path.join(ROOT, "src/scenes.json"), "utf8"));
const tl = JSON.parse(fs.readFileSync(path.join(ROOT, "build/timeline.json"), "utf8"));
const { width, height, fps } = data.meta;
const stills = process.argv.includes("--stills");
const WORKERS = 4;

const browser = await chromium.launch();

async function openPage() {
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
  page.on("pageerror", e => { console.error("page error:", e.message); process.exitCode = 1; });
  await page.goto(pathToFileURL(path.join(ROOT, "src/video.html")).href);
  await page.evaluate(([d, t]) => window.setup(d, t), [data, tl]);
  return page;
}

if (stills) {
  const dir = path.join(ROOT, "build/stills");
  fs.mkdirSync(dir, { recursive: true });
  const page = await openPage();
  // 各シーンの終わり際（全要素が出そろった状態）と、切り替わりの途中を撮る
  const times = tl.scenes.map(s => [s.id, s.lines.at(-1).end - 0.05]);
  times.push(["x-transition", tl.scenes[1].end - 0.05], ["x-boat-mid", tl.scenes[1].lines[2].start + 0.15]);
  for (const [name, t] of times) {
    await page.evaluate(x => window.renderAt(x), t);
    await page.screenshot({ path: path.join(dir, `${name}.png`) });
  }
  // 文字のはみ出しチェック
  const overflow = await page.evaluate(() => [...document.querySelectorAll(".row .v, .row .v2, .name, .cap span, .big, .t1, .t2, .cta span, .foot")]
    .filter(n => { const r = n.getBoundingClientRect(); const p = n.closest(".vs, .head, #subs, .scene").getBoundingClientRect();
                   return n.scrollWidth > n.clientWidth + 1 || r.width > 1000 || (n.closest(".vs") && r.right > p.right - 20); })
    .map(n => n.textContent.trim().slice(0, 30)));
  console.log("overflow:", overflow.length ? overflow : "none");
  const capH = await page.evaluate(() => Math.max(...[...document.querySelectorAll(".cap span")].map(n => n.getBoundingClientRect().height)));
  console.log("max caption height:", Math.round(capH));
} else {
  const dir = path.join(ROOT, "build/frames");
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(dir, { recursive: true });
  const total = Math.round(tl.duration * fps);
  let next = 0, done = 0;
  await Promise.all(Array.from({ length: WORKERS }, async () => {
    const page = await openPage();
    while (next < total) {
      const f = next++;
      await page.evaluate(x => window.renderAt(x), f / fps);
      await page.screenshot({ path: path.join(dir, `f${String(f).padStart(5, "0")}.jpg`), type: "jpeg", quality: 95 });
      if (++done % 300 === 0) console.log(`${done}/${total}`);
    }
  }));
  console.log(`rendered ${total} frames`);
}
await browser.close();
