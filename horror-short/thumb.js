// サムネイル: 灯りの下に立つ「それ」のフレームにタイトルを重ねる → output/thumbnail.jpg
const fs = require('fs'); const path = require('path'); const st = require('./still.js');
(async () => {
  const srv = await st.serve(); const { b, p } = await st.open(srv);
  const url = await p.evaluate(() => {
    window.renderFrame(842 / 30);
    const c = document.getElementById('out'), g = c.getContext('2d');
    g.textAlign = 'center'; g.textBaseline = 'middle'; g.lineJoin = 'round';
    g.font = '800 210px "Shippori Mincho"'; g.shadowColor = 'rgba(0,0,0,0.95)'; g.shadowBlur = 40;
    g.lineWidth = 26; g.strokeStyle = 'rgba(0,0,0,0.9)'; g.strokeText('振り返るな', 540, 1600);
    g.shadowColor = 'rgba(190,0,0,0.8)'; g.shadowBlur = 50; g.fillStyle = '#c2161b'; g.fillText('振り返るな', 540, 1600);
    g.shadowBlur = 0; g.font = '700 64px "Shippori Mincho"'; g.lineWidth = 12; g.strokeText('この地下道では、絶対に。', 540, 1440); g.fillStyle = '#f2efe8'; g.fillText('この地下道では、絶対に。', 540, 1440);
    return c.toDataURL('image/jpeg', 0.92);
  });
  fs.mkdirSync(path.join(__dirname, 'output'), { recursive: true });
  fs.writeFileSync(path.join(__dirname, 'output', 'thumbnail.jpg'), Buffer.from(url.split(',')[1], 'base64'));
  await b.close(); srv.close(); console.log('wrote output/thumbnail.jpg');
})();
