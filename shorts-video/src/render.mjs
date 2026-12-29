// video.html を1コマずつ撮影して build/frames/ に連番画像を書き出す。
// 使い方: node src/render.mjs            … 全コマ
//         node src/render.mjs --stills   … 確認用に各シーンの静止画だけ
//         node src/render.mjs --patch    … 字幕の切り替わり付近のコマだけ撮り直す
//         node src/render.mjs --scenes=nda,outro … 指定したシーンのコマだけ撮り直す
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
  // 各シーンの終わり際（全要素が出そろった状態）と、数字が伸びている途中を撮る
  const times = tl.scenes.map(s => [s.id, s.lines.at(-1).end - 0.05]);
  times.push(["x-count-mid", tl.scenes[1].lines[2].start + 0.12], ["x-outro-end", tl.duration - 0.1]);
  for (const [name, t] of times) {
    await page.evaluate(x => window.renderAt(x), t);
    await page.screenshot({ path: path.join(dir, `${name}.png`) });
  }
  // 文字のはみ出しチェック（画面の左右 40px より外に出ていないか）
  const overflow = await page.evaluate(() => [...document.querySelectorAll(".name, .num, .stat span, .fact span, .badge span, .big, .big2 span, .sub span, .tr .n, .cap span, .ttl")]
    .filter(n => { const r = n.getBoundingClientRect(); return n.scrollWidth > n.clientWidth + 1 || r.width > 1000; })
    .map(n => n.textContent.trim().slice(0, 30)));
  console.log("overflow:", overflow.length ? overflow : "none");
  const rowFit = await page.evaluate(() => [...document.querySelectorAll(".tr")].filter(r => r.querySelector(".n").scrollWidth > r.querySelector(".n").clientWidth + 1).map(r => r.textContent.trim()));
  console.log("table rows clipped:", rowFit.length ? rowFit : "none");
  const capH = await page.evaluate(() => Math.max(...[...document.querySelectorAll(".cap span")].map(n => n.getBoundingClientRect().height)));
  console.log("max caption height:", Math.round(capH));
} else {
  const dir = path.join(ROOT, "build/frames");
  const total = Math.round(tl.duration * fps);
  // --patch: 字幕の切り替わり付近のコマだけ撮り直す（字幕まわりを直したとき用）
  const patch = process.argv.includes("--patch");
  let list = Array.from({ length: total }, (_, f) => f);
  // --scenes=nda,outro: 指定したシーンのコマだけ撮り直す（画面の文字だけ直したとき用）
  const only = (process.argv.find(a => a.startsWith("--scenes=")) || "").slice(9).split(",").filter(Boolean);
  if (patch) {
    const starts = tl.scenes.flatMap(s => s.lines.map(l => l.start));
    list = list.filter(f => starts.some(st => f / fps > st - 0.25 && f / fps < st + 0.15));
  } else if (only.length) {
    const spans = tl.scenes.map((s, i) => [s.id, s.start - 0.8, (tl.scenes[i + 1] ? tl.scenes[i + 1].start : tl.duration) + 0.8]).filter(x => only.includes(x[0]));
    list = list.filter(f => spans.some(x => f / fps >= x[1] && f / fps <= x[2]));
  } else {
    fs.rmSync(dir, { recursive: true, force: true });
  }
  fs.mkdirSync(dir, { recursive: true });
  let next = 0, done = 0;
  await Promise.all(Array.from({ length: WORKERS }, async () => {
    const page = await openPage();
    while (next < list.length) {
      const f = list[next++];
      await page.evaluate(x => window.renderAt(x), f / fps);
      await page.screenshot({ path: path.join(dir, `f${String(f).padStart(5, "0")}.jpg`), type: "jpeg", quality: 95 });
      if (++done % 300 === 0) console.log(`${done}/${total}`);
    }
  }));
  console.log(`rendered ${list.length} frames`);
}
await browser.close();
