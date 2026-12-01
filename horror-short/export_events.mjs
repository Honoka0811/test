// timeline.mjs のイベントを events.json に書き出す(sound.py が読む)
import * as TL from './timeline.mjs';
import fs from 'fs';
const cam = []; for (let i = 0; i <= TL.DURATION * 20; i++) { const t = i / 20, c = TL.camera(t); cam.push([t, +c.z.toFixed(2)]); }
fs.writeFileSync(new URL('./events.json', import.meta.url), JSON.stringify({ T: TL.T, VOICE: TL.VOICE, DURATION: TL.DURATION, SHUTTER_Z: TL.SHUTTER_Z, events: TL.events(), cam }, null, 1));
console.log('events:', TL.events().length, 'REST_Z', TL.REST_Z.toFixed(2), 'RUN_POPS', JSON.stringify(TL.RUN_POPS));
