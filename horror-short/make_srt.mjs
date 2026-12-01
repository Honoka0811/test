// timeline.mjs の字幕から output/subtitles_ja.srt を作る
import * as TL from './timeline.mjs';
import fs from 'fs';
const ts = (t) => { const h = Math.floor(t / 3600), m = Math.floor(t % 3600 / 60), s = Math.floor(t % 60), ms = Math.round((t % 1) * 1000); return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')},${String(ms).padStart(3, '0')}`; };
const out = TL.CAPTIONS.map(([a, b, txt], i) => `${i + 1}\n${ts(a)} --> ${ts(b)}\n${txt}\n`).join('\n');
fs.mkdirSync(new URL('./output/', import.meta.url), { recursive: true });
fs.writeFileSync(new URL('./output/subtitles_ja.srt', import.meta.url), out);
console.log('wrote output/subtitles_ja.srt');
