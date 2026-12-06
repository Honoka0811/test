// Render states of a WebGL2 fragment shader to raw float32 RGBA files (linear HDR radiance).
//   node tools/glrender.js --frag render/corridor.frag --states states.json --out output/corridor [--size 800] [--spp 4]
// states.json: [{"name": "s0", "uniforms": {"uLights": [1,1,1,1,1,1], "uFig": [17.9, 0.6, 0, 1]}}, ...]
// Each state writes <out>/<name>.f32: width*height*4 float32, rows top to bottom, plus <out>/<name>.json with the size.
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

function arg(name, def) { const i = process.argv.indexOf('--' + name); return i > 0 ? process.argv[i + 1] : def; }
const fragPath = arg('frag');
const states = JSON.parse(fs.readFileSync(arg('states'), 'utf8'));
const outDir = arg('out');
const W = parseInt(arg('size', '800'), 10), H = parseInt(arg('height', String(W)), 10);
const spp = parseInt(arg('spp', '4'), 10);
const tileRows = parseInt(arg('tile', '32'), 10);
const only = arg('only', null);
const rectArg = arg('rect', null);   // x,y,w,h in top-left image coordinates: render and save only this part
const RECT = rectArg ? rectArg.split(',').map(Number) : [0, 0, W, H];
fs.mkdirSync(outDir, { recursive: true });

(async () => {
  const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const page = await browser.newPage();
  page.on('console', m => console.log('[page]', m.text()));
  await page.setContent('<canvas id=c></canvas>');
  const src = fs.readFileSync(fragPath, 'utf8');
  const err = await page.evaluate(({ src, W, H }) => {
    const c = document.getElementById('c'); c.width = W; c.height = H;
    const gl = c.getContext('webgl2', { antialias: false });
    if (!gl.getExtension('EXT_color_buffer_float')) return 'no EXT_color_buffer_float';
    const vs = `#version 300 es\nin vec2 p; void main(){ gl_Position = vec4(p, 0., 1.); }`;
    const sh = (t, s) => { const x = gl.createShader(t); gl.shaderSource(x, s); gl.compileShader(x); if (!gl.getShaderParameter(x, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(x)); return x; };
    try {
      const pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, src)); gl.linkProgram(pr);
      if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) return gl.getProgramInfoLog(pr);
      gl.useProgram(pr);
      const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
      const loc = gl.getAttribLocation(pr, 'p'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
      const tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA32F, W, H, 0, gl.RGBA, gl.FLOAT, null);
      const fb = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
      if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) return 'fbo incomplete';
      gl.viewport(0, 0, W, H);
      window.__gl = gl; window.__pr = pr;
    } catch (e) { return String(e); }
    return null;
  }, { src, W, H });
  if (err) { console.error('shader setup failed:', err); process.exit(1); }

  for (const st of states) {
    if (only && !only.split(',').includes(st.name)) continue;
    const t0 = Date.now();
    const b64 = await page.evaluate(async ({ st, W, H, spp, tileRows, RECT }) => {
      const gl = window.__gl, pr = window.__pr;
      const set = (name, v) => {
        const l = gl.getUniformLocation(pr, name);
        if (l === null) return;
        if (typeof v === 'number') { if (Number.isInteger(v) && name.startsWith('i')) gl.uniform1i(l, v); else gl.uniform1f(l, v); }
        else if (v.length === 2) gl.uniform2fv(l, v); else if (v.length === 3) gl.uniform3fv(l, v); else if (v.length === 4) gl.uniform4fv(l, v);
        else gl.uniform1fv(l, v);
      };
      set('uRes', [W, H]); set('iSPP', spp);
      for (const [k, v] of Object.entries(st.uniforms || {})) {
        if (Array.isArray(v) && v.length > 4) { const l = gl.getUniformLocation(pr, k + '[0]') || gl.getUniformLocation(pr, k); if (l !== null) gl.uniform1fv(l, v); }
        else set(k, v);
      }
      const [rx, ryTop, rw, rh] = RECT;
      const ry = H - ryTop - rh;                       // GL rows count from the bottom
      gl.enable(gl.SCISSOR_TEST);
      for (let y = ry; y < ry + rh; y += tileRows) {
        gl.scissor(rx, y, rw, Math.min(tileRows, ry + rh - y));
        gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
        gl.finish();
        await new Promise(r => setTimeout(r, 0));
      }
      gl.disable(gl.SCISSOR_TEST);
      const px = new Float32Array(rw * rh * 4);
      gl.readPixels(rx, ry, rw, rh, gl.RGBA, gl.FLOAT, px);
      // flip to top-to-bottom rows
      const flipped = new Float32Array(rw * rh * 4);
      for (let r = 0; r < rh; r++) flipped.set(px.subarray((rh - 1 - r) * rw * 4, (rh - r) * rw * 4), r * rw * 4);
      const u8 = new Uint8Array(flipped.buffer);
      let s = ''; const CH = 0x8000;
      for (let i = 0; i < u8.length; i += CH) s += String.fromCharCode.apply(null, u8.subarray(i, i + CH));
      return btoa(s);
    }, { st, W, H, spp, tileRows, RECT });
    fs.writeFileSync(path.join(outDir, st.name + '.f32'), Buffer.from(b64, 'base64'));
    fs.writeFileSync(path.join(outDir, st.name + '.json'), JSON.stringify({ width: RECT[2], height: RECT[3], rect: RECT, full: [W, H], spp, uniforms: st.uniforms }));
    console.log(`${st.name}: ${((Date.now() - t0) / 1000).toFixed(1)} s`);
  }
  await browser.close();
})();
