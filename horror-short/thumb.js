// サムネイル 3 案を書き出す → output/thumbnail_A.jpg ほか(A は output/thumbnail.jpg にもコピー)
const fs = require('fs'); const path = require('path'); const st = require('./still.js');
const V = [
  // [ファイル, 時刻, [[文字, y, サイズ, 色, 赤い光]...]]
  ['A', 842 / 30, [['この地下道では、絶対に。', 1440, 64, '#f2efe8', 0], ['振り返るな', 1600, 210, '#c2161b', 1]]],
  ['B', 44.5, [['逃げ切った、はずだった。', 300, 72, '#f2efe8', 0], ['振り返るな', 1560, 210, '#c2161b', 1]]],
  ['C', 21.25, [['足音が、', 250, 110, '#f2efe8', 0], ['ひとつ多い。', 420, 150, '#c2161b', 1]]],
];
(async () => {
  const srv = await st.serve(); const { b, p } = await st.open(srv);
  fs.mkdirSync(path.join(__dirname, 'output'), { recursive: true });
  for (const [name, t, lines] of V) {
    const url = await p.evaluate(([t, lines]) => {
      window.renderFrame(t);
      const c = document.getElementById('out'), g = c.getContext('2d');
      g.textAlign = 'center'; g.textBaseline = 'middle'; g.lineJoin = 'round';
      for (const [txt, y, size, color, red] of lines) {
        g.font = `800 ${size}px "Shippori Mincho"`;
        g.shadowColor = 'rgba(0,0,0,0.95)'; g.shadowBlur = 40; g.lineWidth = size * 0.14; g.strokeStyle = 'rgba(0,0,0,0.92)'; g.strokeText(txt, 540, y);
        g.shadowColor = red ? 'rgba(190,0,0,0.8)' : 'rgba(0,0,0,0.9)'; g.shadowBlur = red ? 50 : 10; g.fillStyle = color; g.fillText(txt, 540, y);
        g.shadowBlur = 0;
      }
      return c.toDataURL('image/jpeg', 0.92);
    }, [t, lines]);
    fs.writeFileSync(path.join(__dirname, 'output', `thumbnail_${name}.jpg`), Buffer.from(url.split(',')[1], 'base64'));
    console.log('wrote', `output/thumbnail_${name}.jpg`);
  }
  fs.copyFileSync(path.join(__dirname, 'output', 'thumbnail_A.jpg'), path.join(__dirname, 'output', 'thumbnail.jpg'));
  await b.close(); srv.close();
})();
