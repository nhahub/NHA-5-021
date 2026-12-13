// Procedural equirectangular planetary textures + WebGL sphere renderer with 2D canvas fallback.

function hashNoise(x, y) {
  const n = Math.sin(x * 127.1 + y * 311.7) * 43758.5453123;
  return n - Math.floor(n);
}

function smoothNoise(x, y) {
  const ix = Math.floor(x);
  const iy = Math.floor(y);
  const fx = x - ix;
  const fy = y - iy;
  const u = fx * fx * (3 - 2 * fx);
  const v = fy * fy * (3 - 2 * fy);
  const a = hashNoise(ix, iy);
  const b = hashNoise(ix + 1, iy);
  const c = hashNoise(ix, iy + 1);
  const d = hashNoise(ix + 1, iy + 1);
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
}

function fbm(x, y, octaves = 4) {
  let value = 0;
  let amp = 0.5;
  let freq = 1;
  for (let i = 0; i < octaves; i += 1) {
    value += amp * smoothNoise(x * freq, y * freq);
    freq *= 2.02;
    amp *= 0.5;
  }
  return value;
}

const textureCache = new Map();

export function createPlanetTextureCanvas(preset = 'exoplanet') {
  if (textureCache.has(preset)) return textureCache.get(preset);
  const width = 256;
  const height = 128;
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d');
  if (!ctx) return canvas;

  const img = ctx.createImageData(width, height);
  const data = img.data;

  for (let py = 0; py < height; py += 1) {
    const v = py / height;
    const lat = (v - 0.5) * Math.PI;
    for (let px = 0; px < width; px += 1) {
      const u = px / width;
      const idx = (py * width + px) * 4;
      const theta = u * Math.PI * 2;
      const nx = Math.cos(theta) * 2.4 + 4.0;
      const ny = Math.sin(theta) * 2.4 + 4.0;
      const nz = Math.sin(lat) * 2.6 + 4.0;

      let r;
      let g;
      let b;

      if (preset === 'earth') {
        const continent = fbm(nx + nz * 0.45, ny - nz * 0.35, 5);
        const clouds = fbm(nx * 1.9 + 11.2, ny * 1.9 + nz * 1.4, 4);
        const ice = Math.abs(v - 0.5) > 0.415 - continent * 0.04;
        if (ice) {
          r = 236;
          g = 244;
          b = 252;
        } else if (continent > 0.51) {
          const elev = Math.min(1, (continent - 0.51) * 4.2);
          r = Math.round(42 + elev * 95);
          g = Math.round(112 + (1 - elev * 0.35) * 46);
          b = Math.round(62 + elev * 38);
        } else {
          const depth = Math.max(0, continent / 0.51);
          r = Math.round(14 + depth * 28);
          g = Math.round(64 + depth * 82);
          b = Math.round(138 + depth * 80);
        }
        if (clouds > 0.57) {
          const cloudAlpha = Math.min(0.85, (clouds - 0.57) * 3.1);
          r = Math.round(r * (1 - cloudAlpha) + 245 * cloudAlpha);
          g = Math.round(g * (1 - cloudAlpha) + 250 * cloudAlpha);
          b = Math.round(b * (1 - cloudAlpha) + 255 * cloudAlpha);
        }
      } else if (preset === 'moon') {
        const maria = fbm(nx * 1.4 + 3.1, ny * 1.4 - nz * 0.4, 5);
        const craters = Math.abs(fbm(nx * 4.8 + 8.4, ny * 4.8 + nz * 2.2, 3) - 0.5);
        const shade = Math.max(0.28, Math.min(1, maria * 0.85 + craters * 0.45));
        r = Math.round(150 * shade + 46);
        g = Math.round(146 * shade + 44);
        b = Math.round(192 * shade + 64);
      } else if (preset === 'amber') {
        const warp = fbm(nx * 1.6 + 2.2, ny * 1.6 + nz * 0.5, 4);
        const stripe = Math.sin(v * Math.PI * 12 + warp * 3.8) * 0.5 + 0.5;
        r = Math.round(165 + stripe * 75);
        g = Math.round(108 + stripe * 72);
        b = Math.round(48 + stripe * 44);
      } else {
        // Exoplanet: luminous super-Earth / ice-giant cloud bands with glowing limb detail
        const bandWarp = fbm(nx * 1.5, ny * 1.5 + nz * 0.6, 4);
        const band = Math.sin(v * Math.PI * 11 + bandWarp * 4.2) * 0.5 + 0.5;
        const storm = fbm(nx * 2.6 + 7.1, ny * 2.6 + v * 5.0, 4);
        const polar = Math.pow(Math.abs(v - 0.5) * 2, 2.6);
        r = Math.round(54 + band * 145 + storm * 48 - polar * 18);
        g = Math.round(102 + band * 88 + storm * 52 + polar * 28);
        b = Math.round(165 + (1 - band) * 72 + storm * 30 + polar * 52);
      }

      data[idx] = Math.max(0, Math.min(255, r));
      data[idx + 1] = Math.max(0, Math.min(255, g));
      data[idx + 2] = Math.max(0, Math.min(255, b));
      data[idx + 3] = 255;
    }
  }

  ctx.putImageData(img, 0, 0);
  textureCache.set(preset, canvas);
  return canvas;
}

const VERTEX_SRC = `
attribute vec2 aPos;
varying vec2 vUv;
void main() {
  vUv = aPos * 0.5 + 0.5;
  gl_Position = vec4(aPos, 0.0, 1.0);
}
`;

const FRAGMENT_SRC = `
precision highp float;
varying vec2 vUv;
uniform sampler2D uTex;
uniform float uSpin;
uniform float uAspect;
uniform vec3 uRimColor;
uniform vec2 uCenter;
uniform float uRadius;

const float PI = 3.14159265359;

void main() {
  vec2 p = (vUv - uCenter) * vec2(uAspect, 1.0) / uRadius;
  float r2 = dot(p, p);

  if (r2 > 1.0) {
    float dist = sqrt(r2);
    float glow = exp(-pow((dist - 1.0) * 5.2, 1.6)) * 0.52;
    gl_FragColor = vec4(uRimColor * glow, glow);
    return;
  }

  float z = sqrt(1.0 - r2);
  vec3 N = normalize(vec3(p.x, p.y, z));

  float tilt = 0.24;
  float ct = cos(tilt);
  float st = sin(tilt);
  vec3 Nr = vec3(N.x * ct - N.y * st, N.x * st + N.y * ct, N.z);

  float lon = atan(Nr.x, Nr.z) + uSpin;
  float lat = asin(clamp(Nr.y, -1.0, 1.0));
  vec2 uv = vec2(fract(lon / (2.0 * PI) + 0.5), clamp(0.5 - lat / PI, 0.002, 0.998));

  vec3 texColor = texture2D(uTex, uv).rgb;
  vec3 L = normalize(vec3(-0.55, 0.38, 0.74));
  float diff = max(dot(N, L), 0.0);
  float light = 0.22 + 0.88 * pow(diff, 0.86);
  vec3 H = normalize(L + vec3(0.0, 0.0, 1.0));
  float spec = pow(max(dot(N, H), 0.0), 26.0) * 0.22;
  float fresnel = pow(1.0 - N.z, 2.7);

  vec3 col = texColor * light + uRimColor * fresnel * 0.78 + vec3(1.0) * spec;
  float edgeAA = smoothstep(1.0, 0.968, r2);
  gl_FragColor = vec4(col, edgeAA);
}
`;

function compileShader(gl, type, source) {
  const shader = gl.createShader(type);
  if (!shader) return null;
  gl.shaderSource(shader, source);
  gl.compileShader(shader);
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    gl.deleteShader(shader);
    return null;
  }
  return shader;
}

const rimColors = {
  earth: [0.46, 0.88, 0.82],
  moon: [0.76, 0.69, 0.96],
  amber: [0.96, 0.77, 0.48],
  exoplanet: [0.54, 0.74, 1.0],
};

export function createPlanetRenderer(canvas, preset = 'exoplanet', { orb = false } = {}) {
  const rim = rimColors[preset] ?? rimColors.exoplanet;
  const textureCanvas = createPlanetTextureCanvas(preset);
  const centerX = orb ? 0.5 : 0.62;
  const radius = orb ? 0.49 : 0.43;

  const gl = canvas.getContext('webgl', { alpha: true, antialias: true, powerPreference: 'low-power' });
  if (gl) {
    const vs = compileShader(gl, gl.VERTEX_SHADER, VERTEX_SRC);
    const fs = compileShader(gl, gl.FRAGMENT_SHADER, FRAGMENT_SRC);
    const program = vs && fs ? gl.createProgram() : null;
    if (program) {
      gl.attachShader(program, vs);
      gl.attachShader(program, fs);
      gl.linkProgram(program);
      if (gl.getProgramParameter(program, gl.LINK_STATUS)) {
        gl.useProgram(program);
        const buf = gl.createBuffer();
        gl.bindBuffer(gl.ARRAY_BUFFER, buf);
        gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
        const aPos = gl.getAttribLocation(program, 'aPos');
        gl.enableVertexAttribArray(aPos);
        gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);

        const tex = gl.createTexture();
        gl.bindTexture(gl.TEXTURE_2D, tex);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, textureCanvas);

        const uSpin = gl.getUniformLocation(program, 'uSpin');
        const uAspect = gl.getUniformLocation(program, 'uAspect');
        const uRim = gl.getUniformLocation(program, 'uRimColor');
        const uCenter = gl.getUniformLocation(program, 'uCenter');
        const uRadius = gl.getUniformLocation(program, 'uRadius');
        gl.uniform3fv(uRim, rim);
        gl.uniform2f(uCenter, centerX, 0.5);
        gl.uniform1f(uRadius, radius);

        gl.enable(gl.BLEND);
        gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);

        return {
          render(spin) {
            const w = canvas.width || 1;
            const h = canvas.height || 1;
            gl.viewport(0, 0, w, h);
            gl.clearColor(0, 0, 0, 0);
            gl.clear(gl.COLOR_BUFFER_BIT);
            gl.uniform1f(uAspect, w / h);
            gl.uniform1f(uSpin, spin);
            gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
          },
          destroy() {
            gl.deleteTexture(tex);
            gl.deleteBuffer(buf);
            gl.deleteProgram(program);
            gl.deleteShader(vs);
            gl.deleteShader(fs);
          },
        };
      }
    }
  }

  const ctx2d = canvas.getContext('2d');
  return {
    render(spin) {
      if (!ctx2d) return;
      const w = canvas.width || 1;
      const h = canvas.height || 1;
      const r = h * radius;
      const cx = w * centerX;
      const cy = h * 0.5;
      ctx2d.clearRect(0, 0, w, h);

      ctx2d.save();
      ctx2d.beginPath();
      ctx2d.arc(cx, cy, r, 0, Math.PI * 2);
      ctx2d.clip();
      const tw = textureCanvas.width;
      const th = textureCanvas.height;
      const offset = ((spin / (Math.PI * 2)) % 1) * tw;
      const scale = (r * 2) / th;
      const drawW = tw * scale;
      const drawX = cx - r - offset * scale;
      ctx2d.drawImage(textureCanvas, drawX, cy - r, drawW, r * 2);
      ctx2d.drawImage(textureCanvas, drawX + drawW, cy - r, drawW, r * 2);

      const shade = ctx2d.createRadialGradient(cx - r * 0.35, cy - r * 0.3, r * 0.12, cx + r * 0.15, cy + r * 0.15, r * 1.12);
      shade.addColorStop(0, 'rgba(255,255,255,0.16)');
      shade.addColorStop(0.55, 'rgba(10,24,48,0.14)');
      shade.addColorStop(1, 'rgba(3,8,20,0.82)');
      ctx2d.fillStyle = shade;
      ctx2d.fillRect(cx - r, cy - r, r * 2, r * 2);
      ctx2d.restore();
    },
    destroy() {},
  };
}
