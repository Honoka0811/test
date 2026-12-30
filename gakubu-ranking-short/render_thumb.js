// サムネイルを書き出す: thumbnail_16x9.jpg (1280x720) と thumbnail_9x16.jpg (1080x1920)
const { chromium } = require("playwright");
const path = require("path");
(async () => {
  const browser = await chromium.launch();
  for (const [m, w, h, name] of [["h", 1280, 720, "thumbnail_16x9.jpg"], ["v", 1080, 1920, "thumbnail_9x16.jpg"]]) {
    const page = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
    await page.goto("file://" + path.join(__dirname, "thumbnail.html") + "?m=" + m);
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: path.join(__dirname, name), type: "jpeg", quality: 94 });
    await page.close();
  }
  await browser.close();
})();
