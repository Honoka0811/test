// template.html を 1 フレームずつ描画して build/frames/*.jpg に保存する。
// 使い方: node render.js            … 全フレーム
//         node render.js 3.2 12.5   … 指定秒のフレームだけ build/preview_*.png に保存(確認用)
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const HERE = __dirname;
const TL = JSON.parse(fs.readFileSync(path.join(HERE, "build/timeline.json"), "utf8"));
const SCRIPT = JSON.parse(fs.readFileSync(path.join(HERE, "script.json"), "utf8"));
const WORKERS = 4;

async function openPage(browser) {
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on("pageerror", e => { console.error("page error:", e.message); process.exitCode = 1; });
  await page.addInitScript(([s, t]) => { window.SCRIPT = s; window.TL = t; }, [SCRIPT, TL]);
  await page.goto("file://" + path.join(HERE, "template.html"));
  await page.evaluate(() => init());
  return page;
}

(async () => {
  const browser = await chromium.launch();
  const times = process.argv.slice(2).map(Number);
  if (times.length) {
    const page = await openPage(browser);
    for (const t of times) {
      await page.evaluate(t => renderAt(t), t);
      await page.screenshot({ path: path.join(HERE, `build/preview_${t.toFixed(2)}.png`) });
    }
  } else {
    const dir = path.join(HERE, "build/frames");
    fs.rmSync(dir, { recursive: true, force: true });
    fs.mkdirSync(dir, { recursive: true });
    let next = 0, done = 0;
    await Promise.all([...Array(WORKERS)].map(async () => {
      const page = await openPage(browser);
      while (next < TL.frames) {
        const f = next++;
        await page.evaluate(t => renderAt(t), f / TL.fps);
        await page.screenshot({ path: path.join(dir, String(f).padStart(5, "0") + ".jpg"), type: "jpeg", quality: 95 });
        if (++done % 300 === 0) console.log(`${done}/${TL.frames}`);
      }
    }));
    console.log(`rendered ${done} frames`);
  }
  await browser.close();
})();
