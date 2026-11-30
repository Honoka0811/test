const { chromium } = require('playwright'); const path = require('path');
(async () => { const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
 await p.goto('file://' + path.join(__dirname, 'render.html')); await p.evaluate(() => document.fonts.ready);
 for (const t of process.argv.slice(3).map(Number)) { await p.evaluate(t => window.render(t), t);
  await p.locator('#c').screenshot({ path: `${process.argv[2]}/f_${t}.png` }); }
 await b.close(); })();
