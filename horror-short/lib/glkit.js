// 最小限の WebGL2 マルチパス補助。window.GLKit として公開。
// - フルスクリーン三角形で fragment shader を実行
// - RGBA16F のレンダーターゲット(線形 HDR)
// - 2D canvas をテクスチャとしてアップロード
(function () {
  const VS = `#version 300 es
in vec2 aPos; out vec2 vUv;
void main(){ vUv = aPos * 0.5 + 0.5; gl_Position = vec4(aPos, 0.0, 1.0); }`;

  function create(canvas) {
    const gl = canvas.getContext('webgl2', { antialias: false, alpha: false, preserveDrawingBuffer: true, premultipliedAlpha: false });
    if (!gl) throw new Error('WebGL2 not available');
    if (!gl.getExtension('EXT_color_buffer_float')) throw new Error('EXT_color_buffer_float not available');
    gl.getExtension('OES_texture_float_linear');
    const tri = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, tri);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);

    function compile(type, src) {
      const s = gl.createShader(type);
      gl.shaderSource(s, src);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
        const log = gl.getShaderInfoLog(s);
        const lines = src.split('\n').map((l, i) => String(i + 1).padStart(4) + ': ' + l).join('\n');
        throw new Error('shader compile error:\n' + log + '\n' + lines);
      }
      return s;
    }

    // fs: "#version 300 es" から始まる完全な fragment shader ソース
    function program(fs) {
      const p = gl.createProgram();
      gl.attachShader(p, compile(gl.VERTEX_SHADER, VS));
      gl.attachShader(p, compile(gl.FRAGMENT_SHADER, fs));
      gl.bindAttribLocation(p, 0, 'aPos');
      gl.linkProgram(p);
      if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error('link error: ' + gl.getProgramInfoLog(p));
      const uniforms = {};
      const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
      for (let i = 0; i < n; i++) {
        const info = gl.getActiveUniform(p, i);
        const name = info.name.replace(/\[0\]$/, '');
        uniforms[name] = { loc: gl.getUniformLocation(p, info.name), type: info.type, size: info.size };
      }
      return { p, uniforms };
    }

    // 線形 HDR のレンダーターゲット
    function target(w, h, { filter = gl.LINEAR, float = true } = {}) {
      const tex = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, tex);
      if (float) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, w, h, 0, gl.RGBA, gl.HALF_FLOAT, null);
      else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, filter);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, filter);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      const fbo = gl.createFramebuffer();
      gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
      if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) throw new Error('framebuffer incomplete');
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      return { tex, fbo, w, h };
    }

    // 2D canvas / ImageBitmap / ImageData などからテクスチャを作る(update() で毎フレーム更新可)
    function canvasTexture(source, { filter = gl.LINEAR, flipY = true } = {}) {
      const tex = gl.createTexture();
      const t = { tex, w: source.width, h: source.height };
      t.update = (src = source) => {
        gl.bindTexture(gl.TEXTURE_2D, tex);
        gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, flipY);
        gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, src);
        gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
      };
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, filter);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, filter);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      t.update();
      return t;
    }

    // prog を dst(null なら画面)へ描く。uniforms: { name: number | [..] | {tex} }
    function pass(prog, dst, uniforms = {}) {
      gl.bindFramebuffer(gl.FRAMEBUFFER, dst ? dst.fbo : null);
      gl.viewport(0, 0, dst ? dst.w : canvas.width, dst ? dst.h : canvas.height);
      gl.useProgram(prog.p);
      let unit = 0;
      for (const [name, v] of Object.entries(uniforms)) {
        const u = prog.uniforms[name];
        if (!u) continue;                      // シェーダ側で未使用(最適化で消えた)なら無視
        if (v && v.tex) {
          gl.activeTexture(gl.TEXTURE0 + unit);
          gl.bindTexture(gl.TEXTURE_2D, v.tex);
          gl.uniform1i(u.loc, unit++);
        } else if (typeof v === 'number') {
          if (u.type === gl.INT || u.type === gl.BOOL) gl.uniform1i(u.loc, v); else gl.uniform1f(u.loc, v);
        } else if (Array.isArray(v) || v instanceof Float32Array) {
          const per = u.type === gl.FLOAT_VEC2 ? 2 : u.type === gl.FLOAT_VEC3 ? 3 : u.type === gl.FLOAT_VEC4 ? 4 : u.type === gl.FLOAT_MAT3 ? 9 : u.type === gl.FLOAT_MAT4 ? 16 : 1;
          const a = v instanceof Float32Array ? v : new Float32Array(v);
          if (per === 1) gl.uniform1fv(u.loc, a);
          else if (per === 2) gl.uniform2fv(u.loc, a);
          else if (per === 3) gl.uniform3fv(u.loc, a);
          else if (per === 4) gl.uniform4fv(u.loc, a);
          else if (per === 9) gl.uniformMatrix3fv(u.loc, false, a);
          else gl.uniformMatrix4fv(u.loc, false, a);
        }
      }
      gl.bindBuffer(gl.ARRAY_BUFFER, tri);
      gl.enableVertexAttribArray(0);
      gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }

    return { gl, program, target, canvasTexture, pass };
  }

  // 決定論的な滑らかな 1D ノイズ(-1..1)。手ぶれや露出ゆらぎに使う。seed ごとに別系列。
  function hash1(n) { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453123; return s - Math.floor(s); }
  function vnoise(x, seed = 0) {
    const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f);
    return (hash1(i + seed * 57.0) * (1 - u) + hash1(i + 1 + seed * 57.0) * u) * 2 - 1;
  }
  function fbm(x, seed = 0, oct = 4) {
    let a = 0.5, s = 0, n = 0;
    for (let o = 0; o < oct; o++) { s += a * vnoise(x, seed + o * 13.0); n += a; x *= 2.03; a *= 0.5; }
    return s / n;
  }

  window.GLKit = { create, vnoise, fbm, hash1 };
})();
