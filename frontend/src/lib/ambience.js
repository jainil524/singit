import { C, glColors } from './themes';

/**
 * The living background: golden silk threads that ripple with your voice, slow shafts of light, and drifting
 * gold dust. Drawn with WebGL at reduced resolution and 30 frames a second, so it stays light.
 */
const QUAD_VS = 'attribute vec2 p; void main() { gl_Position = vec4(p, 0.0, 1.0); }';

const SILK_FS = `
precision highp float;
uniform vec2 res;
uniform float t, level, height, day;
uniform vec3 gold, light, deep, haze;

float wave(float x, float f) {
  return 0.075 * sin(x * 1.15 + t * 0.13 + f * 1.9)
       + 0.045 * sin(x * 2.3 - t * 0.19 + f * 4.1)
       + (0.012 + 0.06 * level) * sin(x * 7.0 + t * 1.6 + f * 9.0) * exp(-pow(x - res.x / res.y * 0.62, 2.0) * 1.4);
}

void main() {
  vec2 uv = gl_FragCoord.xy / res;
  float aspect = res.x / res.y;
  float x = uv.x * aspect;
  vec3 col = vec3(0.0);

  // two bundles of silk, crossing
  for (int b = 0; b < 2; b++) {
    float fb = float(b);
    for (int i = 0; i < 17; i++) {
      float f = float(i) / 16.0;
      float twist = sin(x * 0.85 + t * 0.06 + fb * 2.4);
      float y = height + fb * 0.13 + wave(x + fb * 3.7, f * (1.0 + fb * 0.4)) + (f - 0.5) * (0.05 + 0.15 * twist);
      float d = abs(uv.y - y);
      float core = 0.00085 / (d + 0.0011);
      // a highlight runs along each thread, as on real silk
      float sheen = pow(0.5 + 0.5 * sin(x * 1.7 - t * 0.35 + f * 5.0 + fb), 5.0);
      vec3 tone = mix(deep, gold, 0.35 + 0.5 * sin(f * 3.14159));
      tone = mix(tone, light, sheen * 0.85);
      col += tone * core * (0.16 + 0.62 * sheen) * (0.85 + level * 1.5);
    }
  }
  // soft light above the silk, and shafts from the upper right
  float mist = exp(-pow((uv.y - height - 0.06) * 3.4, 2.0)) * 0.085 * (1.0 + level);
  vec2 sun = vec2(aspect * 0.86, 1.18);
  vec2 q = vec2(x, uv.y) - sun;
  float a = atan(q.x, -q.y);
  float shafts = 0.5 + 0.5 * sin(a * 23.0 + t * 0.05) * sin(a * 11.0 - t * 0.037 + 1.3);
  float fall = exp(-length(q) * 1.25);
  vec3 warm = mix(gold, haze, 0.72);
  col += warm * (mist + shafts * fall * 0.34 + fall * 0.17);

  // fade toward the left edge, where text sits
  col *= mix(0.55, 1.0, smoothstep(0.0, 0.5, uv.x));
  col = 1.0 - exp(-col * 1.15);
  float al = max(col.r, max(col.g, col.b));
  if (day > 0.5) { al *= 0.5; gl_FragColor = vec4(mix(gold, deep, 0.3) * al, al); }
  else gl_FragColor = vec4(col, al);
}`;

const DUST_VS = `
attribute vec4 seed;
uniform vec2 res, look;
uniform float t, level;
varying float glow;
void main() {
  float depth = 0.25 + 0.75 * seed.z;
  float rise = fract(seed.y + t * (0.006 + 0.016 * depth) * (1.0 + level));
  float x = seed.x + 0.025 * sin(t * (0.2 + seed.w * 0.3) + seed.w * 40.0) + look.x * 0.02 * depth;
  gl_Position = vec4(fract(x) * 2.0 - 1.0, (rise + look.y * 0.015 * depth) * 2.2 - 1.1, 0.0, 1.0);
  gl_PointSize = (1.6 + 5.5 * depth * depth) * res.y / 620.0;
  float twinkle = 0.45 + 0.55 * sin(t * (0.8 + seed.w * 2.4) + seed.w * 60.0);
  glow = twinkle * smoothstep(0.0, 0.12, rise) * smoothstep(1.0, 0.7, rise) * (0.25 + 0.75 * depth);
}`;

const DUST_FS = `
precision mediump float;
uniform vec3 gold, light;
uniform float day;
varying float glow;
void main() {
  float d = length(gl_PointCoord - 0.5) * 2.0;
  float a = smoothstep(1.0, 0.0, d);
  a = (a * a * 0.5 + smoothstep(0.35, 0.0, d)) * glow * (day > 0.5 ? 0.45 : 0.85);
  gl_FragColor = vec4(mix(gold, light, smoothstep(0.5, 0.0, d)) * a, a);
}`;

export class Ambience {
  /** height: where the silk floats, 0 (bottom) to 1 (top) */
  constructor(canvas, { height = 0.2, dust = 130 } = {}) {
    this.canvas = canvas;
    this.height = height;
    this.level = 0;
    this.target = 0;
    this.look = [0, 0];
    this.aim = [0, 0];
    this.time = 40 + Math.random() * 200; // never the same opening picture
    this.last = 0;
    this.still = false;
    this.gl = canvas.getContext('webgl', { alpha: true, antialias: false, premultipliedAlpha: true, powerPreference: 'low-power' });
    if (!this.gl) return;
    this.silk = this.program(QUAD_VS, SILK_FS);
    this.dust = this.program(DUST_VS, DUST_FS);
    if (!this.silk || !this.dust) { this.gl = null; return; }
    const gl = this.gl;
    this.quad = this.buffer(new Float32Array([-1, -1, 3, -1, -1, 3]));
    this.count = dust;
    this.seeds = this.buffer(new Float32Array(dust * 4).map(() => Math.random()));
    gl.enable(gl.BLEND);
    this.onResize = () => { this.size(); this.draw(); };
    this.onPointer = (e) => { this.aim = [(e.clientX / window.innerWidth - 0.5) * -2, (e.clientY / window.innerHeight - 0.5) * 2]; };
    this.onTheme = () => this.draw();
    this.onLost = (e) => { e.preventDefault(); this.lost = true; };
    window.addEventListener('resize', this.onResize);
    window.addEventListener('pointermove', this.onPointer, { passive: true });
    window.addEventListener('singit-theme', this.onTheme);
    canvas.addEventListener('webglcontextlost', this.onLost);
    this.size();
  }

  program(vs, fs) {
    const gl = this.gl, p = gl.createProgram();
    for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      const s = gl.createShader(type);
      gl.shaderSource(s, src);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS) && !gl.isContextLost()) {
        console.warn('Background effect unavailable:', gl.getShaderInfoLog(s));
        return null;
      }
      gl.attachShader(p, s);
    }
    gl.linkProgram(p);
    return { p, u: (n) => gl.getUniformLocation(p, n), a: (n) => gl.getAttribLocation(p, n) };
  }

  buffer(data) {
    const b = this.gl.createBuffer();
    this.gl.bindBuffer(this.gl.ARRAY_BUFFER, b);
    this.gl.bufferData(this.gl.ARRAY_BUFFER, data, this.gl.STATIC_DRAW);
    return b;
  }

  size() {
    const w = this.canvas.clientWidth, h = this.canvas.clientHeight;
    const k = Math.min(1, 1150 / Math.max(1, w));
    this.canvas.width = Math.max(1, Math.round(w * k));
    this.canvas.height = Math.max(1, Math.round(h * k));
  }

  play() {
    this.still = false;
    if (!this.raf && this.gl) this.raf = requestAnimationFrame((n) => this.tick(n));
  }

  /** One picture, no motion. */
  hold() {
    this.still = true;
    cancelAnimationFrame(this.raf);
    this.raf = null;
    this.draw();
  }

  stop() {
    cancelAnimationFrame(this.raf);
    this.raf = null;
  }

  setLevel(v) { this.target = Math.max(0, Math.min(1, v)); }

  tick(now) {
    this.raf = requestAnimationFrame((n) => this.tick(n));
    if (now - this.last < 31) return; // 30 a second is plenty for something this slow
    const dt = Math.min(0.1, (now - this.last) / 1000);
    this.last = now;
    this.time += dt;
    this.level += (this.target - this.level) * 0.16;
    for (const i of [0, 1]) this.look[i] += (this.aim[i] - this.look[i]) * 0.04;
    this.draw();
  }

  draw() {
    const gl = this.gl;
    if (!gl || this.lost || !this.canvas.width) return;
    const { gold, light, deep, haze } = glColors();
    const day = C.daylight ? 1 : 0;
    gl.viewport(0, 0, this.canvas.width, this.canvas.height);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    const common = (s) => {
      gl.useProgram(s.p);
      gl.uniform2f(s.u('res'), this.canvas.width, this.canvas.height);
      gl.uniform1f(s.u('t'), this.time);
      gl.uniform1f(s.u('level'), this.level);
      gl.uniform1f(s.u('day'), day);
      gl.uniform3fv(s.u('gold'), gold);
      gl.uniform3fv(s.u('light'), light);
    };
    const bind = (s, buffer, name, n) => {
      const a = s.a(name);
      gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
      gl.enableVertexAttribArray(a);
      gl.vertexAttribPointer(a, n, gl.FLOAT, false, 0, 0);
    };
    common(this.silk);
    gl.uniform3fv(this.silk.u('deep'), deep);
    gl.uniform3fv(this.silk.u('haze'), haze);
    gl.uniform1f(this.silk.u('height'), this.height);
    bind(this.silk, this.quad, 'p', 2);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    if (!day) gl.blendFunc(gl.ONE, gl.ONE);
    common(this.dust);
    gl.uniform2f(this.dust.u('look'), this.look[0], this.look[1]);
    bind(this.dust, this.seeds, 'seed', 4);
    gl.drawArrays(gl.POINTS, 0, this.count);
  }

  destroy() {
    this.stop();
    if (!this.gl) return;
    window.removeEventListener('resize', this.onResize);
    window.removeEventListener('pointermove', this.onPointer);
    window.removeEventListener('singit-theme', this.onTheme);
    this.canvas.removeEventListener('webglcontextlost', this.onLost);
    const ext = this.gl.getExtension('WEBGL_lose_context');
    if (ext) ext.loseContext();
    this.gl = null;
  }
}
